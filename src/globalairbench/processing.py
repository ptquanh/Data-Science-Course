"""Build the canonical UTC station-hour table without imputing observations."""
from collections import Counter
from datetime import UTC, datetime, timedelta
from math import cos, radians, hypot
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .openaq import timestamp
from .stations import POLLUTANTS, REUSE
from .weather import FIELDS

SCHEMA_VERSION = "1.1.0"
TRAIN_END = datetime(2026, 1, 1, tzinfo=UTC)
WEATHER = [field for field, _ in FIELDS.values()]
HOUR = timedelta(hours=1)
MISSING, INVALID, DEPLOYMENT, CONFLICT, EXTREME, SOURCE_FLAG = 1, 2, 4, 8, 16, 32


def last_complete(now):
    # This label is the exclusive END of the most recently completed interval.
    return now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def check_value(value, unit):
    unit = str(unit).strip().lower().replace("μ", "u").replace("µ", "u").replace("³", "3")
    scale = {"ug/m3": 1., "ug/m^3": 1., "mg/m3": 1000., "mg/m^3": 1000.,
             "ng/m3": .001, "ng/m^3": .001}.get(unit)
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        return np.nan, "invalid_numeric_value"
    if not np.isfinite(value):
        return np.nan, "non_finite_value"
    if value < 0:
        return np.nan, "negative_value"
    if scale is None:
        return np.nan, "unsupported_unit"
    result = value * scale
    return (result, None) if np.isfinite(result) else (np.nan, "non_finite_value")


def conversion(value, unit):
    return check_value(value, unit)[0]


def at_deployment(row, station, radius_km=1):
    try:
        latitude, longitude = float(row["latitude"]), float(row["longitude"])
    except (KeyError, TypeError, ValueError):
        return False
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return False
    dy = latitude - station["latitude"]
    dx = ((longitude - station["longitude"] + 180) % 360 - 180) * cos(radians(station["latitude"]))
    return 111.2 * hypot(dx, dy) <= radius_km


def licenses_at(station, hour):
    zone = ZoneInfo(station["timezone"])
    first_day = (hour - HOUR).astimezone(zone).date().isoformat()
    last_day = (hour - timedelta(microseconds=1)).astimezone(zone).date().isoformat()
    active = [entry for entry in station["licenses"]
              if (not entry["start"] or entry["start"] <= last_day) and
                 (not entry["end"] or first_day <= entry["end"])]
    if not active or any(not entry.get("verified_reuse", entry["name"] in REUSE)
                         or entry["start"] and entry["start"] > first_day
                         or entry["end"] and entry["end"] < last_day for entry in active):
        return None
    return " | ".join(sorted({entry["name"] for entry in active}))


def prepare_measurements(rows, station, start, end):
    normalized, flags, stats = [], {}, Counter()
    for row in rows:
        hour = row["datetime_utc"]
        if isinstance(hour, str):
            try:
                hour = timestamp(hour)
            except ValueError:
                stats["invalid_timestamp"] += 1
                continue
        if not start <= hour <= end:
            continue
        stats["source_records"] += 1
        if hour.minute or hour.second or hour.microsecond:
            stats["off_utc_hour"] += 1
            continue
        if not at_deployment(row, station):
            flags[hour] = flags.get(hour, 0) | DEPLOYMENT
            stats["outside_deployment"] += 1
            continue
        license_name = licenses_at(station, hour)
        if license_name is None:
            stats["outside_license"] += 1
            continue
        value, reason = check_value(row["value"], row["unit"])
        if reason:
            flags[hour] = flags.get(hour, 0) | INVALID
            stats["invalid_value_or_unit"] += 1
            stats[reason] += 1
            continue
        if row.get("source_flag"):
            flags[hour] = flags.get(hour, 0) | SOURCE_FLAG
            stats["openaq_source_flag"] += 1
        normalized.append(dict(row, datetime_utc=hour, value=value, data_license=license_name))
    return normalized, flags, stats


