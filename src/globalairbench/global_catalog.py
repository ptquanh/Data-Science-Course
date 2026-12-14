"""Authenticated, resumable global catalog from OpenAQ v3."""
import gzip
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from time import monotonic

import pyarrow as pa
import pyarrow.parquet as pq
from requests import RequestException

from .http import HttpError, utcnow
from .openaq import API, paginate
from .storage import canonical, exclusive, identity, load, save, write

REFS = ("countries", "providers", "licenses")


def connect(root):
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / "catalog.sqlite", timeout=30)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY, country TEXT, provider_id INTEGER, mobile INTEGER,
            first_utc TEXT, latest_utc TEXT, payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS catalog_pages (
            page INTEGER PRIMARY KEY, count INTEGER NOT NULL, duplicate_ids INTEGER NOT NULL,
            digest TEXT NOT NULL UNIQUE, found TEXT, retrieved_utc TEXT NOT NULL, terminal INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS locations_country ON locations(country, latest_utc);
    """)
    return db


def page(http, endpoint, key, number, *, limit):
    def validate(response):
        body = response.json()
        if not isinstance(body.get("results"), list) or not isinstance(body.get("meta"), dict):
            raise ValueError("OpenAQ response is missing results or metadata")
        if body["meta"].get("page", number) != number:
            raise ValueError("OpenAQ returned an unexpected page number")
        if any(not isinstance(row, dict) or not isinstance(row.get("id"), int) for row in body["results"]):
            raise ValueError("OpenAQ returned a malformed catalog identifier")
        return body
    return http.get("openaq", API + endpoint, headers={"X-API-Key": key},
                    params={"page": number, "limit": limit}, validate=validate)


def last_page(body, number, limit):
    effective = body["meta"].get("limit", limit)
    if not isinstance(effective, int) or not 1 <= effective <= limit:
        raise ValueError("OpenAQ catalog returned an invalid page limit")
    rows = body["results"]
    total = body["meta"].get("found")
    # OpenAQ often uses an unknown-total string (e.g. ">1000").
    return not rows or len(rows) < effective or isinstance(total, int) and number * effective >= total


def raw_page(root, endpoint, number, body):
    path = root / "pages" / endpoint / f"{number:05}.json.gz"
    write(path, gzip.compress(canonical(body), mtime=0))


def discover_global(http, root, key, *, limit=1000, max_pages=None):
    if not key:
        raise ValueError("OPENAQ_API_KEY is required for catalog discovery")
    if not 1 <= limit <= 1000:
        raise ValueError("Invalid OpenAQ catalog page size")
    with exclusive(root / ".discovery.lock"), closing(connect(root)) as db:
        settings = load(root / "pagination.json")
        if settings is not None and settings["limit"] != limit:
            raise ValueError("Resume the catalog with its original page size")
        save(root / "pagination.json", {"limit": limit})
        for endpoint in REFS:
            target = root / f"{endpoint}.json"
            if target.is_file():
                continue
            results = {}
            number = 1
            while True:
                body = page(http, endpoint, key, number, limit=limit)
                raw_page(root, endpoint, number, body)
                for item in body["results"]:
                    if item["id"] in results:
                        raise ValueError(f"Duplicate {endpoint} ID across catalog pages")
                    results[item["id"]] = item
                if last_page(body, number, limit):
                    break
                number += 1
            save(target, dict(downloaded_utc=utcnow().isoformat(), records=list(results.values())))
        number, terminal = db.execute(
            "SELECT page,terminal FROM catalog_pages ORDER BY page DESC LIMIT 1"
        ).fetchone() or (0, 0)
        limit_page = number + max_pages if max_pages is not None else None
        while not terminal and (limit_page is None or number < limit_page):
            number += 1
            body = page(http, "locations", key, number, limit=limit)
            rows = body["results"]
            digest = identity([x["id"] for x in rows])
            if db.execute("SELECT 1 FROM catalog_pages WHERE digest=?", (digest,)).fetchone():
                raise ValueError(f"OpenAQ repeated location page {number}")
            raw_page(root, "locations", number, body)
            terminal = last_page(body, number, limit)
            with db:
                before = db.total_changes
                db.executemany("INSERT OR IGNORE INTO locations VALUES (?,?,?,?,?,?,?)", (
                    (x["id"], (x.get("country") or {}).get("code"), (x.get("provider") or {}).get("id"),
                     int(x["isMobile"]) if x.get("isMobile") is not None else None,
                     (x.get("datetimeFirst") or {}).get("utc"), (x.get("datetimeLast") or {}).get("utc"),
                     json.dumps(x, ensure_ascii=False, separators=(",", ":"))) for x in rows
                ))
                duplicates = len(rows) - (db.total_changes - before)
                db.execute("INSERT INTO catalog_pages VALUES(?,?,?,?,?,?,?)",
                           (number, len(rows), duplicates, digest, str(body["meta"].get("found")),
                            utcnow().isoformat(), int(terminal)))
            if number % 10 == 0 or terminal:
                print(f"OpenAQ locations page {number}: {db.execute('SELECT count(*) FROM locations').fetchone()[0]:,} unique",
                      flush=True)
        stats = dict(location_pages=number, location_pagination_complete=bool(terminal),
                     locations=db.execute("SELECT count(*) FROM locations").fetchone()[0],
                     countries_with_locations=db.execute("SELECT count(DISTINCT country) FROM locations").fetchone()[0],
                     duplicate_location_rows=db.execute("SELECT coalesce(sum(duplicate_ids),0) FROM catalog_pages").fetchone()[0],
                     **{endpoint:len(load(root / f"{endpoint}.json")["records"]) for endpoint in REFS})
        save(root / "discovery.json", stats)
    return stats


def sensor_details(http, root, raw, key, *, limit, workers=5):
    """Fill authenticated per-sensor coverage in bounded, resumable batches."""
    if not key or not 1 <= limit <= 100 or not 1 <= workers <= 8:
        raise ValueError("Sensor details require OpenAQ credentials and 1–100 tasks with 1–8 workers")
    directory = root / "sensor-details"
    directory.mkdir(parents=True, exist_ok=True)
    started, timer = utcnow().isoformat(), monotonic()
    cached = set()

    def extract(location, sensors, method):
        if len({s["id"] for s in sensors}) != len(sensors):
            raise ValueError("Duplicate sensor ID in per-location OpenAQ response")
        result = dict(location_id=location, checked_at=utcnow().isoformat(), method=method, sensors=sensors)
        save(directory / f"{location}.json", result)
        return result

    def request(location):
        try:
            sensors = list(paginate(http, f"locations/{location}/sensors", {}, key))
            return extract(location, sensors, "authenticated_location_sensors")
        except (HttpError, ValueError, OSError, RequestException) as error:
            return dict(location_id=location, status="failed", http_status=getattr(error, "status", None),
                        error=type(error).__name__)

    with exclusive(root / "sensor-detail.worker.lock", timeout=4):
        for inventory in (raw / "live").glob("*/inventory.json"):
            if not inventory.parent.name.isdecimal():
                continue
            location = int(inventory.parent.name)
            metadata = load(inventory)
            if metadata.get("method") != "location_sensors" or (directory / f"{location}.json").exists():
                continue
            if metadata.get("metadata", {}).get("id") == location:
                result = extract(location, metadata["sensors"], "authenticated_live_inventory_cache")
                result["checked_at"] = metadata["checked_at"]
                save(directory / f"{location}.json", result)
                cached.add(location)
        complete = {int(path.stem) for path in directory.glob("*.json") if path.stem.isdecimal()}
        previously_failed = {int(path.stem) for path in (directory / "failures").glob("*.json")}
        with closing(connect(root / "catalog")) as db:
            ordered = db.execute("""
                SELECT id FROM (
                    SELECT id,row_number() OVER (PARTITION BY country ORDER BY latest_utc DESC,id) AS country_rank
                    FROM locations
                ) ORDER BY country_rank,id
                """)
            selected, retry = [], []
            for location, in ordered:
                if location in complete:
                    continue
                if location in previously_failed:
                    retry.append(location)
                else:
                    selected.append(location)
                if len(selected) >= limit:
                    break
            selected.extend(retry[:limit-len(selected)])
        results = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for offset in range(0, len(selected), workers):
                batch = list(pool.map(request, selected[offset:offset + workers]))
                results.extend(batch)
                for item in batch:
                    if item.get("status") == "failed":
                        save(directory / "failures" / f"{item['location_id']}.json",
                             dict(item, attempted_at=utcnow().isoformat()))
                if any(s.get("http_status") in {401, 403, 429} for s in batch):
                    break
    run = dict(started=started, finished=utcnow().isoformat(), elapsed_seconds=round(monotonic()-timer, 2),
               log=http.log.name, imported_live_inventory_count=len(cached),
               queried_success_count=sum("sensors" in row for row in results),
               failed=[row for row in results if "sensors" not in row])
    save(root / "runs" / f"sensor-details-{utcnow():%Y%m%dT%H%M%S}.json", run)
    return run


def export_sensor_details(root, destination):
    schema = pa.schema([
        ("location_id", pa.int64()), ("sensor_id", pa.int64()), ("first_utc", pa.string()),
        ("latest_utc", pa.string()), ("checked_at_utc", pa.string()), ("method", pa.string()),
    ])
    locations = sensors = timestamps = 0
    batch = []
    with pq.ParquetWriter(destination, schema, compression="zstd") as out:
        for path in sorted((root / "sensor-details").glob("*.json")):
            result = load(path)
            locations += 1
            for spec in result["sensors"]:
                batch.append(dict(location_id=result["location_id"], sensor_id=spec["id"],
                                  first_utc=(spec.get("datetimeFirst") or {}).get("utc"),
                                  latest_utc=(spec.get("datetimeLast") or {}).get("utc"),
                                  checked_at_utc=result["checked_at"], method=result["method"]))
                sensors += 1
                timestamps += int(bool(batch[-1]["first_utc"] and batch[-1]["latest_utc"]))
            if len(batch) >= 2048:
                out.write_table(pa.Table.from_pylist(batch, schema=schema))
                batch.clear()
        if batch:
            out.write_table(pa.Table.from_pylist(batch, schema=schema))
    return dict(locations_checked=locations, sensor_records_checked=sensors, sensor_records_both_timestamps=timestamps)
