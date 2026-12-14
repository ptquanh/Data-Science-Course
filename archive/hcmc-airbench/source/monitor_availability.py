"""Poll recent NOAA cycles and retain first successful receipt of each GRIB field."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
import sqlite3
from time import sleep
from zoneinfo import ZoneInfo

import requests

import noaa
from v1_common import WORK, json_file
from sources import OPENAQ

LEDGER = WORK / "availability" / "noaa_monitor.sqlite"


def attempt(work):
    init, lead = work
    valid = init + timedelta(hours=lead)
    key = f"{init:%Y%m%d%H}-{lead:03d}"
    try:
        record, _ = noaa.extract(valid, lead)
        return (key, init.isoformat(), valid.isoformat(), lead, "received",
                record["collected_at_utc"], record["url"], json.dumps(record))
    except (ValueError, OSError, RuntimeError, requests.RequestException) as error:
        code = getattr(getattr(error, "response", None), "status_code", None)
        status = f"http_{code}" if code else type(error).__name__
        return (key, init.isoformat(), valid.isoformat(), lead, status,
                datetime.now(timezone.utc).isoformat(), noaa.obj_url(init, lead), str(error))


def poll(hours_back, leads, workers):
    now = datetime.now(timezone.utc)
    cycle = now.replace(hour=now.hour // 6 * 6, minute=0, second=0, microsecond=0)
    cycles = [cycle-timedelta(hours=h) for h in range(0, hours_back+1, 6)]
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    noaa.CACHE = LEDGER.parent / "point_cache"
    with sqlite3.connect(LEDGER) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS attempts
                       (field_id TEXT, init_time_utc TEXT, valid_time_utc TEXT, lead_h INTEGER,
                        status TEXT, event_time_utc TEXT, url TEXT, detail TEXT,
                        PRIMARY KEY(field_id, event_time_utc, status))""")
        con.execute("""CREATE TABLE IF NOT EXISTS first_receipt
                       (field_id TEXT PRIMARY KEY, init_time_utc TEXT, valid_time_utc TEXT,
                        lead_h INTEGER, first_success_utc TEXT, archive_url TEXT, metadata TEXT)""")
        complete = {row[0] for row in con.execute("SELECT field_id FROM first_receipt")}
        tasks = [(init, lead) for init in cycles for lead in leads
                 if f"{init:%Y%m%d%H}-{lead:03d}" not in complete]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for row in pool.map(attempt, tasks):
                con.execute("INSERT OR IGNORE INTO attempts VALUES (?,?,?,?,?,?,?,?)", row)
                if row[4] == "received":
                    con.execute("INSERT OR IGNORE INTO first_receipt VALUES (?,?,?,?,?,?,?)",
                                (*row[:4], *row[5:]))
                con.commit()
        checks = dict(con.execute("SELECT status, COUNT(*) FROM attempts GROUP BY status"))
        latest = con.execute("SELECT max(first_success_utc) FROM first_receipt").fetchone()[0]
    result = dict(status_counts=checks, latest_receipt_utc=latest,
                  checked_at_utc=now.isoformat(), new_fields_checked=len(tasks),
                  meaning="First successful download by this collector; an upper bound on availability at this endpoint, not original publication.")
    json_file(WORK / "availability_acceptance.json", result)
    print(result, flush=True)


def poll_cmt8(number_of_days):
    """Capture daily aggregate objects and their first confirmed receipt, separately from NOAA."""
    directory = LEDGER.parent / "cmt8_daily"
    directory.mkdir(parents=True, exist_ok=True)
    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    statuses = {}
    for offset in range(number_of_days):
        day = today - timedelta(days=offset)
        file = directory / f"location-3276359-{day:%Y%m%d}.csv.gz"
        receipt = directory / f"{day:%Y%m%d}-receipt.json"
        if receipt.exists():
            statuses[day.isoformat()] = "cached"
            continue
        url = f"{OPENAQ}records/csv.gz/locationid=3276359/year={day:%Y}/month={day:%m}/{file.name}"
        try:
            response = None
            for retry in range(3):
                response = requests.get(url, timeout=(8, 18))
                if response.status_code < 500:
                    break
                sleep(retry+1)
            if response.status_code != 200:
                statuses[day.isoformat()] = f"http_{response.status_code}"
                continue
            payload = response.content
            assert gzip.decompress(payload).startswith(b'"location_id"')
            received = datetime.now(timezone.utc).isoformat()
            if not file.exists():
                temporary = file.with_suffix(".partial")
                temporary.write_bytes(payload)
                temporary.replace(file)
            assert file.read_bytes() == payload, f"Historical archive object changed: {file.name}"
            json_file(receipt, dict(url=url, collected_at_utc=received,
                                   sha256=hashlib.sha256(payload).hexdigest(),
                                   archive_last_modified=response.headers.get("Last-Modified"),
                                   interpretation="First confirmed receipt of daily aggregate file."))
            statuses[day.isoformat()] = "received"
        except (requests.RequestException, OSError) as error:
            statuses[day.isoformat()] = type(error).__name__
    json_file(WORK / "observation_receipt_probe.json", dict(
        requested_days=number_of_days, status_by_local_archive_day=statuses,
        checked_at_utc=datetime.now(timezone.utc).isoformat(),
    ))
    print("OpenAQ daily collector", statuses, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours-back", type=int, default=24)
    parser.add_argument("--leads", nargs="+", type=int, default=noaa.LEADS, choices=noaa.LEADS)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--cmt8-days", type=int, default=0, help="Also probe recent days of OpenAQ CMT8 daily aggregates")
    parser.add_argument("--interval-minutes", type=int, help="Repeat until stopped, with persistent checkpoints")
    args = parser.parse_args()
    if args.interval_minutes is not None and args.interval_minutes < 1:
        parser.error("--interval-minutes must be positive")
    while True:
        poll(args.hours_back, args.leads, args.workers)
        if args.cmt8_days:
            poll_cmt8(args.cmt8_days)
        if args.interval_minutes is None:
            break
        sleep(args.interval_minutes * 60)