def select_observations(normalized, station, train_end=TRAIN_END):
    frozen = station.get("selected_sensors")
    if not normalized:
        return pd.DataFrame(), Counter(), (frozen or {}).copy()
    frame = pd.DataFrame(normalized)
    # Train-period coverage alone picks one sensor per pollutant. A deterministic
    # sensor-ID fallback supports stations beginning after the training cutoff.
    counts = (frame[frame.datetime_utc < train_end].groupby(["pollutant", "sensor_id"]).datetime_utc.nunique())
    sensors = {p: int(s) for p, s in frozen.items()} if frozen is not None else {}
    if frozen is None:
        for pollutant, records in frame.groupby("pollutant", sort=True):
            candidates = set(records.sensor_id) | {int(s) for s, p in station["sensors"].items() if p == pollutant}
            sensors[pollutant] = min(candidates, key=lambda sensor: (-counts.get((pollutant, sensor), 0), sensor))
    frame = frame.loc[frame.sensor_id.eq(frame.pollutant.map(sensors))].copy()
    keys = ["datetime_utc", "pollutant", "sensor_id"]
    stats = Counter()
    revision = frame.sort_values(["aq_fetched_at", "source_key"], kind="stable").drop_duplicates(
        keys + ["aq_source"], keep="last"
    )
    stats["duplicate_source_rows"] = len(frame) - len(revision)
    overlap = revision.loc[revision.duplicated(keys, keep=False)]
    conflicts = overlap.groupby(keys).value.nunique().gt(1)
    conflict_hours = set(conflicts[conflicts].index.get_level_values("datetime_utc"))
    stats["s3_api_overlap"] = len(conflicts)
    stats["s3_api_conflict"] = int(conflicts.sum())
    revision["s3_priority"] = revision.aq_source.eq("openaq_s3")
    selected = revision.sort_values("s3_priority", kind="stable").drop_duplicates(keys, keep="last")
    selected = selected.drop(columns="s3_priority")
    return selected.assign(conflict=selected.datetime_utc.isin(conflict_hours)), stats, sensors


def training_coverage(station, start, end, observations):
    rows, _, _ = prepare_measurements(
        (row for row in observations if row["pollutant"] == "pm25"), station, start, end
    )
    if not rows:
        return 0
    by_sensor = {}
    for row in rows:
        by_sensor.setdefault(row["sensor_id"], set()).add(row["datetime_utc"])
    return max(map(len, by_sensor.values()))


def features(frame):
    for lag in [1, 3, 6, 12, 24, 48]:
        frame[f"pm25_lag{lag}"] = frame.pm25.shift(lag)
    past = frame.pm25.shift(1)
    for window in [3, 6, 12, 24]:
        frame[f"pm25_rolling_mean_{window}h"] = past.rolling(window, min_periods=window).mean()
    frame["pm25_rolling_std_24h"] = past.rolling(24, min_periods=24).std()
    return frame


