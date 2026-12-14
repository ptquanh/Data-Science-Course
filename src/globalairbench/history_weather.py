"""Fill observed station-year weather gaps from native ERA5 grid cells."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
from datetime import UTC, datetime, timedelta
from time import monotonic

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .global_collection import baseline_schema, checkpoint, reserve_disk, MIN_FREE
from .global_queue import queue_connect
from .global_release import TABLE_GLOB, data_paths, WEATHER_FIELDS
from .global_weather import NativeERA5
from .http import utcnow
from .openaq import timestamp
from .release import sha256
from .storage import exclusive, identity, load, promote, save


def fill_weather(root, source, course, cache, *, limit, workers=5, include_acquired=False):
    from icechunk import IcechunkError

    if not 1 <= limit <= 2000 or not 1 <= workers <= 8:
        raise ValueError("Choose a bounded station-year limit and 1–8 weather workers")
    directory = root / "weather-parts"
    directory.mkdir(parents=True, exist_ok=True)
    started, timer = utcnow().isoformat(), monotonic()
    schema = baseline_schema(course)
    weather_schema = pa.schema([schema.field(field) for field in ["station_id","datetime_utc",*WEATHER_FIELDS]])
    paths = sorted((source / "table").rglob("*.parquet"))
    if include_acquired:
        with closing(queue_connect(root)) as queue:
            for phase,identifier in queue.execute("SELECT phase,id FROM tasks WHERE state='done' AND phase IN ('H20','H24')"):
                path = checkpoint(root,phase,identifier) / "hourly.parquet"
                if path.is_file():
                    paths.append(path)
    source_files = data_paths([path.resolve() for path in paths])
    with exclusive(root / "weather.worker.lock", timeout=4):
        model = NativeERA5()
        latest = pd.Timestamp(model.times[-1]).tz_localize("UTC").to_pydatetime()
        with duckdb.connect() as db:
            db.execute("SET TimeZone='UTC'")
            candidates = db.execute(f"""
                SELECT station_id,year(datetime_utc) AS y,any_value(latitude) AS lat,any_value(longitude) AS lon,
                       count_if(temperature IS NULL) AS empty_hours,count(temperature) AS populated_hours
                FROM read_parquet({source_files},hive_partitioning=false)
                WHERE datetime_utc<=? GROUP BY station_id,y HAVING empty_hours>0
                ORDER BY (y BETWEEN 2021 AND 2023) DESC, (populated_hours=0) DESC, empty_hours DESC, station_id
                """, [latest]).fetchall()
        groups = defaultdict(list)
        chosen = 0
        for station, year, lat,lon,empty,_ in candidates:
            i,j = model.cell(lat,lon)
            token = identity(["gap",station,year,model.snapshot,i,j])[:20]
            marker = directory / f"gap-{token}.json"
            existing = load(marker)
            if existing:
                target = directory / existing["file"]
                if target.is_file() and sha256(target) == existing["sha256"]:
                    continue
            groups[(i,j,year)].append((station,lat,lon,token,empty))
            chosen += 1
            if chosen >= limit:
                break

        def fetch(group, stations):
            i,j,year = group
            low = datetime(year,1,1,tzinfo=UTC)
            high = min(datetime(year+1,1,1,tzinfo=UTC) - timedelta(hours=1),latest)
            _,lat,lon,_,_ = stations[0]
            reserve_disk(root,MIN_FREE)
            sample, hit = model.read({"latitude":lat,"longitude":lon},low,high,cache)
            output = []
            for station,_,_,token,empty in stations:
                rows = [dict(row,station_id=station,datetime_utc=timestamp(row["datetime_utc"]),
                             weather_fetched_at=timestamp(row["weather_fetched_at"])) for row in sample["rows"]]
                filename = f"gap-{token}.parquet"
                temp, dest = directory / f".{filename}.tmp", directory / filename
                pq.write_table(pa.Table.from_pylist(rows,schema=weather_schema),temp,compression="zstd")
                promote(temp,dest)
                item = dict(station_id=station, year=year, cell=[i,j], snapshot=model.snapshot, source=sample["source"],
                            start=low.isoformat(),end=high.isoformat(),rows=len(rows), missing_hours_at_plan=empty,
                            file=filename,sha256=sha256(dest))
                save(directory / f"gap-{token}.json",item)
                output.append(item)
            return output, hit

        successes, failures, hits = [], [], 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(fetch,g,group):g for g,group in groups.items()}
            for future in as_completed(futures):
                g = futures[future]
                try:
                    produced, cached = future.result()
                    successes.extend(produced)
                    hits += int(cached)
                except (IcechunkError,OSError,ValueError) as error:
                    failures.append(dict(cell_year=g, reason=type(error).__name__))
                print(f"ERA5 gap backfill: {len(successes)}/{chosen} station-years written",flush=True)
    result = dict(started=started,finished=utcnow().isoformat(),elapsed_seconds=round(monotonic()-timer,2),
                  source_snapshot=source.name, native_snapshot=model.snapshot, latest_native_utc=latest.isoformat(),
                  selected=chosen, source_cells=len(groups),grid_cache_hits=hits,
                  shared_cell_assignments=chosen-len(groups),succeeded=successes,failed=failures)
    save(root / "runs" / f"weather-gaps-{utcnow():%Y%m%dT%H%M%S}.json",result)
    return result
