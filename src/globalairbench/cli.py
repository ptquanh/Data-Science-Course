"""Course dataset acquisition, verification, and rolling update CLI."""
import argparse

import duckdb
from datetime import timedelta
import json
from pathlib import Path
from time import sleep

from .forecast import fit, forecast, station_frame
from .http import Http, utcnow
from .live import collect_live
from .openaq import archive_rows, collect_archive, timestamp
from .processing import at_deployment, conversion, last_complete, licenses_at, training_coverage
from .release import VIEW, check_release, release_data, view
from .stations import EXPLORER, POLLUTANTS, discover, parse_explorer, screen, shortlist
from .storage import exclusive, load, save
from .weather import archive_weather, live_weather


def app_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--config", type=Path, default=Path("configs/course.json"))
    actions = parser.add_subparsers(dest="command", required=True)
    acquire = actions.add_parser("collect", help="Screen locations and acquire S3 and ERA5")
    acquire.add_argument("--count", type=int, default=70)
    acquire.add_argument("--per-region", type=int, default=22)
    acquire.add_argument("--workers", type=int, default=24)
    acquire.add_argument("--stations", type=Path, help="Acquire an explicit reviewed station list instead")
    acquire.add_argument("--refresh-archive", action="store_true")
    build = actions.add_parser("build", help="Freeze a Course Release from the validated cache")
    build.add_argument("output", type=Path)
    build.add_argument("--stations", type=Path)
    build.add_argument("--candidates", type=Path)
    build.add_argument("--end-utc", type=timestamp)
    update = actions.add_parser("update", help="Refresh OpenAQ hours and operational Open-Meteo")
    update.add_argument("snapshot", type=Path)
    update.add_argument("--rolling-root", type=Path, default=Path("data/rolling"))
    scope = update.add_mutually_exclusive_group()
    scope.add_argument("--station", action="append", help="Update chosen station IDs. Defaults to configured demo IDs")
    scope.add_argument("--all-stations", action="store_true", help="Update all station IDs in the snapshot")
    update.add_argument("--loop", action="store_true")
    verify = actions.add_parser("verify", help="Check SHA-256, row counts and primary key")
    verify.add_argument("snapshot", type=Path)
    training = actions.add_parser("train", help="Fit the CPU PM2.5 model on the training interval")
    training.add_argument("snapshot", type=Path)
    training.add_argument("model", type=Path)
    predict = actions.add_parser("forecast", help="Forecast from an existing dataset generation")
    predict.add_argument("snapshot", type=Path)
    predict.add_argument("station")
    predict.add_argument("--model", type=Path)
    predict.add_argument("--replay-utc", type=timestamp, help="Offline replay issuance time")
    predict.add_argument("--output", type=Path)
    return parser.parse_args()


def collection(args, config, raw, interim, start, end):
    http = Http(raw / "logs")
    if args.stations:
        stations = candidates = load(args.stations)
    else:
        by_location = {s["location_id"]: s for s in discover(http, raw, per_region=args.per_region,
                                                            start=start.date(), end=end.date())}
        for identifier, city in config["supplemental_locations"].items():
            location = int(identifier)
            checkpoint = raw / "explorer" / f"{location}.json"
            try:
                station = load(checkpoint)
                if station is None:
                    station = http.get("explorer", EXPLORER + identifier,
                                       validate=lambda response: parse_explorer(response.content, location))
                    save(checkpoint, station)
                station["city"] = city or station["city"]
                station["screening"] = screen(station, start.date(), end.date())
                by_location[location] = dict(station, discovery_region="Supplemental OpenAQ Explorer")
            except (ValueError, OSError) as error:
                by_location[location] = dict(location_id=location, screening="metadata_error", error=str(error))
        candidates = list(by_location.values())
        stations = shortlist(candidates, args.count)
    if not stations:
        raise ValueError("No eligible locations")
    save(interim / "stations.json", stations)
    save(interim / "candidates.json", candidates)
    aq = collect_archive(http, raw / "s3", stations, start, end, workers=args.workers, refresh=args.refresh_archive)
    training_end = min(end, timestamp(config["train_end_utc"]) - timedelta(hours=1))
    qualified = []
    for station in stations:
        count = training_coverage(station, start, training_end,
                                  archive_rows(raw / "s3", station, start, training_end))
        if count >= config["minimum_training_pm25_hours"]:
            qualified.append(station)
    paths, errors = archive_weather(http, raw / "weather", qualified, start, end)
    print(json.dumps(dict(archive=aq, archive_training_eligible=len(qualified),
                          era5_files=len(paths), era5_failures=errors)))


def snapshot_watermarks(snapshot):
    columns = ", ".join(
        f"max(datetime_utc) FILTER (WHERE {p}_aq_source='openaq_s3')" for p in POLLUTANTS
    )
    with duckdb.connect() as con:
        con.execute("SET TimeZone='UTC'")
        view(con, snapshot)
        return {station: dict(zip(POLLUTANTS, hours)) for station, *hours in
                con.execute(f"SELECT station_id,{columns} FROM {VIEW} GROUP BY station_id").fetchall()}


