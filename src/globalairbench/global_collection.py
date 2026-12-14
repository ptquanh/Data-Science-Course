"""Bounded workers for the global station and UTC-range queue."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
from datetime import timedelta
import gzip
import json
import os
from pathlib import Path
import shutil
from time import monotonic
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq
from requests import RequestException

from .global_queue import queue_connect
from .forecast import forecast
from .http import Budget, Http, utcnow
from .live import collect_live, live_rows, openaq_key
from .openaq import ArchiveLocationMismatch, cached_object, fetch_object, list_objects, rows_from_gzip, timestamp
from .processing import prepare_measurements, select_observations, station_hour
from .release import sha256
from .stations import POLLUTANTS
from .storage import canonical, exclusive, identity, load, promote, save, write

VALID = [f"{pollutant}_valid" for pollutant in POLLUTANTS]
MIN_FREE = 10 * 1024**3
STATION_BATCH = 8


class DiskBudgetError(OSError):
    pass


def reserve_disk(path, minimum):
    if shutil.disk_usage(path).free < minimum:
        raise DiskBudgetError("Raw cache free-space floor reached")


def get_archive(http, raw, station, start, end, minimum):
    first, last = start.date() - timedelta(days=1), end.date() + timedelta(days=1)
    location = station["location_id"]
    objects = [obj for year in range(first.year, last.year + 1)
               for obj in list_objects(http, raw, location, year, first, last)]
    rows, inventory, stats = [], [], Counter(indexed=len(objects))
    for obj in objects:
        rejection_path = None
        if station.get("historical_period_selection"):
            rejection_path = raw / str(location) / "rejected" / f"{identity([obj['key'], obj['etag']])}.json"
            rejected = load(rejection_path)
            if rejected:
                stats["archive_rejected_objects"] += 1
                inventory.append(rejected)
                continue
        result = cached_object(raw, location, obj)
        if result is None:
            reserve_disk(raw.parent, minimum + obj["size"] * 3)
            try:
                stats["downloaded"] += fetch_object(http, raw, location, obj)
            except ArchiveLocationMismatch:
                if rejection_path is None:
                    raise
                stats["archive_rejected_objects"] += 1
                rejected = dict(obj, rejected="location_id_mismatch", checked_at=utcnow().isoformat())
                save(rejection_path, rejected)
                inventory.append(rejected)
                continue
            result = cached_object(raw, location, obj)
        if result is None:
            raise ValueError("Archive object could not be verified after acquisition")
        payload, marker = result
        stats["verified_raw_bytes"] += len(payload)
        inventory.append(marker)
        for row in rows_from_gzip(payload, location, audit=True):
            hour = row["datetime_utc"]
            if isinstance(hour, str) or start <= hour <= end:
                rows.append(dict(row, aq_source="openaq_s3", source_key=obj["key"], aq_fetched_at=marker["fetched_at"],
                                 archive_object_modified_at=marker.get("source_modified")))
    return rows, inventory, stats


def checkpoint(root, kind, identifier):
    return root / "partitions" / kind / str(identifier)


def confirmed_sensors(root, station, start, end, rows):
    selection = station.get("selected_sensors")
    if selection is None:
        normalized, _, _ = prepare_measurements(rows, station, start, end)
        _, _, selection = select_observations(normalized, station, end + timedelta(hours=1))
    if selection:
        with closing(queue_connect(root)) as db, db:
            db.execute("INSERT OR IGNORE INTO sensor_selection VALUES (?,?)",
                       (station["location_id"], json.dumps(selection)))
            frozen = db.execute("SELECT payload FROM sensor_selection WHERE location_id=?",
                                (station["location_id"],)).fetchone()[0]
        return dict(station, selected_sensors=json.loads(frozen))
    return station


def period_sensors(station, start, end, rows):
    normalized, _, _ = prepare_measurements(rows, station, start, end)
    coverage = {}
    for row in normalized:
        key = (row["pollutant"], row["sensor_id"])
        coverage.setdefault(key, set()).add(row["datetime_utc"])
    selected = {}
    preferred = station.get("selected_sensors") or {}
    for pollutant in POLLUTANTS:
        candidates = [(sensor, len(hours)) for (name, sensor), hours in coverage.items() if name == pollutant]
        if candidates:
            selected[pollutant] = min(candidates, key=lambda item: (
                item[0] != preferred.get(pollutant), -item[1], item[0]))[0]
    return dict(station, selected_sensors=selected)


def save_task(root, directory, station, start, end, rows, schema, stats, inventory):
    if station.get("historical_period_selection"):
        known = {(int(key), value) for key,value in station["sensors"].items()}
        usable = [row for row in rows if (row["sensor_id"], row["pollutant"]) in known]
        stats = dict(stats, unrecognized_sensor_records=len(rows) - len(usable))
        station = period_sensors(station, start, end, usable)
        rows = usable
    else:
        station = confirmed_sensors(root, station, start, end, rows)
    frame, audit, selection = station_hour(station, start, end, rows, [])
    frame = frame.loc[frame[VALID].any(axis=1)]
    inventory_payload = b"".join(canonical(obj) + b"\n" for obj in inventory)
    directory.mkdir(parents=True, exist_ok=True)
    write(directory / "source.jsonl.gz", gzip.compress(inventory_payload, mtime=0))
    target = directory / "hourly.parquet"
    if len(frame):
        stage = directory / f"stage-{uuid4().hex}.parquet"
        try:
            pq.write_table(pa.Table.from_pandas(frame, schema=schema, preserve_index=False),
                           stage, compression="zstd", row_group_size=32768)
            promote(stage, target)
        finally:
            stage.unlink(missing_ok=True)
    latest = {p: frame.loc[frame[f"{p}_valid"], "datetime_utc"].max().isoformat()
              for p in POLLUTANTS if frame[f"{p}_valid"].any()}
    result = dict(station_id=station["station_id"], location_id=station["location_id"],
                  start=start.isoformat(), end=end.isoformat(), rows=len(frame), selected_sensors=selection,
                  counts={p: int(frame[f"{p}_valid"].sum()) for p in POLLUTANTS}, latest=latest,
                  status="done" if len(frame) else "no_data", audit=audit, checked_at=utcnow().isoformat(),
                  parquet_sha256=sha256(target) if len(frame) else None,
                  inventory_sha256=sha256(directory / "source.jsonl.gz"), **stats)
    save(directory / "result.json", result)
    return result


def verified_result(directory):
    result = load(directory / "result.json")
    if not result:
        return None
    for name, field in [("source.jsonl.gz", "inventory_sha256"), ("hourly.parquet", "parquet_sha256")]:
        checksum = result[field]
        path = directory / name
        if checksum and (not path.is_file() or sha256(path) != checksum):
            return None
    return result


def archive_task(http, raw, root, task, schema, minimum):
    destination = checkpoint(root, task["phase"], task["id"])
    existing = verified_result(destination)
    if existing:
        return existing
    start, end = timestamp(task["start_utc"]), timestamp(task["end_utc"])
    station = json.loads(task["payload"])
    if task["selection"]:
        station["selected_sensors"] = json.loads(task["selection"])
    rows, inventory, stats = get_archive(http, raw / "s3", station, start, end, minimum)
    return save_task(root, destination, station, start, end, rows, schema, stats, inventory)


def baseline_schema(baseline):
    schema = pq.read_schema(next((baseline / "table").rglob("*.parquet")))
    return schema.remove_metadata()


def queue_progress(root):
    with closing(queue_connect(root)) as db:
        return [dict(entry) for entry in db.execute(
            "SELECT phase,state,count(*) AS tasks FROM tasks GROUP BY phase,state ORDER BY phase,state")]


def selection_where(phase, wave, retry, extra):
    condition = "t.phase=? AND t.state IN (" + ("'pending','failed','blocked'" if retry else "'pending'") + ")"
    if wave == "seed":
        condition += " AND s.fresh_rank=0"
    if wave == "uncovered":
        condition += """ AND s.country NOT IN (
            SELECT DISTINCT member.country FROM tasks previous JOIN stations member ON member.id=previous.location_id
            WHERE member.country IS NOT NULL AND previous.state='done'
        )"""
    if extra:
        condition += " AND s.continent IN ('Africa','Asia','South America')"
    return condition, [phase]


def collection(root, raw, baseline, *, phase, limit, workers, wave="all", retry=False,
               underserved=False, min_free=MIN_FREE, year=None, s3_rate=None):
    started = utcnow().isoformat()
    begin = monotonic()
    if not 1 <= workers <= (48 if s3_rate else 32) or limit <= 0:
        raise ValueError("Use a positive task limit and a supported worker count")
    if s3_rate is not None and not 1 <= s3_rate <= 72:
        raise ValueError("Use 1–72 S3 attempts per second")
    raw.mkdir(parents=True, exist_ok=True)
    reserve_disk(raw, min_free)
    http, schema = Http(raw / "logs"), baseline_schema(baseline)
    if s3_rate:
        http.budgets["s3"] = Budget([(1,s3_rate)])
    stats = Counter()
    seen = set()
    pause_marker = root / f"pause-{phase}.json"
    paused = None
    with exclusive(root / "archive.worker.lock", timeout=4), closing(queue_connect(root)) as db:
        with db:
            db.execute("UPDATE tasks SET state='pending' WHERE state='running'")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            while len(seen) < limit:
                paused = load(pause_marker)
                if paused:
                    pause_marker.unlink()
                    break
                where, params = selection_where(phase, wave, retry, underserved)
                if year is not None:
                    where += " AND t.start_utc<? AND t.end_utc>=?"
                    params.extend((f"{year+1}-01-01T00:00:00+00:00", f"{year}-01-01T00:00:00+00:00"))
                time_order = ("t.start_utc DESC," if wave == "uncovered" else
                              "t.start_utc," if phase in {"H20", "H24", "CATALOG"} else "")
                retry_order = "t.state='pending'," if retry else ""
                tasks = db.execute(f"""
                    SELECT t.*,s.payload,s.country,x.payload AS selection FROM tasks t JOIN stations s ON t.location_id=s.id
                    LEFT JOIN sensor_selection x ON x.location_id=t.location_id WHERE {where}
                    ORDER BY {retry_order} t.priority, {time_order} t.id
                    """, params)
                batch = []
                locations = set()
                for task in tasks:
                    if task["id"] not in seen and task["location_id"] not in locations:
                        batch.append(task)
                        locations.add(task["location_id"])
                    if len(batch) >= min(limit - len(seen), max(STATION_BATCH, workers * 2)):
                        break
                tasks.close()
                if not batch:
                    break
                seen.update(task["id"] for task in batch)
                with db:
                    db.executemany("UPDATE tasks SET state='running',attempts=attempts+1 WHERE id=?",
                                   [(task["id"],) for task in batch])
                futures = {pool.submit(archive_task, http, raw, root, task, schema, min_free): task for task in batch}
                for future in as_completed(futures):
                    task = futures[future]
                    try:
                        result = future.result()
                    except (DiskBudgetError, ValueError, OSError, RequestException) as error:
                        result = dict(status="blocked" if isinstance(error, DiskBudgetError) else "failed",
                                      error=type(error).__name__, http_status=getattr(error, "status", None),
                                      checked_at=utcnow().isoformat())
                    with db:
                        db.execute("UPDATE tasks SET state=?,summary=? WHERE id=?",
                                   (result["status"], json.dumps(result), task["id"]))
                    stats[result["status"]] += 1
                    for field in ("rows", "indexed", "downloaded", "verified_raw_bytes",
                                  "archive_rejected_objects", "unrecognized_sensor_records"):
                        stats[field] += result.get(field, 0)
                print(json.dumps(dict(phase=phase, wave=wave, attempted=len(seen), **stats)), flush=True)
                if stats["blocked"]:
                    break
    result = dict(phase=phase, wave=wave, year=year, s3_rate=s3_rate or 32, started=started, finished=utcnow().isoformat(),
                  elapsed_seconds=round(monotonic() - begin, 2), attempted=len(seen), log=http.log.name, **stats)
    if paused:
        result["paused"] = paused
    save(root / "runs" / f"archive-{phase}-{utcnow():%Y%m%dT%H%M%S}-{os.getpid()}.json", result)
    return result


def live_refresh(root, raw, baseline, *, mode, limit, station_ids=(), hours=120, workers=5, cooldown=20, refresh=False):
    if not openaq_key():
        raise ValueError("OPENAQ_API_KEY is required for global live refresh")
    if not 1 <= limit <= 100 or not 1 <= workers <= 8 or not 1 <= hours <= 30 * 24:
        raise ValueError("Choose 1–100 stations, 1–8 workers and a backfill of 1–720 hours per live run")
    if mode == "on-demand" and len(station_ids) != 1:
        raise ValueError("On-demand refresh requires one station ID")
    started, begin = utcnow().isoformat(), monotonic()
    schema = baseline_schema(baseline)
    live_root = raw / "live"
    http = Http(raw / "logs")
    with exclusive(root / "live.worker.lock", timeout=4), closing(queue_connect(root)) as db:
        if station_ids:
            args = tuple(str(station) for station in station_ids)
            slots = ",".join("?" for _ in args)
            predicate = f"(CAST(s.id AS VARCHAR) IN ({slots}) OR s.station_id IN ({slots}))"
            args *= 2
        else:
            predicate, args = "s.activity='active_7d'", ()
        records = db.execute(f"""
            SELECT s.payload,x.payload AS selection,s.fresh_rank,s.priority FROM stations s
            LEFT JOIN sensor_selection x ON x.location_id=s.id WHERE {predicate}
            ORDER BY s.priority,s.id
            """, args).fetchall()
        eligible = []
        cached = []
        for row in records:
            station = json.loads(row["payload"])
            if row["selection"]:
                station["selected_sensors"] = json.loads(row["selection"])
            current = load(live_root / str(station["location_id"]) / "status.json") or {}
            checked = current.get("checked_at", "1970-01-01T00:00:00Z")
            if mode == "reconcile" or utcnow() - timestamp(checked) >= timedelta(minutes=cooldown):
                eligible.append((checked, row["fresh_rank"], row["priority"], station))
            else:
                cached.append(station["station_id"])
        if not records and station_ids:
            raise ValueError("No requested station passed global catalog eligibility")
        if mode == "scheduled":
            eligible.sort(key=lambda item: item[:3])
        stations = [item[-1] for item in eligible[:limit]]
        now = utcnow().replace(minute=0, second=0, microsecond=0)
        start = now - timedelta(hours=hours - 1)
        results = {}
        for offset in range(0, len(stations), workers):
            batch = stations[offset:offset + workers]
            watermarks = {}
            archive = {}
            for station in batch:
                location = station["location_id"]
                entries = db.execute("""
                    SELECT summary FROM tasks WHERE location_id=? AND state='done'
                    AND end_utc>=? ORDER BY end_utc DESC
                    """, (location, start.isoformat())).fetchall()
                mark = {}
                for entry in entries:
                    for pollutant, hour in json.loads(entry["summary"])["latest"].items():
                        mark[pollutant] = max(timestamp(hour), mark.get(pollutant, start))
                watermarks[station["station_id"]] = mark
                if mode == "reconcile":
                    archive[location] = get_archive(http, raw / "s3", station, start, now, MIN_FREE)
            statuses = {} if mode == "reconcile" else collect_live(
                http, live_root, batch, end=now, backfill_hours=hours, workers=workers,
                archive_watermarks=watermarks, refresh=refresh)
            for station in batch:
                location = station["location_id"]
                selected_rows = list(live_rows(live_root, station))
                archived_rows, inventory, counts = archive.get(location, ([], [], {}))
                directory = checkpoint(root, "LIVE", f"{location}/{now:%Y%m%dT%H%M}-{mode}")
                refs = {(row["source_key"], row["aq_fetched_at"]) for row in selected_rows
                        if start <= timestamp(row["datetime_utc"]) <= now}
                inventory.extend(dict(key=key, fetched_at=fetched, source="openaq_v3")
                                 for key, fetched in sorted(refs))
                with exclusive(directory / "partition.lock"):
                    result = save_task(root, directory, station, start, now, selected_rows + archived_rows,
                                       schema, counts, inventory)
                result["api"] = statuses.get(station["station_id"], {})
                results[station["station_id"]] = result
            if any(item.get("http_status") in {401, 403, 429} or any(
                sensor.get("http_status") == 429 for sensor in item.get("sensors", {}).values()
            ) for item in statuses.values()):
                break
            print(json.dumps(dict(mode=mode, processed=len(results),
                                  rows=sum(item["rows"] for item in results.values()))), flush=True)
    output = dict(mode=mode, started=started, finished=utcnow().isoformat(),
                  elapsed_seconds=round(monotonic() - begin, 2), cached=cached, log=http.log.name, results=results)
    save(root / "runs" / f"live-{mode}-{utcnow():%Y%m%dT%H%M%S}-{os.getpid()}.json", output)
    return output


def on_demand_forecast(root, raw, baseline, station_id, model=None):
    """Refresh one requested station and use the existing operational forecast contract."""
    refresh = live_refresh(root, raw, baseline, mode="on-demand", limit=1, station_ids=[station_id])
    with closing(queue_connect(root)) as db:
        record = db.execute("""
            SELECT s.payload,x.payload AS selection FROM stations s
            LEFT JOIN sensor_selection x ON s.id=x.location_id
            WHERE s.station_id=? OR CAST(s.id AS VARCHAR)=?
            """, [station_id, station_id]).fetchone()
    row = json.loads(record["payload"])
    if record["selection"]:
        row["selected_sensors"] = json.loads(record["selection"])
    now = utcnow()
    end = now.replace(minute=0, second=0, microsecond=0)
    observations = live_rows(raw / "live", row)
    frame, _, _ = station_hour(row, end - timedelta(hours=72), end, observations, [])
    result = forecast(frame, now, model=model)
    result["refresh"] = "cached" if row["station_id"] in refresh["cached"] else "attempted"
    return result
