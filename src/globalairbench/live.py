"""Near-real-time OpenAQ ingestion and station status."""
from datetime import timedelta
from math import ceil
import os
from pathlib import Path

from .http import HttpError, utcnow
from .openaq import API, hourly_row, paginate, timestamp
from .processing import at_deployment, last_complete
from .stations import POLLUTANTS
from .storage import identity, load, save


def merge_hours(previous, updated, received):
    indexed = {row["datetime_utc"]: row for row in previous}
    for row in updated:
        old = indexed.get(row["datetime_utc"], {})
        if any(old.get(name) != value for name, value in row.items()):
            indexed[row["datetime_utc"]] = dict(row, aq_fetched_at=received)
    return [indexed[hour] for hour in sorted(indexed)]


def station_inventory(http, root, station, key):
    location = station["location_id"]
    path = root / "inventory.json"
    inventory = load(path)
    now = utcnow()
    if inventory is None or now - timestamp(inventory["checked_at"]) >= timedelta(hours=24):
        locations = list(paginate(http, f"locations/{location}", {}, key))
        if len(locations) != 1 or locations[0].get("id") != location:
            raise ValueError("Unexpected OpenAQ location response")
        metadata = locations[0]
        if metadata.get("isMobile") or not at_deployment(metadata.get("coordinates") or {}, station):
            raise ValueError("OpenAQ live location does not match the released deployment")
        sensors = list(paginate(http, f"locations/{location}/sensors", {}, key))
        if any(not isinstance(s.get("id"), int) for s in sensors):
            raise ValueError("Invalid OpenAQ sensor inventory")
        inventory = dict(checked_at=now.isoformat(), metadata=metadata, sensors=sensors)
        save(path, inventory)
    return inventory


def collect_live_station(http, root, station, key, end, backfill_hours):
    location = station["location_id"]
    root = root / str(location)
    inventory = station_inventory(http, root, station, key)
    latest = list(paginate(http, f"locations/{location}/latest", {}, key))
    receive = utcnow().isoformat()
    start = end - timedelta(hours=backfill_hours)
    params = {"datetime_from": (start - timedelta(hours=1)).isoformat(), "datetime_to": end.isoformat()}
    selected = station.get("selected_sensors")
    if not selected:
        selected = {pollutant: min(int(sid) for sid, name in station["sensors"].items() if name == pollutant)
                    for pollutant in set(station["sensors"].values())}
    revised = available = 0
    for sensor_spec in inventory["sensors"]:
        sensor = sensor_spec["id"]
        parameter = sensor_spec.get("parameter", {}).get("name")
        if parameter not in POLLUTANTS or int(selected.get(parameter) or 0) != sensor:
            continue
        incoming = []
        items = list(paginate(http, f"sensors/{sensor}/hours", params, key))
        version = identity([params, items])
        raw_file = root / "responses" / str(sensor) / f"{version}.json"
        if not raw_file.is_file():
            save(raw_file, dict(request=params, response=items, fetched_at=receive))
        for item in items:
            if item.get("period") and item["value"] is not None:
                row = hourly_row(item, sensor, station)
                if row["pollutant"] != parameter:
                    raise ValueError("OpenAQ returned the wrong pollutant")
                if start <= timestamp(row["datetime_utc"]) <= end:
                    incoming.append(row)
        if not incoming:
            continue
        path = root / f"sensor-{sensor}.json"
        previous = load(path) or []
        updated = merge_hours(previous, incoming, receive)
        if updated != previous:
            save(path, updated)
        available += len(incoming)
        revised += sum(row["aq_fetched_at"] == receive for row in updated)
    # Latest is metadata for diagnostics. Published features come from the bounded hourly queries.
    save(root / "status.json", dict(checked_at=receive, upstream_latest=latest, hours=available, changed=revised))
    return dict(status="ok", hours=available, changed=revised, checked_at=receive)


def collect_live(http, root, stations, *, end=None, backfill_hours=72, archive_watermarks=None):
    end = end or last_complete(utcnow())
    key = os.environ.get("OPENAQ_API_KEY")
    statuses = {}
    archive_watermarks = archive_watermarks or {}
    for station in stations:
        station_id = station["station_id"]
        if not key:
            statuses[station_id] = {"status": "unavailable", "reason": "OPENAQ_API_KEY missing"}
            continue
        try:
            latest = archive_watermarks.get(station_id)
            gap = ceil((end - latest).total_seconds() / 3600) + 24 if latest else backfill_hours
            lookback = max(backfill_hours, min(7 * 24, gap))
            statuses[station_id] = collect_live_station(http, root, station, key, end, lookback)
            statuses[station_id]["lookback_hours"] = lookback
        except (ValueError, OSError, KeyError, TypeError) as error:
            statuses[station_id] = {"status": "unavailable", "reason": str(error)}
            if isinstance(error, HttpError) and error.status in {401, 403}:
                # Avoid sending repeated requests with the same rejected credentials.
                key = None
    return statuses


def live_rows(root: Path, station):
    for path in sorted((root / str(station["location_id"])).glob("sensor-*.json")):
        yield from load(path)
