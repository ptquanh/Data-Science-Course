"""Near-real-time OpenAQ ingestion and station status."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import os
from pathlib import Path

from dotenv import dotenv_values
from requests import RequestException

from .http import HttpError, utcnow
from .openaq import hourly_row, paginate, timestamp
from .processing import at_deployment, conversion, last_complete, licenses_at
from .stations import POLLUTANTS
from .storage import identity, load, save

HOUR = timedelta(hours=1)
CHUNK = timedelta(days=7)
OVERLAP = timedelta(hours=48)


def openaq_key():
    value = os.environ.get("OPENAQ_API_KEY")
    if value:
        return value.strip()
    path = Path(".env")
    return (dotenv_values(path, interpolate=False).get("OPENAQ_API_KEY") or "").strip() if path.is_file() else ""


def merge_hours(previous, updated, received):
    indexed = {row["datetime_utc"]: row for row in previous}
    for row in updated:
        old = indexed.get(row["datetime_utc"], {})
        if old and timestamp(received) < timestamp(old["aq_fetched_at"]):
            continue
        if any(old.get(name) != value for name, value in row.items()):
            indexed[row["datetime_utc"]] = dict(row, aq_fetched_at=received)
    return [indexed[hour] for hour in sorted(indexed)]


def station_inventory(http, root, station, key):
    location = station["location_id"]
    path = root / "inventory.json"
    inventory = load(path)
    now = utcnow()
    if inventory is None or now - timestamp(inventory["checked_at"]) >= timedelta(hours=6):
        locations = list(paginate(http, f"locations/{location}", {}, key))
        if len(locations) != 1 or locations[0].get("id") != location:
            raise ValueError("Unexpected OpenAQ location response")
        metadata = locations[0]
        if metadata.get("isMobile") or not at_deployment(metadata.get("coordinates") or {}, station):
            raise ValueError("OpenAQ live location does not match the released deployment")
        transport = "location_sensors"
        try:
            sensors = list(paginate(http, f"locations/{location}/sensors", {}, key))
        except HttpError as error:
            if error.status < 500:
                raise
            embedded = metadata.get("sensors") or []
            frozen = station.get("selected_sensors")
            expected = set(frozen.values()) if frozen else {int(s) for s in station["sensors"]}
            sensors = []
            for item in embedded:
                sensor = item["id"]
                if sensor not in expected:
                    continue
                try:
                    result = list(paginate(http, f"sensors/{sensor}", {}, key))
                    if len(result) != 1 or result[0]["id"] != sensor:
                        raise ValueError("Unexpected OpenAQ sensor ID")
                    sensors.append(result[0])
                except HttpError as fallback:
                    if fallback.status < 500:
                        raise
                    # This location verified the frozen sensor association.
                    # The newest time at the whole location bounds this sensor too.
                    sensors.append(dict(item, datetimeLast=metadata.get("datetimeLast")))
            transport = "verified_location_membership_and_sensor_fallback"
        if any(not isinstance(s.get("id"), int) for s in sensors):
            raise ValueError("Invalid OpenAQ sensor inventory")
        inventory = dict(checked_at=now.isoformat(), metadata=metadata, sensors=sensors, method=transport)
        save(path, inventory)
    return inventory


def query_windows(end, backfill_hours, archive_last, inventory_last):
    start = min(end - timedelta(hours=backfill_hours), archive_last - OVERLAP) if archive_last else (
        end - timedelta(hours=backfill_hours)
    )
    # Published inventory can identify a discontinued feed. Include an overlap
    # around its reported end, and still query the recent tail.
    latest = min(end, last_complete(inventory_last) + HOUR) if inventory_last else end
    intervals = [(start, end)]
    recent = end - timedelta(hours=backfill_hours)
    if latest < recent:
        intervals = ([(start, latest)] if start <= latest else []) + [(recent, end)]
    for first, last in intervals:
        while first <= last:
            stop = min(first + CHUNK - HOUR, last)
            yield first, stop
            first = stop + HOUR


def collect_sensor(http, root, station, spec, pollutant, key, end, backfill, watermark, *, refresh=False):
    sensor = spec["id"]
    inventory_last = (spec.get("datetimeLast") or {}).get("utc")
    windows = list(query_windows(end, backfill, watermark, timestamp(inventory_last) if inventory_last else None))
    path = root / f"sensor-{sensor}.json"
    previous = load(path) or []
    previous_by_hour = {row["datetime_utc"]: row for row in previous}
    current = previous
    counts = dict(requested_windows=len(windows), cache_hits=0, returned=0, invalid_period=0, missing_value=0,
                  off_hour_timestamp=0, source_quality_flag=0)
    intervals = []
    for first, stop in windows:
        params = {"datetime_from": (first - HOUR).isoformat(), "datetime_to": stop.isoformat()}
        cache = root / "checkpoints" / str(sensor) / f"{identity(params)}.json"
        marker = load(cache)
        if marker and not (root / "responses" / str(sensor) / marker["raw"]).is_file():
            marker = None
        # Same closed window can resume for 20 minutes. Later runs recheck
        # the recent tail, where the provider can revise or fill late hours.
        if (marker is None or refresh or
                (stop >= end - OVERLAP and utcnow() - timestamp(marker["fetched_at"]) >= timedelta(minutes=20))):
            items = list(paginate(http, f"sensors/{sensor}/hours", params, key, limit=100))
            received = utcnow().isoformat()
            raw_file = root / "responses" / str(sensor) / f"{identity([params, items])}.json"
            if not raw_file.is_file():
                save(raw_file, dict(request=params, response=items, fetched_at=received))
            marker = dict(fetched_at=received, raw=raw_file.name)
        else:
            counts["cache_hits"] += 1
        raw = load(root / "responses" / str(sensor) / marker["raw"])
        if raw is None:
            raise ValueError("OpenAQ checkpoint payload is missing")
        items = raw["response"]
        counts["returned"] += len(items)
        intervals.append([first.isoformat(), stop.isoformat()])
        incoming = []
        for item in items:
            try:
                row = hourly_row(item, sensor, station)
            except (ValueError, KeyError, TypeError, AttributeError):
                counts["invalid_period"] += 1
                continue
            if row["pollutant"] != pollutant:
                raise ValueError("OpenAQ returned the wrong pollutant")
            hour = timestamp(row["datetime_utc"])
            if first <= hour <= stop:
                counts["off_hour_timestamp"] += not first_aligned(hour)
                counts["source_quality_flag"] += row["source_flag"]
                # A null aggregate cannot replace the last observed value.
                if row["value"] is None:
                    counts["missing_value"] += 1
                else:
                    incoming.append(row)
        updated = merge_hours(current, incoming, raw["fetched_at"])
        if updated != current:
            save(path, updated)
            current = updated
        if load(cache) != marker:
            # Commit the receipt only after the normalized cache is durable.
            save(cache, marker)
    changed = [row for row in current if previous_by_hour.get(row["datetime_utc"]) != row]
    valid = []
    for row in current:
        hour = timestamp(row["datetime_utc"])
        value = conversion(row["value"], row["unit"])
        if first_aligned(hour) and value == value and at_deployment(row, station) and licenses_at(station, hour):
            valid.append(row)
    newest = valid[-1] if valid else None
    beyond = sum(watermark is None or timestamp(row["datetime_utc"]) > watermark for row in valid)
    return dict(counts, status="ok" if beyond else "no_new_data", http_status=200,
                sensor_id=sensor, windows=intervals, raw_provider_latest=inventory_last,
                newest_utc=newest["datetime_utc"] if newest else None,
                receipt_utc=newest["aq_fetched_at"] if newest else None,
                age_hours=(utcnow() - timestamp(newest["datetime_utc"])).total_seconds()/3600 if newest else None,
                archive_watermark=watermark.isoformat() if watermark else None,
                valid_hours=len(valid), beyond_archive=beyond, changed=len(changed),
                new=sum(row["datetime_utc"] not in previous_by_hour for row in changed))


def first_aligned(hour):
    return not (hour.minute or hour.second or hour.microsecond)


def collect_live_station(http, root, station, key, end, backfill_hours, *, watermarks=None, refresh=False):
    location = station["location_id"]
    root = root / str(location)
    inventory = station_inventory(http, root, station, key)
    inventory_by_sensor = {item["id"]: item for item in inventory["sensors"]}
    selected = station.get("selected_sensors")
    if not selected:
        selected = {pollutant: min(int(sid) for sid, name in station["sensors"].items() if name == pollutant)
                    for pollutant in set(station["sensors"].values())}
    sensors = {}
    for pollutant, sensor in selected.items():
        spec = inventory_by_sensor.get(int(sensor))
        if not spec or spec["parameter"]["name"] != pollutant:
            sensors[pollutant] = {"status": "sensor_unavailable", "sensor_id": sensor}
            continue
        try:
            sensors[pollutant] = collect_sensor(http, root, station, spec, pollutant, key, end, backfill_hours,
                                                (watermarks or {}).get(pollutant), refresh=refresh)
        except HttpError as error:
            if error.status in {401, 403}:
                raise
            sensors[pollutant] = {"status": "api_error", "http_status": error.status, "sensor_id": sensor}
    primary = sensors.get("pm25", {})
    result = dict(status=primary.get("status", "sensor_unavailable"),
                  inventory_method=inventory.get("method", "location_sensors"),
                  http_status=primary.get("http_status"), checked_at=utcnow().isoformat(),
                  hours=sum(item.get("returned", 0) for item in sensors.values()),
                  changed=sum(item.get("changed", 0) for item in sensors.values()), sensors=sensors)
    save(root / "status.json", result)
    return result


def collect_live(http, root, stations, *, end=None, backfill_hours=72, archive_watermarks=None,
                 workers=4, refresh=False):
    end = end or last_complete(utcnow())
    key = openaq_key()
    archive_watermarks = archive_watermarks or {}
    if not key:
        return {s["station_id"]: {"status": "unavailable", "reason": "OPENAQ_API_KEY missing"} for s in stations}

    def request(station):
        mark = archive_watermarks.get(station["station_id"])
        if mark and not isinstance(mark, dict):
            mark = {"pm25": mark}
        try:
            return collect_live_station(http, root, station, key, end, backfill_hours, watermarks=mark, refresh=refresh)
        except HttpError as error:
            return {"status": "api_error", "http_status": error.status, "reason": str(error)}
        except (ValueError, OSError, KeyError, TypeError, RequestException) as error:
            return {"status": "api_error", "reason": type(error).__name__}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(zip((s["station_id"] for s in stations), pool.map(request, stations)))


def live_rows(root: Path, station):
    for path in sorted((root / str(station["location_id"])).glob("sensor-*.json")):
        yield from load(path)
