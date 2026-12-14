"""Catalog normalization and persistent coverage-first work queue."""
from collections import Counter, defaultdict
from datetime import timedelta
from contextlib import closing
import json
from math import isfinite
import sqlite3
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pyarrow as pa
import pyarrow.parquet as pq

from .global_catalog import connect
from .openaq import timestamp
from .processing import conversion
from .stations import COUNTRIES, POLLUTANTS, REUSE
from .storage import exclusive, load, save

EXTRA_REGIONS = {
    "-99": "Asia", "MF": "North America", "SL": "Africa", "SM": "Europe", "MC": "Europe",
    "DZ": "Africa", "AD": "Europe", "TM": "Asia", "GI": "Europe", "AQ": "Antarctica",
    "CW": "North America", "TT": "North America", "GD": "North America", "CV": "Africa",
    "JE": "Europe", "SB": "Oceania", "TV": "Oceania", "MV": "Asia", "FK": "South America", "GU": "Oceania",
}
# Official license flags are necessary; named bespoke terms still need review.
OPEN_V3_LICENSE_IDS = {10, 30, 31, 32, 33, 34, 38, 39, 41}
METEOROLOGICAL_PARAMETERS = {"temperature", "relativehumidity", "humidity", "rh", "pressure", "wind_speed", "wind_direction"}
HOUR = timedelta(hours=1)


def normalize(row, licenses, cutoff, *, first_year=2024):
    location = row["id"]
    country = (row.get("country") or {}).get("code")
    coord = row.get("coordinates") or {}
    lat, lon = coord.get("latitude"), coord.get("longitude")
    coords_ok = isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and -90 <= lat <= 90 and -180 <= lon <= 180
    tz = row.get("timezone")
    try:
        ZoneInfo(tz)
        timezone_ok = True
    except (TypeError, ValueError, ZoneInfoNotFoundError):
        timezone_ok = False
    tests = {}
    sensor_meta = []
    for sensor in row.get("sensors") or []:
        parameter = sensor.get("parameter") or {}
        pollutant = parameter.get("name")
        unit = parameter.get("units")
        sensor_meta.append(dict(sensor_id=sensor["id"], name=sensor.get("name"), pollutant=pollutant, unit=unit,
                                parameter_id=parameter.get("id")))
        if pollutant in POLLUTANTS and isfinite(conversion(1, unit)):
            tests[str(sensor["id"])] = pollutant
    rights = []
    for item in row.get("licenses") or []:
        official = licenses.get(item.get("id"), {})
        clear = (official.get("redistributionAllowed") is True and official.get("modificationAllowed") is True
                 and (item.get("name") in REUSE or item.get("id") in OPEN_V3_LICENSE_IDS))
        rights.append(dict(id=item.get("id"), name=item.get("name"), start=item.get("dateFrom"),
                           end=item.get("dateTo"), attribution=item.get("attribution"),
                           official_url=official.get("sourceUrl"), verified_reuse=clear))
    latest = (row.get("datetimeLast") or {}).get("utc")
    first = (row.get("datetimeFirst") or {}).get("utc")
    latest_hour = timestamp(latest) if latest else None
    act = "unknown" if not latest_hour else "active_7d" if latest_hour >= cutoff - timedelta(days=7) else "historical"
    has_pm = any(s["pollutant"] == "pm25" for s in sensor_meta)
    has_target = any(s["pollutant"] in POLLUTANTS for s in sensor_meta)
    continent = COUNTRIES.get(country) or EXTRA_REGIONS.get(country)
    provider = row.get("provider") or {}
    usable_license = any(x["verified_reuse"] and (not x["end"] or x["end"] >= f"{first_year}-01-01") for x in rights)
    if row.get("isMobile") is not False:
        reason = "mobile_or_unverified_deployment"
    elif not coords_ok or not timezone_ok or not country or not continent:
        reason = "incomplete_geography"
    elif not provider.get("id"):
        reason = "unverified_provider"
    elif not has_target:
        reason = "no_supported_pollutant"
    elif not tests:
        reason = "no_convertible_sensor_unit"
    elif not usable_license:
        reason = "redistribution_unverified"
    elif latest_hour and latest_hour.year < first_year:
        reason = "outside_target_period"
    else:
        reason = "eligible_metadata"
    return dict(location_id=location, station_id=f"openaq-{location}", station_name=row.get("name"),
                city=row.get("locality"), country=country, continent=continent,
                latitude=lat, longitude=lon, timezone=tz, provider=provider.get("name"), provider_id=provider.get("id"),
                owner=(row.get("owner") or {}).get("name"), licenses=rights, sensors=tests, sensor_metadata=sensor_meta,
                first=first, latest=latest, activity=act, is_mobile=row.get("isMobile"), is_monitor=row.get("isMonitor"),
                has_pm25=has_pm, has_other_pollutants=any(s["pollutant"] and s["pollutant"] != "pm25" and
                    s["pollutant"] not in METEOROLOGICAL_PARAMETERS for s in sensor_meta),
                redistributable_metadata=usable_license, eligibility=reason,
                metadata_url=f"https://docs.openaq.org/resources/locations#key-fields",
                source_location_url=f"https://explore.openaq.org/locations/{location}")


