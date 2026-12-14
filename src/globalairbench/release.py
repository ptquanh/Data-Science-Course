"""Immutable Course Release and commit-by-pointer rolling generations."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import gzip
import hashlib
from itertools import chain
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

import duckdb
import pandas as pd
import pyarrow.parquet as pq

from .http import utcnow
from .live import live_rows
from .openaq import archive_catalog, archive_rows, object_paths
from .processing import SCHEMA_VERSION, TRAIN_END, WEATHER, freshness, station_hour
from .stations import POLLUTANTS
from .storage import exclusive, load, save, sync, write
from .weather import weather_rows

VIEW = "global_air_quality_hourly"
VIEW_SQL = f"CREATE OR REPLACE VIEW {VIEW} AS\nSELECT * FROM read_parquet('table/year=*/*.parquet', hive_partitioning=false);\n"
UNITS = dict(zip(WEATHER, ["°C", "%", "mm", "m/s", "°", "hPa", "%", "W/m²", "m"]))
UNITS.update({p: "µg/m³" for p in POLLUTANTS})
UNITS.update(dict(latitude="°", longitude="°", weather_grid_latitude="°", weather_grid_longitude="°",
                  elevation="m", observation_age_minutes="min"))
DESCRIPTIONS = {
    "pm25_fetched_at": "Pipeline receipt timestamp for the selected PM2.5 observation",
    "pm25_archive_object_modified_at": "S3 object LastModified for selected PM2.5; not source measurement publication",

    "station_id": "Stable identifier of the validated OpenAQ deployment",
    "station_name": "OpenAQ location display name",
    "datetime_utc": "UTC end of the monitored hour, exclusive end of [t-1h,t)",
    "location_id": "OpenAQ integer location identifier",
    "city": "Source locality or documented manual verification",
    "country": "ISO 3166-1 alpha-2 country code",
    "continent": "Assigned from the verified country code",
    "latitude": "WGS84 deployment latitude",
    "longitude": "WGS84 deployment longitude",
    "timezone": "IANA time zone of the deployment",
    "elevation": "Grid-derived elevation returned by Open-Meteo",
    "aq_provider": "Location data provider attributed by OpenAQ",
    "aq_owner": "Location owner recorded by OpenAQ",
    "aq_metadata_url": "OpenAQ location metadata URL",
    "aq_fetched_at": "Latest local receipt timestamp among selected pollutant values on this row",
    "data_license": "Verified OpenAQ location license active for the source measurement",
    "qc_flag": "Bit mask: 1 missing PM2.5, 2 invalid value/unit, 4 coordinate mismatch, 8 S3/API disagreement, 16 PM2.5 over 1000 retained, 32 OpenAQ source flag",
    "weather_model": "Open-Meteo model domain",
    "weather_product": "Reanalysis or operational_model, which is a separate model product",
    "weather_run": "Operational model availability-time token. Null for reanalysis",
    "weather_grid_latitude": "Latitude of the Open-Meteo model grid cell",
    "weather_grid_longitude": "Longitude of the Open-Meteo model grid cell",
    "weather_fetched_at": "Local receipt time of the weather API payload",
    "observation_age_minutes": "AQ receipt minus measured hour end. Historical values are acquisition lag",
    "year": "UTC calendar year",
    "month": "UTC calendar month (1–12)",
    "day": "UTC day of month",
    "local_hour": "Local wall-clock hour (0–23) using IANA DST rules",
    "day_of_week": "Local Monday=0 through Sunday=6",
    "is_weekend": "True on local Saturday and Sunday",
    "hour_sin": "Sine encoding of local hour",
    "hour_cos": "Cosine encoding of local hour",
    "month_sin": "Sine encoding of local month",
    "month_cos": "Cosine encoding of local month",
    "temperature": "Model air temperature at 2 m at t",
    "humidity": "Model relative humidity at 2 m at t",
    "precipitation": "Model precipitation summed over the preceding hour",
    "wind_speed": "Model wind speed at 10 m at t",
    "wind_direction": "Model wind direction at 10 m at t",
    "pressure": "Model surface pressure at t",
    "cloud_cover": "Model total cloud cover at t",
    "solar_radiation": "Model global horizontal shortwave radiation averaged over the preceding hour",
    "boundary_layer_height": "Model boundary-layer height at t",
}
NAMES = dict(pm25="PM2.5", pm10="PM10", no2="nitrogen dioxide", o3="ozone", so2="sulfur dioxide", co="carbon monoxide")
for pollutant, name in NAMES.items():
    DESCRIPTIONS[pollutant] = f"Hourly observed {name} concentration reported by the selected sensor"
    DESCRIPTIONS[f"{pollutant}_valid"] = f"Valid observed {name} is present"
    DESCRIPTIONS[f"{pollutant}_sensor_id"] = f"OpenAQ sensor ID for {name}"
    DESCRIPTIONS[f"{pollutant}_aq_source"] = f"OpenAQ S3 or v3 transport for {name}"
    DESCRIPTIONS[f"{pollutant}_source_key"] = f"S3 object key or API endpoint supplying {name}"
for hours in (1, 3, 6, 12, 24, 48):
    key = f"pm25_lag{hours}"
    DESCRIPTIONS[key], UNITS[key] = f"Observed PM2.5 at t minus {hours} UTC hours", "µg/m³"
for hours in (3, 6, 12, 24):
    key = f"pm25_rolling_mean_{hours}h"
    DESCRIPTIONS[key], UNITS[key] = f"Mean PM2.5 over {hours} consecutive prior hours ending t-1h, all required", "µg/m³"
DESCRIPTIONS["pm25_rolling_std_24h"] = "Sample standard deviation over 24 prior consecutive hours ending t-1h"
UNITS["pm25_rolling_std_24h"] = "µg/m³"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def view(connection, root):
    course_pattern = "table/year=*/*.parquet"
    global_pattern = "table/year=*/month=*/*.parquet"
    pattern = global_pattern if (root / "views.sql").is_file() else course_pattern
    path = (root / pattern).resolve().as_posix().replace("'", "''")
    connection.execute(VIEW_SQL.replace(course_pattern, path))


def benchmark_layout(frame, directory):
    result = {}
    with TemporaryDirectory(dir=directory, prefix=".layout-") as temporary:
        root = Path(temporary)
        for keys in (["year"], ["year", "month"]):
            label = "-".join(keys)
            dest = root / label
            dest.mkdir()
            started = perf_counter()
            for group, subset in frame.groupby(keys):
                name = "-".join(map(str, group))
                subset.to_parquet(dest / f"{name}.parquet", index=False, compression="zstd")
            written = perf_counter() - started
            files = list(dest.glob("*.parquet"))
            started = perf_counter()
            with duckdb.connect() as con:
                con.execute("SELECT count(*), avg(pm25) FROM read_parquet(?) WHERE year=2025", [str(dest / "*.parquet")]).fetchone()
            result[label] = dict(write_seconds=round(written, 4), read_seconds=round(perf_counter() - started, 4),
                                 bytes=sum(p.stat().st_size for p in files), files=len(files),
                                 sample_rows=len(frame))
    return result


def write_csv(path, records):
    pd.DataFrame(records).to_csv(path, index=False, encoding="utf-8")


def log_summary(log_dir, snapshot_log):
    counters = defaultdict(Counter)
    with gzip.open(snapshot_log, "wb") as out:
        for path in sorted(log_dir.glob("requests*.jsonl")):
            with path.open("rb") as source:
                for line in source:
                    if not line.endswith(b"\n") or not line.strip():
                        continue
                    try:
                        row = json.loads(line)
                        provider = counters[row["provider"]]
                    except (ValueError, KeyError):
                        counters["log_integrity"]["unreadable_lines"] += 1
                        continue
                    out.write(line)
                    provider["attempts"] += 1
                    provider["estimated_weight"] += row["weight"]
                    provider[f'http_{row["status"]}'] += 1
                    provider["validated"] += row["outcome"] == "ok"
    return counters


def release_data(root, raw, stations, candidates, paths, start, end, *, minimum=720,
                 mode="course", live_status=None, future_paths=(), train_end=TRAIN_END,
                 validation_end=datetime(2026, 7, 1, tzinfo=UTC), fresh_hours=3, delayed_hours=24,
                 base_snapshot=None):
    root = Path(root)
    root.parent.mkdir(parents=True, exist_ok=True)
    with exclusive(root.parent / ".release.lock"):
        if root.exists():
            raise FileExistsError(f"Release directory already exists: {root}")
        stage = root.parent / f".{root.name}.{uuid4().hex}.staging"
        stage.mkdir()
        summary = _materialize(stage, raw, stations, candidates, paths, start, end, minimum, mode,
                               live_status or {}, future_paths, train_end, validation_end, fresh_hours, delayed_hours,
                               pinned_archive(base_snapshot))
        # Publish after the verification query and manifest succeed. Failed stages stay inspectable.
        os.rename(stage, root)
    return summary


def _materialize(stage, raw, stations, candidates, paths, start, end, minimum, mode, live_status,
                 future_paths, train_end, validation_end, fresh_hours, delayed_hours, pinned):
    totals, coverage, samples, selected, fresh, decisions, qc = Counter(), [], [], [], [], {}, Counter()
    by_station_weather = defaultdict(list)
    available_paths = set(paths) | set(future_paths)
    future_paths = set(future_paths)
    for path in sorted(available_paths):
        record = load(Path(path))
        for station_id in record["station_ids"]:
            by_station_weather[station_id].append(path)
    saved_at = utcnow()
    schema = layout = None
    def prepare(station):
        station_id = station["station_id"]
        rows = chain(archive_rows(raw / "s3", station, start, end, pinned.get(station_id, ())),
                     live_rows(raw / "live", station))
        weather = list(weather_rows(by_station_weather[station_id], station_id))
        return station_hour(station, start, end, rows, weather, train_end)

    for station, (frame, stats, sensors) in prepared_stations(stations, prepare):
        station_id = station["station_id"]
        train_pm25 = int((frame.datetime_utc.lt(train_end) & frame.pm25_valid).sum())
        joined_train = int((frame.datetime_utc.lt(train_end) & frame.pm25_valid & frame.temperature.notna()).sum())
        valid = int(frame.pm25_valid.sum())
        decisions[station["location_id"]] = dict(training_pm25_hours=train_pm25, all_pm25_hours=valid,
                                                 joint_training_hours=joined_train)
        if mode == "course" and min(train_pm25, joined_train) < minimum:
            decisions[station["location_id"]]["decision"] = "insufficient_training_coverage"
            continue
        decisions[station["location_id"]]["decision"] = "included"
        selected.append(dict(station, selected_sensors=sensors))
        qc.update(stats)
        totals.update({"rows": len(frame), **{key: int(frame[key].count()) for key in POLLUTANTS + tuple(WEATHER)}})
        total_joint = int((frame.pm25_valid & frame.temperature.notna()).sum())
        totals["pm25_weather_join"] += total_joint
        fresh.append(dict(freshness(frame, saved_at, fresh_hours, delayed_hours),
                          station_name=station["station_name"], country=station["country"],
                          explorer_metadata_latest_utc=station.get("explorer_latest"),
                          collector_status=live_status.get(station_id, {}).get("status", "historical_only"),
                          collector_reason=live_status.get(station_id, {}).get("reason")))
        for (year, month), subset in frame.groupby(["year", "month"], sort=True):
            coverage.append(dict(station_id=station_id, country=station["country"], continent=station["continent"],
                                 year=int(year), month=int(month), rows=len(subset),
                                 **{name: int(subset[name].count()) for name in POLLUTANTS + tuple(WEATHER)}))
        samples.append(frame.loc[frame.pm25_valid].head(4))
        if schema is None:
            layout = benchmark_layout(frame, stage)
        for year, subset in frame.groupby("year", sort=True):
            target = stage / "table" / f"year={year}" / f"{station_id}.parquet"
            target.parent.mkdir(parents=True, exist_ok=True)
            subset.to_parquet(target, index=False, compression="zstd", row_group_size=744)
            sync(target)
            current = pq.read_schema(target).remove_metadata()
            if schema is not None and schema != current:
                raise ValueError("Station Parquet schema mismatch")
            schema = current
        print(f"{mode}: {station_id}, {valid:,} observed PM2.5 hours, {total_joint:,} joined", flush=True)
    if schema is None:
        raise ValueError("No stations meet the release criteria")
    if schema.names != list(dict.fromkeys(schema.names)) or set(schema.names) != set(DESCRIPTIONS):
        raise ValueError("Data dictionary and schema differ")
    write(stage / "global_air_quality_hourly.sql", VIEW_SQL.encode())
    with duckdb.connect() as con:
        con.execute("SET TimeZone='UTC'")
        view(con, stage)
        total, unique, labels, future, first, last = con.execute(f"""
            SELECT count(*), count(DISTINCT (station_id, datetime_utc)), count(pm25),
                   count(*) FILTER (WHERE datetime_utc > ?), min(datetime_utc), max(datetime_utc)
            FROM {VIEW}
        """, [end]).fetchone()
        if total != unique or total != totals["rows"] or totals["pm25"] != labels or future:
            raise ValueError("Release validation failed")
    save(stage / "schema.json", dict(version=SCHEMA_VERSION, table=VIEW,
                                    primary_key=["station_id", "datetime_utc"],
                                    columns=[dict(name=f.name, type=str(f.type), unit=UNITS.get(f.name),
                                                  description=DESCRIPTIONS[f.name]) for f in schema]))
    end_exclusive = last + timedelta(hours=1)
    save(stage / "splits.json", dict(
        table=VIEW, type="utc_half_open", fixed=(mode == "course"),
        splits={
            "train": [first.isoformat(), min(train_end, end_exclusive).isoformat()],
            "validation": [min(train_end, end_exclusive).isoformat(), min(validation_end, end_exclusive).isoformat()],
            "test": [min(validation_end, end_exclusive).isoformat(), end_exclusive.isoformat()],
        },
        origin_and_target_must_share_split=True,
        target_mask="pm25_valid",
        era5_allowed_for_operational_features=False,
    ))
    save(stage / "stations.json", selected)
    write_csv(stage / "station_selection.csv", [
        {**{key: s.get(key) for key in ("location_id", "station_id", "station_name", "country", "continent",
                                       "city", "provider", "discovery_region", "screening", "metadata_url")},
         "decision": "eligible_not_acquired" if s["screening"] == "eligible_metadata" else s["screening"],
         **decisions.get(s["location_id"], {})} for s in candidates
    ])
    write_csv(stage / "freshness.csv", fresh)
    write_csv(stage / "coverage_station_month.csv", coverage)
    pd.concat(samples, ignore_index=True).to_csv(stage / "sample.csv", index=False)
    save(stage / "layout_benchmark.json", layout)
    weather_future = [row | {"station_id": station["station_id"]}
                      for station in selected for row in weather_rows(future_paths, station["station_id"])
                      if datetime.fromisoformat(row["datetime_utc"]) > saved_at]
    if weather_future:
        write_csv(stage / "future_weather.csv", weather_future)
    save(stage / "live_status.json", live_status)
    with gzip.open(stage / "source_inventory.jsonl.gz", "wt", encoding="utf-8") as stream:
        for record in source_inventory(raw, selected, by_station_weather, start, end, pinned):
            stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    budget = log_summary(raw / "logs", stage / "collection_requests.jsonl.gz")
    country_counts = Counter(s["country"] for s in selected)
    continent_counts = Counter(s["continent"] for s in selected)
    observed_cities = {(s["country"], s["city"].casefold()) for s in selected if s["city"]}
    parquet_bytes = sum(p.stat().st_size for p in (stage / "table").rglob("*.parquet"))
    summary = dict(schema_version=SCHEMA_VERSION, mode=mode, generated_utc=saved_at.isoformat(),
                   start_utc=first.isoformat(), end_utc=last.isoformat(), rows=total, columns=len(schema),
                   valid_pm25=labels, duplicate_keys=total-unique, missing={key: round(1-totals[key]/total, 6)
                   for key in POLLUTANTS + tuple(WEATHER)}, joined_pm25_weather=totals["pm25_weather_join"],
                   station_count=len(selected), countries=dict(country_counts), continents=dict(continent_counts),
                   verified_cities=len(observed_cities), parquet_bytes=parquet_bytes, qc=dict(qc),
                   freshness=dict(Counter(item["status"] for item in fresh)), request_budget=budget,
                   model_weather_future_rows=len(weather_future), freshness_threshold_hours=[fresh_hours, delayed_hours],
                   train_end_utc=train_end.isoformat())
    entries = [dict(path=p.relative_to(stage).as_posix(), bytes=p.stat().st_size, sha256=sha256(p))
               for p in sorted(stage.rglob("*")) if p.is_file()]
    save(stage / "manifest.json", dict(summary, artifacts=entries))
    entries.append(dict(path="manifest.json", sha256=sha256(stage / "manifest.json")))
    write(stage / "SHA256SUMS", "".join(f"{item['sha256']}  {item['path']}\n" for item in entries).encode())
    return summary


def pinned_archive(snapshot):
    records = defaultdict(list)
    if snapshot:
        with gzip.open(Path(snapshot) / "source_inventory.jsonl.gz", "rt", encoding="utf-8") as source:
            for line in source:
                item = json.loads(line)
                if item["source"] == "openaq_s3":
                    records[item["station_id"]].append(item)
    return records


def source_inventory(raw, stations, by_station_weather, start, end, pinned):
    for station in stations:
        station_id, location = station["station_id"], station["location_id"]
        for obj in archive_catalog(raw / "s3", location, start, end, pinned.get(station_id, ())):
            _, marker = object_paths(raw / "s3", location, obj)
            if marker.is_file():
                yield dict(load(marker), station_id=station_id, source="openaq_s3")
        for path in sorted((raw / "live" / str(location)).glob("sensor-*.json")):
            yield dict(station_id=station_id, source="openaq_v3", key=path.name, sha256=sha256(path))
        for path in by_station_weather[station_id]:
            yield dict(station_id=station_id, source="open-meteo", key=Path(path).name, sha256=sha256(Path(path)))


def prepared_stations(stations, prepare):
    # Bound the number of frames held in memory while overlapping cache reads.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for offset in range(0, len(stations), 4):
            batch = stations[offset:offset + 4]
            yield from zip(batch, pool.map(prepare, batch))


def check_release(root):
    root = Path(root).resolve()
    for line in (root / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = (root / name).resolve()
        if root not in path.parents or sha256(path) != expected:
            raise ValueError(f"Checksum mismatch: {name}")
    manifest = load(root / "manifest.json")
    with duckdb.connect() as con:
        view(con, root)
        actual = con.execute(f"SELECT count(*), count(DISTINCT (station_id, datetime_utc)), count(pm25) FROM {VIEW}").fetchone()
    if actual != (manifest["rows"], manifest["rows"], manifest["valid_pm25"]):
        raise ValueError("Release counts or primary key failed verification")
    return {"verified": True, "rows": actual[0], "valid_pm25": actual[2]}
