"""Sample bounded native ERA5 time series without downloading global planes."""
from collections import defaultdict
from contextlib import closing
from datetime import date, timedelta
from math import atan2, degrees, exp, hypot
from time import monotonic

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .global_queue import queue_connect
from .http import Http, HttpError, utcnow
from .openaq import timestamp
from .processing import WEATHER
from .storage import exclusive, identity, load, promote, save
from .weather import FIELDS, archive_weather, request_weather, weather_rows

EARTHMOVER = "era5-earthmover-native-0p25"
VARIABLES = {"t2m": "K", "d2m": "K", "sp": "Pa", "u10": "m s**-1", "v10": "m s**-1",
             "tcc": "(0 - 1)", "blh": "m", "z_sfc": "m**2 s**-2"}
CDS_ARCO = ("https://arco.datastores.ecmwf.int/cadl-arco-geo-002/arco/"
            "reanalysis_era5_single_levels/sfc/geoChunked.zarr/.zmetadata")
REFERENCE = {
    "open_meteo": "https://open-meteo.com/en/docs/historical-weather-api",
    "cds_hourly": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels",
    "cds_timeseries": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries",
    "cds_arco": "https://confluence.ecmwf.int/pages/viewpage.action?navigatingVersions=true&pageId=699689222",
    "earthmover": "https://registry.opendata.aws/earthmover-era5/",
    "google_arco": "https://github.com/google-research/arco-era5",
}


class NativeERA5:
    def __init__(self):
        import icechunk
        import xarray

        source = icechunk.s3_storage(bucket="earthmover-icechunk-era5", prefix="icechunkV2",
                                     region="us-east-1", anonymous=True, network_stream_timeout_seconds=25)
        self.session = icechunk.Repository.open(source).readonly_session("main")
        self.snapshot = str(self.session.snapshot_id)
        self.dataset = xarray.open_zarr(self.session.store, group="single/temporal", consolidated=False, chunks=None)
        self.dataset = self.dataset[list(VARIABLES)]
        self.times = self.dataset.indexes["valid_time"]
        if not self.times.is_unique or not self.times.is_monotonic_increasing:
            raise ValueError("Native ERA5 time axis is not strictly ordered")
        self.latitude = self.dataset.latitude.values
        self.longitude = self.dataset.longitude.values
        for field, unit in VARIABLES.items():
            actual = self.dataset[field].attrs.get("units")
            if actual != unit:
                raise ValueError(f"Unexpected ERA5 units for {field}: {actual!r}")

    def cell(self, lat, lon):
        i = int(np.argmin(np.abs(self.latitude - lat)))
        j = int(np.argmin(np.abs((self.longitude - lon + 180) % 360 - 180)))
        return i, j

    def read(self, station, start, end, cache):
        start, end = (pd.Timestamp(hour).tz_convert("UTC").tz_localize(None) for hour in (start, end))
        if not self.times[0] <= start <= end <= self.times[-1]:
            raise ValueError("Requested weather range falls outside this ERA5 snapshot")
        if (end - start).days > 366:
            raise ValueError("Native ERA5 work must be partitioned by year or less")
        i, j = self.cell(station["latitude"], station["longitude"])
        # Station identity and elevation are intentionally absent: this product
        # always uses the same native height and never downscales or lapse-corrects.
        key = identity([EARTHMOVER, self.snapshot, i, j, start.isoformat(), end.isoformat()])
        path = cache / EARTHMOVER / f"{key}.json"
        cached = load(path)
        if cached is not None:
            return cached, True
        timer = monotonic()
        point = self.dataset.isel(latitude=i, longitude=j).sel(valid_time=slice(start, end)).load()
        times = pd.DatetimeIndex(point.valid_time.values).tz_localize("UTC")
        if (len(times) != (end - start) // pd.Timedelta(hours=1) + 1
                or any(times[1:] - times[:-1] != pd.Timedelta(hours=1))):
            raise ValueError("ERA5 time series has unexpected hourly coverage")
        fetched_at = utcnow().isoformat()
        grid_lon = (float(point.longitude) + 180) % 360 - 180
        elevation = float(point.z_sfc) / 9.80665
        rows = []
        for index, hour in enumerate(times):
            value = {v: float(point[v].values[index]) for v in VARIABLES if v != "z_sfc"}
            if not all(np.isfinite(x) for x in value.values()):
                continue
            temperature, dewpoint = value["t2m"] - 273.15, value["d2m"] - 273.15
            humidity = min(100, 100 * exp(17.625 * dewpoint / (243.04 + dewpoint) -
                                         17.625 * temperature / (243.04 + temperature)))
            u, v = value["u10"], value["v10"]
            rows.append(dict(datetime_utc=hour.isoformat(), temperature=temperature, humidity=humidity,
                             pressure=value["sp"] / 100, wind_speed=hypot(u, v),
                             wind_direction=degrees(atan2(-u, -v)) % 360 if u or v else None,
                             cloud_cover=value["tcc"] * 100, boundary_layer_height=value["blh"],
                             elevation=elevation, weather_grid_latitude=float(point.latitude),
                             weather_grid_longitude=grid_lon, weather_fetched_at=fetched_at,
                             weather_product="reanalysis", weather_model=EARTHMOVER, weather_run=self.snapshot))
        payload = dict(source=REFERENCE["earthmover"], snapshot=self.snapshot, cell=[i, j],
                       elevation_method="native geopotential / 9.80665; no station correction",
                       chunk_shapes={k: list(point[k].encoding["chunks"]) for k in VARIABLES},
                       point_uncompressed_bytes=int(sum(point[v].nbytes for v in VARIABLES)),
                       query_seconds=round(monotonic() - timer, 3), rows=rows)
        save(path, payload)
        return payload, False