def refresh_watermark(raw, station, marks, start, end):
    for row in archive_rows(raw, station, start, end):
        p, hour = row["pollutant"], row["datetime_utc"]
        if isinstance(hour, str) or row["sensor_id"] != station["selected_sensors"].get(p) or marks[p] and hour <= marks[p]:
            continue
        if hour.minute or hour.second or hour.microsecond:
            continue
        value = conversion(row["value"], row["unit"])
        if value == value and at_deployment(row, station) and licenses_at(station, hour):
            marks[p] = hour


def update_once(args, config, raw, start):
    root = args.rolling_root
    root.mkdir(parents=True, exist_ok=True)
    stations = load(args.snapshot / "stations.json")
    names = set(args.station or [])
    demos = set(config["demo_location_ids"])
    targets = [s for s in stations if args.all_stations or s["station_id"] in names
               or not names and s["location_id"] in demos]
    if not targets or names.difference(s["station_id"] for s in targets):
        raise ValueError("A requested live station does not appear in the snapshot")
    with exclusive(args.data / ".collection.lock"), exclusive(root / ".update.lock"):
        now = utcnow()
        end = last_complete(now)
        http = Http(raw / "logs")
        backfill = config["backfill_hours"]
        # The archive usually trails the API by several days. Re-read a bounded
        # overlap and query beyond 72h if the last archived object leaves a gap.
        gap = max(backfill, 7*24)
        archive = collect_archive(http, raw / "s3", targets, end - timedelta(hours=gap), end)
        watermarks = snapshot_watermarks(args.snapshot)
        for station in targets:
            refresh_watermark(raw / "s3", station, watermarks[station["station_id"]], end - timedelta(hours=gap), end)
        statuses = collect_live(http, raw / "live", targets, end=end,
                                backfill_hours=backfill, archive_watermarks=watermarks)
        try:
            future_paths = live_weather(http, raw / "weather", targets)
            weather_status = "ok"
        except (ValueError, OSError) as error:
            future_paths = []
            weather_status = str(error)
        statuses["open_meteo"] = {"status": weather_status}
        historical, historical_failures = archive_weather(
            http, raw / "weather", targets, max(start, end - timedelta(days=14)), end
        )
        statuses["era5_backfill"] = {"failures": historical_failures, "files": len(historical)}
        pointer = load(root / "current.json")
        # Within the same completed hour, skip publishing an equivalent generation.
        fingerprints = {code: (item.get("status"), item.get("hours"), item.get("reason"))
                        for code, item in statuses.items() if isinstance(item, dict)}
        fingerprint = dict(end_utc=end.isoformat(), stations=sorted(s["station_id"] for s in targets),
                           forecast_files=sorted(Path(p).name for p in future_paths),
                           era5_files=sorted(Path(p).name for p in historical),
                           statuses={k: list(v) for k, v in fingerprints.items()})
        reproducible = pointer and pointer["fingerprint"] == fingerprint and not archive["downloaded"] and not any(
            value.get("changed") for value in statuses.values()
        )
        if reproducible:
            return dict(idempotent=True, generation=pointer["generation"], archive=archive, collector=statuses)
        name = now.strftime("%Y%m%dT%H%M%S%fZ")
        output = root / name
        paths = [str(p) for p in (raw / "weather" / "era5").glob("*.json")]
        release_data(output, raw, targets, targets, paths, start, end, mode="rolling",
                     live_status=statuses, future_paths=future_paths, train_end=timestamp(config["train_end_utc"]),
                     validation_end=timestamp(config["validation_end_utc"]), fresh_hours=config["fresh_hours"],
                     delayed_hours=config["delayed_hours"], base_snapshot=args.snapshot)
        save(root / "current.json", dict(generation=name, fingerprint=fingerprint))
        return dict(idempotent=False, generation=name, archive=archive, collector=statuses)


def main():
    args = app_args()
    config = json.loads(args.config.read_text(encoding="utf-8-sig"))
    start = timestamp(config["start_utc"])
    raw, interim = args.data / "raw", args.data / "interim"
    end = last_complete(utcnow())
    result = None
    if args.command == "collect":
        with exclusive(args.data / ".collection.lock"):
            collection(args, config, raw, interim, start, end)
    elif args.command == "build":
        stations = load(args.stations or interim / "stations.json")
        candidates = load(args.candidates or interim / "candidates.json")
        paths = [str(p) for p in (raw / "weather" / "era5").glob("*.json")]
        result = release_data(args.output, raw, stations, candidates or stations, paths,
                              start, args.end_utc or end, minimum=config["minimum_training_pm25_hours"],
                              train_end=timestamp(config["train_end_utc"]),
                              validation_end=timestamp(config["validation_end_utc"]), fresh_hours=config["fresh_hours"],
                              delayed_hours=config["delayed_hours"])
    elif args.command == "update":
        while True:
            print(json.dumps(update_once(args, config, raw, start), ensure_ascii=False), flush=True)
            if not args.loop:
                break
            sleep(max(1, (last_complete(utcnow()) + timedelta(hours=1) - utcnow()).total_seconds()))
    elif args.command == "verify":
        result = check_release(args.snapshot)
    elif args.command == "train":
        result = fit(args.snapshot, args.model, timestamp(config["train_end_utc"]))
    elif args.command == "forecast":
        data = station_frame(args.snapshot, args.station)
        result = forecast(data, args.replay_utc or utcnow(), model=args.model,
                          max_age_hours=config["fresh_hours"], replay=args.replay_utc is not None)
        if args.output:
            save(args.output, result)
    if result is not None:
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
