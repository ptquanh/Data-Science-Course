"""Validated Open-Meteo archives and operational model runs."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from math import ceil, cos, radians, hypot
from pathlib import Path

from .http import utcnow
from .storage import identity, load, save

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST = "https://api.open-meteo.com/v1/forecast"
MODEL_METADATA = "https://api.open-meteo.com/data/ecmwf_ifs025/static/meta.json"
FIELDS = {
    "temperature_2m": ("temperature", "°C"),
    "relative_humidity_2m": ("humidity", "%"),
    "precipitation": ("precipitation", "mm"),
    "wind_speed_10m": ("wind_speed", "m/s"),
    "wind_direction_10m": ("wind_direction", "°"),
    "surface_pressure": ("pressure", "hPa"),
    "cloud_cover": ("cloud_cover", "%"),
    "shortwave_radiation": ("solar_radiation", "W/m²"),
    "boundary_layer_height": ("boundary_layer_height", "m"),
}


def weight(locations, variables, days, models=1):
    return ceil(locations * max(1, variables / 10) * max(1, days / 14) * models)


def parse_weather(response, stations, variables):
    data = response.json()
    result = data if isinstance(data, list) else [data]
    if len(result) != len(stations):
        raise ValueError("Open-Meteo response does not match coordinate count")
    for record, station in zip(result, stations):
        if not isinstance(record, dict) or record.get("utc_offset_seconds") != 0:
            raise ValueError("Unexpected Open-Meteo UTC metadata")
        latitude, longitude = record.get("latitude"), record.get("longitude")
        if latitude is None or longitude is None:
            raise ValueError("Open-Meteo grid coordinates missing")
        dy = latitude - station["latitude"]
        dx = ((longitude - station["longitude"] + 180) % 360 - 180) * cos(radians(station["latitude"]))
        if hypot(dx, dy) > .6:
            raise ValueError("Open-Meteo grid coordinates do not match requested station")
        series, units = record.get("hourly") or {}, record.get("hourly_units") or {}
        times = series.get("time") or []
        if not times or times != sorted(set(times)) or units.get("time") != "iso8601":
            raise ValueError("Invalid Open-Meteo timestamps")
        for name in variables:
            expected = FIELDS[name][1]
            reported = units.get(name)
            if reported != expected or not isinstance(series.get(name), list) or len(series[name]) != len(times):
                raise ValueError(f"Unexpected Open-Meteo series or units for {name}: {reported}")
    return result


def request_weather(http, root, stations, *, model, first=None, last=None, run=None):
    operational = run is not None
    if operational == (first is not None or last is not None):
        raise ValueError("Specify model run or archive period")
    variables = list(FIELDS)
    if operational:
        variables.remove("boundary_layer_height")
    params = {
        "latitude": ",".join(str(s["latitude"]) for s in stations),
        "longitude": ",".join(str(s["longitude"]) for s in stations),
        "timezone": "GMT", "models": model, "hourly": ",".join(variables),
        "wind_speed_unit": "ms", "cell_selection": "nearest",
    }
    if operational:
        params.update(past_days=3, forecast_days=3)
        days = 6
    else:
        params.update(start_date=first.isoformat(), end_date=last.isoformat())
        days = (last - first).days + 1
    cache_key = identity([params, run])
    path = root / model / f"{cache_key}.json"
    cached = load(path)
    if cached is None:
        values = http.get("open-meteo", FORECAST if operational else ARCHIVE, params=params,
                          weight=weight(len(stations), len(variables), days),
                          validate=lambda response: parse_weather(response, stations, variables))
        cached = dict(fetched_at=utcnow().isoformat(), model=model, run=run, variables=variables,
                      station_ids=[s["station_id"] for s in stations], params=params, values=values)
        save(path, cached)
    return path


def missing_days(first, last, available):
    cursor = first
    one_day = timedelta(days=1)
    for begin, end in sorted(available):
        if begin > last:
            break
        if end < cursor:
            continue
        if begin > cursor:
            yield cursor, begin - one_day
        cursor = max(cursor, end + one_day)
    if cursor <= last:
        yield cursor, last


def cached_archive(root, stations, first, last):
    wanted = {s["station_id"]: (s["latitude"], s["longitude"]) for s in stations}
    coverage = defaultdict(list)
    paths = []
    for path in sorted((root / "era5").glob("*.json")):
        record = load(path)
        params = record["params"]
        begin = date.fromisoformat(params["start_date"])
        end = date.fromisoformat(params["end_date"])
        if begin > last or end < first:
            continue
        coordinates = zip(map(float, params["latitude"].split(",")), map(float, params["longitude"].split(",")))
        matches = [name for name, coords in zip(record["station_ids"], coordinates) if wanted.get(name) == coords]
        if matches:
            paths.append(str(path))
        for station_id in matches:
            coverage[station_id].append((begin, end))
    return paths, coverage


def archive_weather(http, root, stations, start, end, *, batch=4, workers=4):
    # ERA5(T) availability is dated by Open-Meteo. Six UTC days avoid the partial newest day.
    first_day = start.date()
    last_day = min(end.date(), utcnow().date() - timedelta(days=6))
    if first_day > last_day:
        return [], 0
    paths, coverage = cached_archive(root, stations, first_day, last_day)
    by_range = defaultdict(list)
    for station in stations:
        for year in range(first_day.year, last_day.year + 1):
            first = max(first_day, date(year, 1, 1))
            last = min(last_day, date(year, 12, 31))
            for interval in missing_days(first, last, coverage[station["station_id"]]):
                by_range[interval].append(station)
    jobs = []
    for (first, last), group in sorted(by_range.items()):
        ordered = sorted(group, key=lambda station: station["station_id"])
        jobs.extend((ordered[i:i + batch], first, last) for i in range(0, len(ordered), batch))

    estimate = sum(weight(len(group), len(FIELDS), (last - first).days + 1) for group, first, last in jobs)
    print(f"ERA5: {len(paths)} cached payloads, {len(jobs)} requests for gaps (~{estimate} weighted calls)", flush=True)

    def get(job):
        group, first, last = job
        try:
            return str(request_weather(http, root, group, model="era5", first=first, last=last))
        except (ValueError, OSError) as error:
            print(f"Weather {group[0]['station_id']} {first} to {last}: {error}", flush=True)
            return None

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(get, jobs))
    return paths + [path for path in results if path], sum(path is None for path in results)


def model_run(http, root):
    path = root / "ecmwf_ifs025" / "model-meta.json"
    cached = load(path)
    now = utcnow()
    if cached and now - datetime.fromisoformat(cached["checked_at"]) < timedelta(hours=1):
        return cached["run"]
    def parse(response):
        body = response.json()
        if not isinstance(body, dict) or not body.get("last_run_availability_time"):
            raise ValueError("Open-Meteo run availability missing")
        return str(body["last_run_availability_time"])
    run = http.get("open-meteo", MODEL_METADATA, validate=parse)
    save(path, dict(run=run, checked_at=now.isoformat()))
    return run


def live_weather(http, root, stations, *, batch=8):
    run = model_run(http, root)
    ordered = sorted(stations, key=lambda station: station["station_id"])
    return [str(request_weather(http, root, ordered[i:i + batch], model="ecmwf_ifs025", run=run))
            for i in range(0, len(ordered), batch)]


def weather_rows(paths, station_id):
    for path in paths:
        record = load(Path(path))
        if station_id not in record["station_ids"]:
            continue
        values = record["values"][record["station_ids"].index(station_id)]
        for i, hour in enumerate(values["hourly"]["time"]):
            row = {FIELDS[name][0]: values["hourly"][name][i] for name in record["variables"]}
            yield dict(row, datetime_utc=hour + "+00:00", elevation=values.get("elevation"),
                       weather_model=record["model"], weather_fetched_at=record["fetched_at"],
                       weather_grid_latitude=values["latitude"], weather_grid_longitude=values["longitude"],
                       weather_product="reanalysis" if record["run"] is None else "operational_model",
                       weather_run=record["run"])