def difference(rows, reference, fields):
    named = {pd.Timestamp(row["datetime_utc"]): row for row in reference}
    differences = defaultdict(list)
    for row in rows:
        other = named.get(pd.Timestamp(row["datetime_utc"]), {})
        for field in fields:
            a, b = row.get(field), other.get(field)
            if a is None or b is None or not np.isfinite(a) or not np.isfinite(b):
                continue
            error = a - b
            differences[field].append((error + 180) % 360 - 180 if field == "wind_direction" else error)
    return {k: dict(pairs=len(v), bias=float(np.mean(v)), mae=float(np.mean(np.abs(v))),
                    rmse=float(np.sqrt(np.mean(np.square(v))))) for k, v in differences.items()}


def benchmark(root, raw, baseline, config):
    http = Http(raw / "logs")
    try:
        data = http.get("reference", CDS_ARCO)
        cds = dict(status=200, bytes=len(data))
    except (HttpError, OSError) as error:
        cds = dict(status=getattr(error, "status", None), reason=type(error).__name__)
    demos = set(load(config)["demo_location_ids"])
    stations = [station for station in load(baseline / "stations.json") if station["location_id"] in demos]
    first, last = date(2025, 1, 18), date(2025, 1, 19)
    started = monotonic()
    archived = request_weather(http, root / "weather", stations, model="era5", first=first, last=last)
    open_meteo_seconds = round(monotonic() - started, 3)
    initialized = monotonic()
    source = NativeERA5()
    init_seconds = round(monotonic() - initialized, 3)
    fields = ["temperature", "humidity", "pressure", "wind_speed", "wind_direction", "cloud_cover",
              "boundary_layer_height"]
    comparisons = []
    coverage_start = f"{first.isoformat()}T00:00:00+00:00"
    coverage_end = f"{last.isoformat()}T23:00:00+00:00"
    with duckdb.connect() as db:
        for station in stations:
            native, cached = source.read(station, coverage_start, coverage_end, root / "weather")
            bulk = native["rows"]
            online = list(weather_rows([archived], station["station_id"]))
            baseline_path = baseline / "table" / "year=2025" / f'{station["station_id"]}.parquet'
            frozen = db.execute("""
                SELECT datetime_utc, temperature, humidity, pressure, wind_speed, wind_direction, cloud_cover,
                       boundary_layer_height, weather_grid_latitude, weather_grid_longitude, elevation
                FROM read_parquet(?) WHERE datetime_utc BETWEEN ?::TIMESTAMPTZ AND ?::TIMESTAMPTZ
                ORDER BY datetime_utc
                """, [str(baseline_path), coverage_start, coverage_end]).fetchdf().to_dict("records")
            def sampling(rows):
                return {k: rows[0].get(k) if rows else None for k in
                        ("weather_grid_latitude", "weather_grid_longitude", "elevation")}
            comparisons.append(dict(station_id=station["station_id"], requested=[station["latitude"], station["longitude"]],
                                    hours_native=len(bulk), hours_open_meteo=len(online), hours_frozen=len(frozen),
                                    native_coordinates=sampling(bulk), open_meteo_coordinates=sampling(online),
                                    frozen_coordinates=sampling(frozen), native_against_frozen=difference(bulk, frozen, fields),
                                    open_meteo_against_frozen=difference(online, frozen, fields),
                                    native_against_open_meteo=difference(bulk, online, fields), cache_hit=cached,
                                    native_seconds=native["query_seconds"], native_cell=native["cell"],
                                    uncompressed_point_bytes=native["point_uncompressed_bytes"],
                                    chunk_shapes=native["chunk_shapes"]))
    report = dict(reference=REFERENCE, hourly_resolution="UTC 1h", start=coverage_start, end=coverage_end,
                  era5_snapshot=source.snapshot, era5_first=str(source.times[0]), era5_latest=str(source.times[-1]),
                  native_initialization_seconds=init_seconds, open_meteo_seconds=open_meteo_seconds,
                  open_meteo_cache_bytes=archived.stat().st_size, open_meteo_attempt_log=http.log.name,
                  open_meteo_requested_weight=len(stations), cds_arco_anonymous=cds,
                  cds_standard_and_timeseries="Authenticated data transfer not attempted; no CDS credential supplied",
                  native_application="Separate native-grid product; no equivalence assumed with Open-Meteo",
                  native_omitted=["precipitation", "solar_radiation"],
                  native_omitted_reason="Accumulation and reference-hour conversions not yet validated",
                  network_bytes_native=None, network_bytes_native_status="Not exposed by Icechunk request client",
                  fields_units={field: unit for field, unit in FIELDS.values()}, stations=comparisons)
    save(root / "weather_benchmark.json", report)
    return report