def queue_connect(root):
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / "jobs.sqlite", timeout=45)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS stations (
            id INTEGER PRIMARY KEY, station_id TEXT UNIQUE NOT NULL, country TEXT, continent TEXT,
            priority INTEGER NOT NULL, activity TEXT, fresh_rank INTEGER, payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY, location_id INTEGER NOT NULL, phase TEXT NOT NULL, start_utc TEXT NOT NULL,
            end_utc TEXT NOT NULL, priority INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0, summary TEXT,
            UNIQUE(location_id, phase, start_utc, end_utc)
        );
        CREATE INDEX IF NOT EXISTS tasks_priority ON tasks(phase,state,priority,id);
        CREATE INDEX IF NOT EXISTS stations_country_idx ON stations(country,id);
        CREATE TABLE IF NOT EXISTS sensor_selection (location_id INTEGER PRIMARY KEY, payload TEXT NOT NULL);
    """)
    return db


def historical_ranges(start, end):
    while start <= end:
        finish = min(start + timedelta(days=90) - HOUR, end)
        yield start, finish
        start = finish + HOUR


def split_pending_history(root):
    """Upgrade earlier unsplit P2 plans while preserving all attempted jobs."""
    with exclusive(root / "archive.worker.lock", timeout=4), closing(queue_connect(root)) as db, db:
        tasks = db.execute("""
            SELECT t.id,location_id,start_utc,end_utc,t.priority,payload FROM tasks t JOIN stations s ON s.id=t.location_id
            WHERE phase='P2' AND state='pending' AND attempts=0 AND julianday(end_utc)-julianday(start_utc) >= 90
            """).fetchall()
        for task in tasks:
            chunks = historical_ranges(timestamp(task["start_utc"]), timestamp(task["end_utc"]))
            station = json.loads(task["payload"])
            first = timestamp(station.get("first") or task["start_utc"])
            last = timestamp(station.get("latest") or task["end_utc"])
            db.executemany("""
                INSERT OR IGNORE INTO tasks(location_id,phase,start_utc,end_utc,priority) VALUES(?,'P2',?,?,?)
                """, [(task["location_id"], start.isoformat(), end.isoformat(), task["priority"])
                      for start, end in chunks if start <= last and end >= first])
            db.execute("DELETE FROM tasks WHERE id=?", [task["id"]])
    return len(tasks)


CATALOG_SCHEMA = pa.schema([
    ("location_id", pa.int64()), ("station_id", pa.string()), ("station_name", pa.string()), ("country", pa.string()),
    ("continent", pa.string()), ("city", pa.string()), ("latitude", pa.float64()), ("longitude", pa.float64()),
    ("timezone", pa.string()), ("provider_id", pa.int64()), ("provider", pa.string()), ("owner", pa.string()),
    ("is_mobile", pa.bool_()), ("is_monitor", pa.bool_()), ("has_pm25", pa.bool_()), ("has_other_pollutants", pa.bool_()),
    ("first", pa.string()), ("latest", pa.string()), ("activity", pa.string()), ("eligibility", pa.string()),
    ("redistributable_metadata", pa.bool_()), ("licenses_json", pa.string()), ("sensors_json", pa.string()),
    ("raw_location_json", pa.string()),
])
SENSOR_SCHEMA = pa.schema([
    ("location_id",pa.int64()),("sensor_id",pa.int64()),("name",pa.string()),("pollutant",pa.string()),
    ("unit",pa.string()),("parameter_id",pa.int64()),
])


def export_and_plan(catalog, root, cutoff, baseline):
    state = load(catalog/"discovery.json")
    if not state or not state["location_pagination_complete"]:
        raise ValueError("Complete catalog pagination before planning the coverage sweep")
    refs = {item["id"]:item for item in load(catalog/"licenses.json")["records"]}
    frozen = {s["location_id"]:s for s in load(baseline/"stations.json")}
    country_groups = defaultdict(list)
    reasons, activities, continents, deployments, pollutants, licenses = (Counter() for _ in range(6))
    sensor_count = 0
    with closing(connect(catalog)) as source, \
            pq.ParquetWriter(catalog/"locations.parquet", CATALOG_SCHEMA, compression="zstd") as out, \
            pq.ParquetWriter(catalog/"sensors.parquet", SENSOR_SCHEMA, compression="zstd") as sensors:
        cursor = source.execute("SELECT payload FROM locations ORDER BY id")
        while batch := cursor.fetchmany(1000):
            metadata, raw_sensors = [], []
            for raw, in batch:
                item = normalize(json.loads(raw), refs, cutoff)
                reasons[item["eligibility"]] += 1
                activities[item["activity"]] += 1
                continents[item["continent"] or "Unknown"] += 1
                deployments[{True: "mobile", False: "fixed", None: "unknown"}[item["is_mobile"]]] += 1
                pollutants["pm25" if item["has_pm25"] else "other_pollutants_only"
                           if item["has_other_pollutants"] else "neither"] += 1
                licenses["redistribution_verified_metadata" if item["redistributable_metadata"]
                         else "redistribution_unverified_metadata"] += 1
                metadata.append(dict(item, licenses_json=json.dumps(item["licenses"], ensure_ascii=False),
                                     sensors_json=json.dumps(item["sensor_metadata"], ensure_ascii=False),raw_location_json=raw))
                raw_sensors.extend(dict(s,location_id=item["location_id"]) for s in item["sensor_metadata"])
                if item["eligibility"] == "eligible_metadata":
                    existing = frozen.get(item["location_id"])
                    if existing:
                        item.update({name:existing[name] for name in
                                     ("station_id","latitude","longitude","timezone","selected_sensors")})
                    country_groups[item["country"]].append(item)
            out.write_table(pa.Table.from_pylist(metadata,schema=CATALOG_SCHEMA))
            if raw_sensors:
                sensors.write_table(pa.Table.from_pylist(raw_sensors,schema=SENSOR_SCHEMA))
                sensor_count += len(raw_sensors)
    def station_rank(item):
        recent = timestamp(item["latest"]).timestamp() if item["latest"] else 0
        return (item["activity"] != "active_7d", not item["has_pm25"], -recent, not item["is_monitor"], item["location_id"])
    min_time = timestamp("2024-01-01T00:00:00Z")
    phases = [
        ("P0", cutoff-timedelta(days=30)+HOUR, cutoff),
        ("P1", cutoff-timedelta(days=90)+HOUR, cutoff-timedelta(days=30)),
        ("P2", min_time, cutoff-timedelta(days=90)),
    ]
    with closing(queue_connect(root)) as db, db:
        for code, items in sorted(country_groups.items()):
            for rank, item in enumerate(sorted(items,key=station_rank)):
                # Interleave countries without a permanent cap. Historical-only
                # locations still receive P2 jobs and are visible in catalog.
                active = item["activity"] == "active_7d"
                priority = (0 if active else 1_000_000) + rank*10 + (0 if item["continent"] in
                                  {"Africa","South America","Asia"} else 1)
                db.execute("INSERT OR IGNORE INTO stations VALUES (?,?,?,?,?,?,?,?)",
                           (item["location_id"],item["station_id"],code,item["continent"],priority,
                            item["activity"],rank,json.dumps(item,ensure_ascii=False)))
                for phase, start, end in phases:
                    chunks = historical_ranges(start, end) if phase == "P2" else [(start, end)]
                    for begin, finish in chunks:
                        if item["latest"] and timestamp(item["latest"]) < begin:
                            continue
                        if item["first"] and timestamp(item["first"]) > finish:
                            continue
                        db.execute("INSERT OR IGNORE INTO tasks(location_id,phase,start_utc,end_utc,priority) VALUES(?,?,?,?,?)",
                                   (item["location_id"],phase,begin.isoformat(),finish.isoformat(),priority))
    result = dict(state, sensor_records=sensor_count, eligibility=dict(reasons), activity=dict(activities),
                  deployment=dict(deployments), pollutant_class=dict(pollutants), license_class=dict(licenses),
                  discovered_locations_by_continent=dict(continents), eligible_countries=len(country_groups),
                  eligible_locations=sum(map(len,country_groups.values())), cutoff_utc=cutoff.isoformat())
    save(root/"catalog_summary.json",result)
    return result
