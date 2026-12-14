"""Rank contiguous outdoor time windows against one station forecast."""
from datetime import timedelta
from math import isfinite
import random
from zoneinfo import ZoneInfo

from .openaq import timestamp


def candidate_windows(forecast, *, timezone, start, end, duration_hours=1,
                      pm25_weight=1.0, max_wind_speed=None, max_precipitation=None, weather=None):
    if duration_hours < 1 or not isfinite(pm25_weight) or pm25_weight <= 0:
        raise ValueError("Invalid duration or PM2.5 weight")
    if start.tzinfo is None or end.tzinfo is None or end <= start:
        raise ValueError("Require an ordered time window with offsets")
    zone = ZoneInfo(timezone)
    if forecast.get("status") != "OK":
        return []
    predicted = {timestamp(row["target_utc"]): row["pm25"] for row in forecast["predictions"]
                 if isfinite(row["pm25"]) and row["pm25"] >= 0}
    weather = weather or {}
    result = []
    for first in sorted(predicted):
        hours = [first + timedelta(hours=i) for i in range(duration_hours)]
        beginning, finishing = first - timedelta(hours=1), hours[-1]
        if beginning < max(start, timestamp(forecast["issued_at_utc"])) or finishing > end:
            continue
        if any(hour not in predicted for hour in hours):
            continue
        restrictions = {"wind_speed": max_wind_speed, "precipitation": max_precipitation}
        if any(limit is not None and any(
            (value := weather.get(hour, {}).get(field)) is None or not isfinite(value) or value > limit
            for hour in hours
        ) for field, limit in restrictions.items()):
            continue
        mean = sum(predicted[hour] for hour in hours)/duration_hours
        result.append(dict(station_id=forecast["station_id"], start=beginning.astimezone(zone).isoformat(),
                           end=finishing.astimezone(zone).isoformat(), mean_pm25=mean, score=-pm25_weight*mean,
                           reason="Lower forecast mean PM2.5 across the full window",
                           observation_age_hours=forecast["observation_age_hours"],
                           forecast_version=forecast["model_version"], issued_at_utc=forecast["issued_at_utc"],
                           limitation="The observation site represents its monitored area."))
    return sorted(result, key=lambda slot: (-slot["score"], timestamp(slot["start"])))


def recommend(forecast, *, top_k=3, **window):
    if top_k < 1:
        raise ValueError("Invalid rank count")
    return candidate_windows(forecast, **window)[:top_k]


def offline_scores(forecast, observed, historical_pattern, *, seed=2024, **window):
    """Evaluate all feasible windows that have complete outcome labels."""
    eligible = []
    for slot in candidate_windows(forecast, **window):
        start, end = timestamp(slot["start"]), timestamp(slot["end"])
        duration = int((end - start).total_seconds() // 3600)
        hours = [start + timedelta(hours=lead) for lead in range(1, duration + 1)]
        if hours and all(hour in observed and isfinite(observed[hour]) for hour in hours):
            actual = sum(observed[hour] for hour in hours) / len(hours)
            eligible.append((slot, hours, actual))
    if not eligible:
        return {}
    earliest = min(eligible, key=lambda item: timestamp(item[0]["start"]))
    choices = {"recommendation": eligible[0], "earliest": earliest, "random": random.Random(seed).choice(eligible)}
    historical = [item for item in eligible if all(hour in historical_pattern for hour in item[1])]
    if historical:
        choices["historical_pattern"] = min(historical, key=lambda item: sum(historical_pattern[hour] for hour in item[1]))
    return {name: item[2] for name, item in choices.items()}