def backfill_weather(root, raw, baseline, *, source, phase, limit, station_ids=(), include_benchmark=False,
                     native_calendar_year=False, cache_root=None):
    """Produce weather-only staging shards. The release attaches them to observed hours."""
    import json

    from .global_collection import baseline_schema

    if not 1 <= limit <= 100:
        raise ValueError("Weather batches are limited to 1–100 chosen tasks per invocation")
    started, timer = utcnow().isoformat(), monotonic()
    directory = root / "weather-parts"
    directory.mkdir(parents=True, exist_ok=True)
    http = Http(raw / "logs")
    base_ids = {station["station_id"] for station in load(baseline / "stations.json")}
    with closing(queue_connect(root)) as db:
        results = db.execute("""
            SELECT s.station_id,s.payload,t.start_utc,t.end_utc,t.id,t.summary
            FROM tasks t JOIN stations s ON t.location_id=s.id
            WHERE t.state='done' AND t.phase=? ORDER BY s.priority,t.id
            """, [phase]).fetchall()
    selected = []
    for result in results:
        station = json.loads(result["payload"])
        if station_ids and station["station_id"] not in station_ids and str(station["location_id"]) not in station_ids:
            continue
        if station["station_id"] in base_ids and not station_ids and not include_benchmark:
            continue
        summary = json.loads(result["summary"])
        start, end = timestamp(result["start_utc"]), max(map(timestamp, summary["latest"].values()))
        jobkey = identity([source, result["id"], result["start_utc"], result["end_utc"]])[:16]
        if (directory / f"{jobkey}.json").exists():
            continue
        selected.append((station, start, end, jobkey))
        if len(selected) >= limit:
            break
    raw_weather = cache_root or root / "weather"
    failures = []
    weather_errors = (HttpError, OSError, ValueError)
    if source == "native" and selected:
        from icechunk import IcechunkError

        weather_errors += (IcechunkError,)
        try:
            model = NativeERA5()
        except weather_errors as error:
            failures.append(dict(reason=type(error).__name__, scope="native_archive_initialization",
                                 deferred_tasks=len(selected)))
            selected = []
    schema = baseline_schema(baseline)
    names = ["station_id", "datetime_utc", *WEATHER, "elevation", "weather_grid_latitude", "weather_grid_longitude",
             "weather_fetched_at", "weather_model", "weather_product", "weather_run"]
    weather_schema = pa.schema([schema.field(name) for name in names])
    successes = []
    hits = misses = 0
    groups = defaultdict(list)
    with exclusive(root / "weather.worker.lock", timeout=4):
        for station, start, end, jobkey in selected:
            if source == "open-meteo":
                available = min(end.date(), utcnow().date() - timedelta(days=6))
                if available >= start.date():
                    groups[(start.date(), available)].append(station)
        archives = {}
        if source == "open-meteo":
            for (first, last), stations in groups.items():
                paths, failed = archive_weather(http, raw_weather, stations,
                                                timestamp(f"{first}T00:00:00Z"), timestamp(f"{last}T23:00:00Z"))
                archives.update({station["station_id"]: paths for station in stations})
                if failed:
                    failures.append(dict(first=first.isoformat(), last=last.isoformat(), failed_requests=failed))
        for station, start, end, jobkey in selected:
            try:
                if source == "native":
                    first_hour, last_hour = (pd.Timestamp(value).tz_localize("UTC")
                                             for value in (model.times[0], model.times[-1]))
                    start, end = max(start, first_hour), min(end, last_hour)
                    if end < start:
                        failures.append(dict(station_id=station["station_id"], reason="outside_native_archive"))
                        continue
                    windows = [(start, end)]
                    if native_calendar_year:
                        windows = [(max(first_hour, pd.Timestamp(f"{year}-01-01",tz="UTC")),
                                    min(last_hour, pd.Timestamp(f"{year+1}-01-01",tz="UTC") - pd.Timedelta(hours=1)))
                                   for year in range(start.year, end.year+1)]
                    rows = []
                    for first, last in windows:
                        weather, cached = model.read(station, first, last, raw_weather)
                        hits += int(cached)
                        misses += int(not cached)
                        rows.extend(weather["rows"])
                else:
                    rows = list(weather_rows(archives.get(station["station_id"], []), station["station_id"]))
                rows = [dict(row, station_id=station["station_id"], datetime_utc=timestamp(row["datetime_utc"]),
                             weather_fetched_at=timestamp(row["weather_fetched_at"])) for row in rows
                        if start <= timestamp(row["datetime_utc"]) <= end]
                if not rows:
                    failures.append(dict(station_id=station["station_id"], reason="no_complete_weather_hours"))
                    continue
                target, temp = directory / f"{jobkey}.parquet", directory / f".{jobkey}.parquet.tmp"
                pq.write_table(pa.Table.from_pylist(rows, schema=weather_schema), temp, compression="zstd")
                promote(temp, target)
                item = dict(station_id=station["station_id"], source=source, rows=len(rows),
                            start=start.isoformat(), end=end.isoformat(), file=target.name)
                save(directory / f"{jobkey}.json", item)
                successes.append(item)
            except weather_errors as error:
                failures.append(dict(station_id=station["station_id"], reason=type(error).__name__,
                                     http_status=getattr(error, "status", None)))
    result = dict(source=source, phase=phase, started=started, finished=utcnow().isoformat(),
                  elapsed_seconds=round(monotonic() - timer, 2), log=http.log.name,
                  succeeded=successes, failed=failures, grid_cache_hits=hits, grid_cache_misses=misses)
    save(root / "runs" / f"weather-{source}-{utcnow():%Y%m%dT%H%M%S}.json", result)
    return result
