"""Plan and acquire the independently versioned Extended History dataset."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import UTC, datetime, timedelta
import gzip
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow.parquet as pq

from .global_collection import collection, live_refresh, queue_progress
from .global_queue import historical_ranges, normalize, queue_connect
from .http import Http, utcnow
from .openaq import cached_object, fetch_object, list_objects, rows_from_gzip, timestamp
from .processing import HOUR, last_complete, prepare_measurements
from .stations import POLLUTANTS
from .storage import exclusive, load, save

START = datetime(2020, 1, 1, tzinfo=UTC)
RECENT = datetime(2024, 1, 1, tzinfo=UTC)
PHASES = ("H20", "H24", "CATALOG")


def available_ranges(station, start, end):
    if not station["first"] or not station["latest"]:
        return
    first, last = timestamp(station["first"]), timestamp(station["latest"])
    boundary = first.replace(minute=0, second=0, microsecond=0)
    first = boundary + HOUR if first != boundary else first
    if station["activity"] == "active_7d":
        last = end
    start, end = max(start, first), min(end, last.replace(minute=0, second=0, microsecond=0))
    zone = ZoneInfo(station["timezone"])
    spans = []
    for right in station["licenses"]:
        if not right["verified_reuse"]:
            continue
        low = datetime.fromisoformat(right["start"]).replace(tzinfo=zone).astimezone(UTC) if right["start"] else start - HOUR
        high = (datetime.fromisoformat(right["end"]).replace(tzinfo=zone) + timedelta(days=1)
                ).astimezone(UTC) if right["end"] else end
        first_hour = low.replace(minute=0, second=0, microsecond=0) + (2 if low.minute else 1)*HOUR
        begin, stop = max(start, first_hour), min(end, high.replace(minute=0, second=0, microsecond=0))
        if begin <= stop:
            spans.append((begin, stop))
    yield from merge_ranges(spans)


def merge_ranges(ranges):
    current = None
    for start, end in sorted(ranges):
        if current and start <= current[1] + HOUR:
            current = current[0], max(end, current[1])
        else:
            if current:
                yield current
            current = start, end
    if current:
        yield current


def missing_ranges(start, end, checked):
    for low, high in checked:
        if high < start:
            continue
        if low > end:
            break
        if start < low:
            yield start, low - HOUR
        start = max(start, high + HOUR)
        if start > end:
            return
    if start <= end:
        yield start, end


def parent_windows(snapshot):
    spans = defaultdict(list)
    with gzip.open(snapshot / "queue.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row["state"] == "done":
                spans[row["location_id"]].append((timestamp(row["start_utc"]), timestamp(row["end_utc"])))
    return {location: list(merge_ranges(ranges)) for location,ranges in spans.items()}


def plan(root, snapshot, course):
    with exclusive(root / "plan.worker.lock", timeout=4):
        return create_plan(root, snapshot, course)


def create_plan(root, snapshot, course):
    old = load(root / "plan.json")
    if old:
        if old["source"] != snapshot.name:
            raise ValueError("Choose a new history workspace for a different parent milestone")
        return old
    root.mkdir(parents=True, exist_ok=True)
    pinned = load(root / "plan_started.json") or dict(source=snapshot.name, cutoff=last_complete(utcnow()).isoformat())
    if pinned["source"] != snapshot.name:
        raise ValueError("The queue has a different immutable parent")
    save(root / "plan_started.json", pinned)
    cutoff = timestamp(pinned["cutoff"])
    base = {s["location_id"]: s for s in load(course / "stations.json")}
    demos = {3276359, 1100, 5522, 4937213}
    observed = pq.read_table(snapshot / "catalog" / "geography.parquet", columns=["location_id", "country", "continent"])
    geography = {r["location_id"]: r for r in observed.to_pylist()}
    import csv
    with (snapshot / "station_observation_coverage.csv").open(encoding="utf-8", newline="") as stream:
        measured = {int(row["location_id"]): row["station_id"] for row in csv.DictReader(stream)}
    published = parent_windows(snapshot)
    selections = load(snapshot / "selected_sensors.json")
    registry = {entry["id"]:entry for entry in load(snapshot / "catalog" / "licenses.json")["records"]}
    rows = pq.ParquetFile(snapshot / "catalog" / "locations.parquet")
    with exclusive(root / "archive.worker.lock", timeout=4), closing(queue_connect(root)) as db, db:
        for batch in rows.iter_batches(columns=["raw_location_json"], batch_size=1000):
            for item in batch.column(0).to_pylist():
                station = normalize(json.loads(item), registry, cutoff, first_year=START.year)
                location = station["location_id"]
                if station["eligibility"] != "eligible_metadata":
                    continue
                if location in measured:
                    station["station_id"] = measured[location]
                if location in base:
                    for name in ("latitude", "longitude", "timezone"):
                        station[name] = base[location][name]
                    station["selected_sensors"] = base[location]["selected_sensors"]
                elif station["station_id"] in selections:
                    station["selected_sensors"] = selections[station["station_id"]]
                station["sensors"].update({str(s["sensor_id"]): s["pollutant"] for s in station["sensor_metadata"]
                                           if s["pollutant"] in POLLUTANTS})
                for pollutant, sensor in (station.get("selected_sensors") or {}).items():
                    station["sensors"][str(sensor)] = pollutant
                station["historical_period_selection"] = True
                station.update(country=geography[location]["country"], continent=geography[location]["continent"])
                priority = 0 if location in demos else 1 if location in base else 2 if location in measured else 3
                db.execute("INSERT OR IGNORE INTO stations VALUES(?,?,?,?,?,?,?,?)",
                           (location,station["station_id"],station["country"],station["continent"],priority,
                            station["activity"],0,json.dumps(station,ensure_ascii=False)))
                parts = [
                    ("H20" if location in base else "CATALOG", START, RECENT-HOUR),
                    ("H24" if location in measured else "CATALOG", RECENT, cutoff),
                ]
                for phase, start, end in parts:
                    for low, high in available_ranges(station, start, end):
                        for begin, finish in missing_ranges(low, high, published.get(location, [])):
                            db.executemany("""
                                INSERT OR IGNORE INTO tasks(location_id,phase,start_utc,end_utc,priority) VALUES(?,?,?,?,?)
                            """, [(location,phase,a.isoformat(),b.isoformat(),
                                   10 if phase == "H24" and location in base else 0 if phase == "H24" else priority)
                                  for a,b in historical_ranges(begin, finish)])
        summary = dict(start_utc=START.isoformat(), cutoff_utc=cutoff.isoformat(), source=snapshot.name,
                       benchmark_stations=len(base), expansion_observed_stations=len(measured),
                       eligible_stations=db.execute("SELECT count(*) FROM stations").fetchone()[0],
                       reused_published_station_ranges=sum(map(len,published.values())))
    save(root / "plan.json", summary)
    return summary


def probe_early(root, raw, limit):
    if not 1 <= limit <= 24:
        raise ValueError("Choose 1–24 early archive probes")
    http = Http(raw / "logs")
    started = utcnow().isoformat()
    start = datetime(2017, 1, 1, tzinfo=UTC)
    end = START - HOUR
    records = []
    with closing(queue_connect(root)) as db:
        for row in db.execute("SELECT payload FROM stations WHERE priority<=1 ORDER BY priority,id"):
            station = json.loads(row["payload"])
            windows = list(available_ranges(station, start, end))
            if not windows:
                continue
            for lo, hi in windows:
                for year in range(lo.year, hi.year+1):
                    a,b = max(lo.date(), datetime(year,1,1).date()), min(hi.date(),datetime(year,12,31).date())
                    if len(records) >= limit:
                        return save_probe(root, records, http, started)
                    try:
                        objects = list_objects(http, raw / "s3", station["location_id"], year, a, b)
                        record = dict(station_id=station["station_id"], year=year, objects=len(objects),
                                      first_key=objects[0]["key"] if objects else None,
                                      last_key=objects[-1]["key"] if objects else None)
                        if objects:
                            obj = objects[len(objects)//2]
                            cache = raw / "s3"
                            fetch_object(http, cache, station["location_id"], obj)
                            sample, fingerprint = cached_object(cache, station["location_id"], obj)
                            recognized = [r for r in rows_from_gzip(sample, station["location_id"], audit=True)
                                          if station["sensors"].get(str(r["sensor_id"])) == r["pollutant"]]
                            valid, _, _ = prepare_measurements(recognized, station, lo, hi)
                            record.update(sample_key=obj["key"], sample_sha256=fingerprint["sha256"],
                                          sample_valid_records=len(valid),
                                          sample_valid_hours=len({r["datetime_utc"] for r in valid}))
                        records.append(record)
                    except (ValueError, OSError) as error:
                        records.append(dict(station_id=station["station_id"], year=year,error=type(error).__name__))
    return save_probe(root, records, http, started)


def save_probe(root, records, http, started):
    result = dict(started=started, checked_utc=utcnow().isoformat(), requests_log=http.log.name, samples=records)
    save(root / "early_archive_probe.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data/extended-history"))
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--course", type=Path, default=Path("releases/course-v1.1"))
    parser.add_argument("--parent", type=Path, default=Path("releases/global-full/milestone-20261214-geography-metadata-v1"))
    actions = parser.add_subparsers(dest="command", required=True)
    actions.add_parser("plan")
    actions.add_parser("status")
    archive = actions.add_parser("archive")
    archive.add_argument("phase", choices=PHASES)
    archive.add_argument("--tasks", type=int, required=True)
    archive.add_argument("--workers", type=int, default=32)
    archive.add_argument("--s3-rate", type=int)
    archive.add_argument("--retry", action="store_true")
    archive.add_argument("--year", type=int, help="Limit work to tasks intersecting this year")
    early = actions.add_parser("probe-early")
    early.add_argument("--limit", type=int, default=12)
    weather = actions.add_parser("weather")
    weather.add_argument("phase", choices=PHASES)
    weather.add_argument("--source", choices=["native","open-meteo"], default="native")
    weather.add_argument("--tasks", type=int, required=True)
    weather.add_argument("--cache", type=Path, default=Path("data/global-full/weather"))
    gaps = actions.add_parser("weather-gaps")
    gaps.add_argument("snapshot", type=Path)
    gaps.add_argument("--tasks", type=int, default=85)
    gaps.add_argument("--workers", type=int, default=5)
    gaps.add_argument("--cache", type=Path, default=Path("data/global-full/weather"))
    offhour = actions.add_parser("offhour")
    offhour.add_argument("api_samples", type=Path)
    live = actions.add_parser("live")
    live.add_argument("--eligible-observed", action="store_true")
    live.add_argument("--limit", type=int, default=4)
    live.add_argument("--hours", type=int, default=48)
    live.add_argument("--refresh", action="store_true")
    freeze = actions.add_parser("freeze")
    freeze.add_argument("destination", type=Path)
    freeze.add_argument("--inherit", type=Path, help="Preserve every valid pollutant from the previous Extended History milestone")
    freeze.add_argument("--test-report", type=Path)
    freeze.add_argument("--zip", type=Path)
    curve = actions.add_parser("learning-curve")
    curve.add_argument("snapshot", type=Path)
    curve.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "plan":
        result = plan(args.root, args.parent, args.course)
    elif args.command == "status":
        result = queue_progress(args.root)
    elif args.command == "archive":
        if args.year is not None and not START.year <= args.year <= utcnow().year:
            parser.error("Choose a year within the Extended History target period")
        result = collection(args.root, args.raw, args.course, phase=args.phase, limit=args.tasks,
                            workers=args.workers, retry=args.retry, year=args.year,s3_rate=args.s3_rate)
    elif args.command == "weather":
        from .global_weather import backfill_weather

        result = backfill_weather(args.root, args.raw, args.course, source=args.source, phase=args.phase,
                                  limit=args.tasks, include_benchmark=args.phase == "H20",
                                  native_calendar_year=True, cache_root=args.cache)
    elif args.command == "weather-gaps":
        from .history_weather import fill_weather

        result = fill_weather(args.root,args.snapshot,args.course,args.cache,limit=args.tasks,
                              workers=args.workers,include_acquired=True)
    elif args.command == "offhour":
        from .offhour import build_aggregates, profiles

        audit = profiles(args.root,args.raw,args.api_samples)
        shards = build_aggregates(args.root,args.raw,args.course,audit)
        result = dict(validated_sensors=sum(map(len,audit["approved"].values())),
                      hourly_shards=len(shards),station_hours=sum(s["rows"] for s in shards))
    elif args.command == "live":
        ids = (3276359, 1100, 5522, 4937213)
        if args.eligible_observed:
            with closing(queue_connect(args.root)) as db:
                ids = [row[0] for row in db.execute(
                    "SELECT id FROM stations WHERE priority<=2 AND activity='active_7d'")]
            if not ids:
                raise ValueError("There are no active stations in the planned priority cohorts")
        result = live_refresh(args.root, args.raw, args.course,
                              mode="scheduled" if args.eligible_observed else "priority",
                              limit=args.limit, station_ids=ids, hours=args.hours, cooldown=0, refresh=args.refresh)
    elif args.command == "freeze":
        from .extended_release import freeze_extended

        if bool(args.inherit) != bool(args.test_report):
            parser.error("The final handoff requires both --inherit and --test-report")
        result = freeze_extended(args.root, args.raw, args.course, args.parent, args.destination,
                                 inherit=args.inherit,test_report=args.test_report)
        if args.zip:
            from .final_history_checks import final_zip

            result["bundle"] = final_zip(args.destination,args.zip)
    elif args.command == "learning-curve":
        from .learning_curve import run

        result = run(args.snapshot, args.course, args.output)
    else:
        result = probe_early(args.root, args.raw, args.limit)
    print(json.dumps(result, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
