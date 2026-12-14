"""Run one bounded GlobalAirBench expansion action."""
import argparse
import json
from pathlib import Path

from .global_catalog import discover_global, sensor_details
from .global_collection import collection, live_refresh, on_demand_forecast, queue_progress
from .global_queue import export_and_plan, split_pending_history
from .global_release import freeze, verify
from .global_weather import backfill_weather, benchmark
from .http import Http, utcnow
from .live import openaq_key
from .metadata_correction import repair_release
from .openaq import timestamp
from .processing import last_complete
from .storage import load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data/global-full"))
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--baseline", type=Path, default=Path("releases/course-v1.1"))
    parser.add_argument("--config", type=Path, default=Path("configs/course.json"))
    actions = parser.add_subparsers(dest="command", required=True)
    discover = actions.add_parser("discover")
    discover.add_argument("--max-pages", type=int)
    sensor = actions.add_parser("sensor-details")
    sensor.add_argument("--tasks", type=int, required=True)
    plan = actions.add_parser("plan")
    plan.add_argument("--cutoff", type=timestamp)
    actions.add_parser("split-history")
    actions.add_parser("status")
    collect = actions.add_parser("archive")
    collect.add_argument("phase", choices=["P0", "P1", "P2"])
    collect.add_argument("--tasks", type=int, required=True)
    collect.add_argument("--workers", type=int, default=24)
    collect.add_argument("--wave", choices=["seed", "uncovered", "all"], default="all")
    collect.add_argument("--underserved", action="store_true")
    collect.add_argument("--retry", action="store_true")
    live = actions.add_parser("live")
    live.add_argument("mode", choices=["priority", "scheduled", "reconcile", "on-demand"])
    live.add_argument("--limit", type=int, default=4)
    live.add_argument("--station", action="append", default=[])
    live.add_argument("--hours", type=int, default=120)
    prediction = actions.add_parser("forecast")
    prediction.add_argument("station")
    prediction.add_argument("--model", type=Path)
    actions.add_parser("weather-benchmark")
    weather = actions.add_parser("weather")
    weather.add_argument("source", choices=["native", "open-meteo"])
    weather.add_argument("phase", choices=["P0", "P1", "P2"])
    weather.add_argument("--tasks", type=int, required=True)
    weather.add_argument("--station", action="append", default=[])
    release = actions.add_parser("freeze")
    release.add_argument("destination", type=Path)
    release.add_argument("--natural-earth", type=Path, required=True)
    release.add_argument("--map-units", type=Path, required=True)
    repair = actions.add_parser("metadata-correction")
    repair.add_argument("source", type=Path)
    repair.add_argument("destination", type=Path)
    repair.add_argument("--evidence", type=Path, required=True)
    check = actions.add_parser("verify")
    check.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    root, raw, baseline = args.root, args.raw, args.baseline
    match args.command:
        case "discover":
            result = discover_global(Http(raw / "logs"), root / "catalog", openaq_key(), max_pages=args.max_pages)
        case "sensor-details":
            result = sensor_details(Http(raw / "logs"), root, raw, openaq_key(), limit=args.tasks)
        case "plan":
            existing = load(root / "catalog_summary.json")
            cutoff = timestamp(existing["cutoff_utc"]) if existing else args.cutoff or last_complete(utcnow())
            if args.cutoff and args.cutoff != cutoff:
                parser.error("Use a new --root for a different historical queue cutoff")
            result = export_and_plan(root / "catalog", root, cutoff, baseline)
        case "split-history":
            result = {"split": split_pending_history(root)}
        case "status":
            result = queue_progress(root)
        case "archive":
            result = collection(root, raw, baseline, phase=args.phase, limit=args.tasks, workers=args.workers,
                                wave=args.wave, retry=args.retry, underserved=args.underserved)
        case "live":
            ids = args.station
            if args.mode == "priority" and not ids:
                ids = load(args.config)["demo_location_ids"]
            result = live_refresh(root, raw, baseline, mode=args.mode, limit=args.limit, station_ids=ids, hours=args.hours)
        case "forecast":
            result = on_demand_forecast(root, raw, baseline, args.station, model=args.model)
        case "weather-benchmark":
            result = benchmark(root, raw, baseline, args.config)
        case "weather":
            result = backfill_weather(root, raw, baseline, source=args.source, phase=args.phase, limit=args.tasks,
                                      station_ids=args.station)
        case "freeze":
            result = freeze(root, raw, baseline, args.destination, args.natural_earth, args.map_units)
        case "metadata-correction":
            result = repair_release(args.source, args.destination, baseline, args.evidence)
        case "verify":
            result = verify(args.snapshot)
    print(json.dumps(result, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