def station_hour(station, start, end, aq, weather, feature_end=TRAIN_END):
    normalized, flags, stats = prepare_measurements(aq, station, start, end)
    selected, obs_stats, sensors = select_observations(normalized, station, feature_end)
    stats.update(obs_stats)
    grid = pd.date_range(start, end, freq="h", name="datetime_utc")
    frame = pd.DataFrame(index=grid)
    for col in ("station_id", "station_name", "city", "country", "continent", "latitude", "longitude", "timezone"):
        frame[col] = station.get(col)
    frame["location_id"] = station["location_id"]
    frame["aq_provider"] = station["provider"]
    frame["aq_owner"] = station.get("owner")
    frame["aq_metadata_url"] = station["metadata_url"]
    frame["aq_fetched_at"] = pd.NaT
    frame["data_license"] = pd.Series(pd.NA, index=grid, dtype="string")
    frame["aq_fetched_at"] = pd.to_datetime(frame.aq_fetched_at, utc=True)
    for field in ("pm25_fetched_at", "pm25_archive_object_modified_at"):
        frame[field] = pd.Series(pd.NaT, index=grid, dtype="datetime64[us, UTC]")
    frame["qc_flag"] = pd.Series(flags, dtype="int32").reindex(grid, fill_value=0).astype("int16")
    for pollutant in POLLUTANTS:
        obs = (selected.loc[selected.pollutant.eq(pollutant)].set_index("datetime_utc")
               if not selected.empty else pd.DataFrame())
        frame[pollutant] = obs.value.reindex(grid) if not obs.empty else np.nan
        frame[f"{pollutant}_valid"] = frame[pollutant].notna()
        raw = ("sensor_id", "aq_source", "source_key")
        for field in raw:
            aligned = obs[field].reindex(grid) if not obs.empty else pd.Series(pd.NA, index=grid, dtype="object")
            frame[f"{pollutant}_{field}"] = aligned.astype("Int64" if field == "sensor_id" else "string")
        if not obs.empty:
            fetched = pd.to_datetime(obs.aq_fetched_at.reindex(grid), utc=True)
            if pollutant == "pm25":
                frame["pm25_fetched_at"] = fetched
                if "archive_object_modified_at" in obs:
                    frame["pm25_archive_object_modified_at"] = pd.to_datetime(
                        obs.archive_object_modified_at.reindex(grid), utc=True
                    )
            frame["aq_fetched_at"] = frame.aq_fetched_at.where(fetched.isna() | frame.aq_fetched_at.ge(fetched), fetched)
            frame["data_license"] = frame.data_license.combine_first(obs.data_license.reindex(grid))
            frame.loc[obs.index[obs.conflict], "qc_flag"] |= CONFLICT
    frame.loc[~frame.pm25_valid, "qc_flag"] |= MISSING
    frame.loc[frame.pm25.gt(1000), "qc_flag"] |= EXTREME
    weather_frame = pd.DataFrame(weather)
    if not weather_frame.empty:
        weather_frame["datetime_utc"] = pd.to_datetime(weather_frame.datetime_utc, utc=True)
        # ERA5 preferred on overlaps. Keep the newest delivery within a product.
        weather_frame["reanalysis"] = weather_frame.weather_product.eq("reanalysis")
        weather_frame = (weather_frame.sort_values(["reanalysis", "weather_fetched_at"], kind="stable")
                         .drop_duplicates("datetime_utc", keep="last").set_index("datetime_utc").reindex(grid))
    numeric_weather = WEATHER + ["elevation", "weather_grid_latitude", "weather_grid_longitude"]
    text_weather = ["weather_model", "weather_product", "weather_run"]
    for name in numeric_weather + text_weather:
        if name in weather_frame:
            frame[name] = weather_frame[name]
        else:
            frame[name] = np.nan if name in numeric_weather else pd.NA
        frame[name] = frame[name].astype("float64" if name in numeric_weather else "string")
    received = weather_frame.get("weather_fetched_at", pd.Series(pd.NaT, index=grid))
    frame["weather_fetched_at"] = pd.to_datetime(received, utc=True)
    local = grid.tz_convert(ZoneInfo(station["timezone"]))
    frame["local_hour"] = local.hour.astype("int8")
    frame["day_of_week"] = local.dayofweek.astype("int8")
    frame["is_weekend"] = frame.day_of_week >= 5
    frame["year"], frame["month"], frame["day"] = grid.year, grid.month, grid.day
    frame["hour_sin"] = np.sin(2 * np.pi * frame.local_hour / 24)
    frame["hour_cos"] = np.cos(2 * np.pi * frame.local_hour / 24)
    frame["month_sin"] = np.sin(2 * np.pi * (local.month - 1) / 12)
    frame["month_cos"] = np.cos(2 * np.pi * (local.month - 1) / 12)
    # Delivery age is known only for this pipeline receipt. Kept out of training features.
    frame["observation_age_minutes"] = (frame.aq_fetched_at - grid).dt.total_seconds() / 60
    for field in ("city", "station_name", "country", "continent", "timezone", "station_id",
                  "aq_provider", "aq_owner", "aq_metadata_url"):
        frame[field] = frame[field].astype("string")
    frame = features(frame).reset_index()
    for column in ("datetime_utc", "aq_fetched_at", "weather_fetched_at", "pm25_fetched_at", "pm25_archive_object_modified_at"):
        frame[column] = frame[column].astype("datetime64[us, UTC]")
    return frame, dict(stats), sensors


def freshness(frame, now, fresh_hours=3, delayed_hours=24):
    aq = frame.loc[frame.pm25_valid]
    weather = frame.loc[frame.temperature.notna()]
    latest = aq.datetime_utc.max() if len(aq) else None
    age = (now - latest).total_seconds() / 3600 if latest is not None else None
    if age is None:
        status = "UNAVAILABLE"
    elif age <= fresh_hours:
        status = "FRESH"
    elif age <= delayed_hours:
        status = "DELAYED"
    else:
        status = "STALE"
    return dict(station_id=frame.station_id.iloc[0], status=status, age_hours=age,
                latest_pm25_utc=latest.isoformat() if latest is not None else None,
                aq_received_utc=aq.pm25_fetched_at.iloc[-1].isoformat() if len(aq) and pd.notna(aq.pm25_fetched_at.iloc[-1]) else None,
                latest_weather_utc=weather.datetime_utc.max().isoformat() if len(weather) else None,
                weather_received_utc=weather.weather_fetched_at.iloc[-1].isoformat() if len(weather) else None)
