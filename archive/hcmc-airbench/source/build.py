"""Construct and audit hourly observations and historical forecast verification."""

from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
import pandas as pd

from noaa import CACHE, HOURS, LEADS, POINTS
from sources import ADS_PROCESS, LOG, RAW, ROOT, record

OUT = ROOT / "data" / "processed"
HEALTHY = ("2021-02-23", "2022-06-22")
MODERN = ("2025-02-12", "2026-12-05")
PREVIOUS = ("2024-11-19", "2025-02-13")
CORE = ("2025-09-01", "2026-09-01")
AUGUST = ("2026-08-01", "2026-09-01")
WINDOWS = {"healthyair": HEALTHY, "cmt8": MODERN}
TZ = "Asia/Ho_Chi_Minh"
COLUMNS = ["station_id", "valid_time_utc", "variable", "units", "value",
           "sensor_id", "source_id", "source"]
HEALTHY_VARS = {"TSP": "tsp", "PM2.5": "pm25", "O3": "o3", "CO": "co", "NO2": "no2",
                "SO2": "so2", "Temperature": "temperature", "Humidity": "relative_humidity"}
WEATHER = {
    "tmpc": ("temperature", "°C", 1), "relh": ("relative_humidity", "%", 1),
    "sknt": ("wind_speed", "m/s", 0.514444444), "drct": ("wind_direction", "degree", 1),
    "alti": ("altimeter", "hPa", 33.8638867), "mslp": ("sea_level_pressure", "hPa", 1),
    "dwpc": ("dew_point", "°C", 1), "gust": ("wind_gust", "m/s", 0.514444444),
    "vsby": ("visibility", "km", 1.609344), "p01i": ("precipitation_1h", "mm", 25.4),
}
OBS_UNITS = {
    "pm25": "µg/m³", "pm10": "µg/m³", "pm1": "µg/m³", "um003": "particles/cm³",
    "temperature": "°C", "relative_humidity": "%", "tsp": "µg/m³",
    "co": "µg/m³", "o3": "µg/m³", "no2": "µg/m³", "so2": "µg/m³",
}
OPENAQ_VARS = {"relativehumidity": "relative_humidity"}
WEATHER_JOIN = ["temperature", "relative_humidity", "wind_speed", "wind_direction",
                "altimeter", "sea_level_pressure"]
HEALTHY_ARTICLE = "https://pmc.ncbi.nlm.nih.gov/articles/PMC9720438/"


def utc(value):
    return pd.Timestamp(value, tz="UTC")


def between(values, limits):
    return values.ge(utc(limits[0])) & values.lt(utc(limits[1]))


def write_csv(frame, label):
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{label}.csv"
    temporary = OUT / f"{label}.csv.partial"
    frame.to_csv(temporary, index=False, date_format="%Y-%m-%dT%H:%M:%SZ", float_format="%.8g")
    temporary.replace(target)


def stations():
    categories = ("Nền đô thị", "Giao thông", "Công nghiệp", "Dân cư",
                  "Giao thông", "Giao thông và dân cư")
    rows = [
        ("cmt8", "CMT8", "air", *POINTS["cmt8"], "AirGradient Open Air O-1PS",
         "AirGradient / Thomas Versteeg", "https://explore.openaq.org/locations/3276359"),
        ("vvts", "Tân Sơn Nhất (VVTS)", "weather", 10.8167, 106.6667, "METAR",
         "Sân bay", "https://mesonet.agron.iastate.edu/sites/site.php?station=VVTS&network=VN__ASOS"),
        ("one_verandah", "One Verandah Ciel", "air", 10.77698, 106.751552,
         "AirGradient (model at old site unverified)", "Triển khai trước CMT8",
         "https://explore.openaq.org/locations/3276359"),
    ]
    for n, category in enumerate(categories, 1):
        site = f"healthyair_{n}"
        rows.append((site, f"HealthyAir {n}", "air", *POINTS[site], "Sensoronic PM SCAN",
                     category, HEALTHY_ARTICLE))
    return pd.DataFrame(rows, columns=["station_id", "name", "station_type", "latitude",
                                       "longitude", "instrument", "site_context", "metadata_url"])


def valid_value(variable, value):
    invalid = value.notna() & ~np.isfinite(value)
    for key, (low, high) in {
        "relative_humidity": (0, 100), "temperature": (-10, 60), "dew_point": (-30, 60),
        "wind_direction": (0, 360), "altimeter": (850, 1100),
        "sea_level_pressure": (850, 1100),
    }.items():
        invalid |= variable.eq(key) & value.notna() & ~value.between(low, high)
    invalid |= ~variable.isin(["temperature", "dew_point"]) & value.lt(0)
    return ~invalid & value.notna()


def qc(frame, keys, flags):
    frame["value"] = pd.to_numeric(frame["value"], errors="raise")
    labels = np.select(
        [frame.value.isna(), ~valid_value(frame.variable, frame.value),
         frame.variable.eq("pm25") & frame.value.gt(500),
         frame.variable.eq("pm25") & frame.value.eq(0)],
        ["reported_missing", "invalid_range", "review_pm25_gt500", "review_pm25_zero"],
        default=flags,
    )
    frame["quality_flag"] = labels
    dupes = frame.duplicated(keys, keep=False)
    unique = frame.loc[dupes].groupby(keys, dropna=False).value.nunique(dropna=False)
    conflicts = unique[unique.gt(1)]
    repeated = set(unique.index)
    multiple = frame.set_index(keys).index.isin(repeated)
    ambiguous = frame.set_index(keys).index.isin(conflicts.index)
    frame.loc[multiple & ~ambiguous, "quality_flag"] = frame.loc[
        multiple & ~ambiguous, "quality_flag"
    ] + "|identical_duplicates"
    frame.loc[ambiguous, "quality_flag"] = "conflicting_duplicates"
    diagnostics = dict(rows_before_dedup=len(frame), duplicate_excess=int(frame.duplicated(keys).sum()),
                       conflicting_keys=len(conflicts))
    frame = frame.drop_duplicates(keys).copy()
    if len(conflicts):
        frame.loc[frame.quality_flag.eq("conflicting_duplicates"), "value"] = np.nan
    frame["usable"] = valid_value(frame.variable, frame.value)
    return frame, diagnostics


def openaq():
    src = RAW / "openaq"
    paths = sorted((src / "days").glob("*.csv.gz"))
    legacy = src / "prior-20250901-20260901.csv"
    if legacy.exists():
        paths.append(legacy)
    frames = []
    for path in paths:
        frame = pd.read_csv(path, encoding="utf-8")
        assert frame.location_id.eq(3276359).all()
        frame["source_id"] = "openaq-legacy" if path == legacy else f"openaq-{path.name[-15:-7]}"
        frames.append(frame)
    raw = pd.concat(frames, ignore_index=True)
    raw["valid_time_utc"] = pd.to_datetime(raw.datetime, format="ISO8601", utc=True)
    raw["station_id"] = raw.location.map({
        "CMT8-3246311": "cmt8", "One Verandah Ciel 13th floor-3246311": "one_verandah",
    })
    coordinates = stations().set_index("station_id")
    assert raw.lat.sub(raw.station_id.map(coordinates.latitude)).abs().le(0.002).all()
    assert raw.lon.sub(raw.station_id.map(coordinates.longitude)).abs().le(0.002).all()
    raw["source"] = "OpenAQ"
    raw.rename(columns={"parameter": "variable", "sensors_id": "sensor_id"}, inplace=True)
    sensor_inventory = raw.groupby(["station_id", "variable", "sensor_id", "units"]).size().reset_index(name="n")
    raw["variable"] = raw.variable.replace(OPENAQ_VARS)
    for variable, units in raw.groupby("variable").units.unique().items():
        accepted = {"temperature": "c"}.get(variable, OBS_UNITS.get(variable))
        if set(units) != {accepted}:
            raise ValueError(f"OpenAQ variable or units require review: {variable}, {units}")
    raw["units"] = raw.variable.map(OBS_UNITS)
    frame, stats = qc(raw[COLUMNS].copy(), ["station_id", "valid_time_utc", "variable"],
                      "reported_hour_low_cost_sensor")
    return frame, {**stats, "raw_sensor_inventory": sensor_inventory.to_dict("records")}


def healthyair():
    path = next((RAW / "healthyair").glob("*.csv"))
    frame = pd.read_csv(path)
    frame["valid_time_utc"] = (pd.to_datetime(frame.date, format="%d-%m-%Y %H:%M")
                               .dt.tz_localize(TZ).dt.tz_convert("UTC"))
    frame["station_id"] = frame.Station_No.map(lambda n: f"healthyair_{n}")
    frame = frame.rename(columns=HEALTHY_VARS).melt(
        id_vars=["station_id", "valid_time_utc"], value_vars=list(HEALTHY_VARS.values()),
    )
    frame["units"] = frame.variable.map(OBS_UNITS)
    frame["source"], frame["source_id"], frame["sensor_id"] = "HealthyAir", "healthyair-v1", ""
    frame, diag = qc(frame[COLUMNS].copy(), ["station_id", "valid_time_utc", "variable"],
                     "published_hour_no_sample_qc")
    return frame, {**diag, "raw_rows": diag["rows_before_dedup"] // len(HEALTHY_VARS)}


def iem(items):
    by_file = []
    for item in items:
        frame = pd.read_csv(ROOT / item["path"])
        frame["valid_time_utc"] = pd.to_datetime(frame.valid, format="%Y-%m-%d %H:%M", utc=True)
        frame = frame.loc[between(frame.valid_time_utc, (item["start"], item["end_exclusive"]))].copy()
        assert frame.station.eq("VVTS").all()
        assert frame.lat.sub(10.8167).abs().le(0.002).all() and frame.lon.sub(106.6667).abs().le(0.002).all()
        frame["source_id"] = f"iem-{item['start']}"
        by_file.append(frame)
    wide = pd.concat(by_file, ignore_index=True)
    variables = [name for name in WEATHER if name in wide]
    long = []
    for name in variables:
        variable, unit, scale = WEATHER[name]
        data = wide.loc[wide.source_id.isin(
            f"iem-{item['start']}" for item, subset in zip(items, by_file) if name in subset
        ), ["valid_time_utc", "source_id", name]].rename(columns={name: "value"})
        data["trace"] = data.value.eq("T")
        data["value"] = pd.to_numeric(data.value.replace("T", "0"), errors="raise") * scale
        data["variable"], data["units"] = variable, unit
        long.append(data)
    weather = pd.concat(long, ignore_index=True)
    weather["station_id"], weather["source"], weather["sensor_id"] = "vvts", "IEM", ""
    clean, diag = qc(weather[COLUMNS + ["trace"]].copy(),
                     ["station_id", "valid_time_utc", "variable"], "reported_metar")
    return clean, {**diag, "raw_reports": len(wide)}


def version(init):
    if init < datetime(2022, 10, 19, 12, tzinfo=timezone.utc):
        return "GEFS-Aerosols v12 (exact build unverified)"
    return "GEFS-Aerosols v12.3 family (exact build unverified)"


@lru_cache
def distance(latitude, longitude, grid_latitude, grid_longitude):
    a_lat, a_lon, b_lat, b_lon = np.radians([latitude, longitude, grid_latitude, grid_longitude])
    h = np.sin((a_lat-b_lat)/2)**2 + np.cos(a_lat)*np.cos(b_lat)*np.sin((a_lon-b_lon)/2)**2
    return 6371*2*np.arcsin(np.sqrt(h))


def forecasts():
    rows, manifest = [], []
    historical_start, historical_end = map(utc, HEALTHY)
    modern_start, modern_end = map(utc, MODERN)
    for path in sorted(CACHE.rglob("*.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        valid = datetime.fromisoformat(result["valid"])
        init = datetime.fromisoformat(result["init"])
        lead = result["lead"]
        is_historical = historical_start <= valid < historical_end
        if not is_historical and not modern_start <= valid < modern_end:
            continue
        sites = [station for station in POINTS if station.startswith("healthyair_")] if is_historical else ["cmt8"]
        source_id = "noaa-" + result["key"]
        manifest.append(dict(
            source_id=source_id, source="NOAA", url=result["url"], sha256=result["payload_sha256"],
            bytes=result["payload_bytes"], byte_start=result["start_byte"], byte_end=result["end_byte"],
            object_etag=result["etag"], archive_last_modified=result["archive_last_modified"],
            mode="indexed_byte_range", licence="NOAA NODD",
        ))
        for station in sites:
            point = result["points"][station]
            rows.append(dict(
                station_id=station, forecast_source="NOAA", model_version=version(init),
                init_time_utc=init, valid_time_utc=valid, lead_time_hours=lead, available_at_utc="",
                variable="pm25", units="µg/m³", pm25_forecast=point["nearest"],
                pm25_bilinear=point["bilinear"], grid_latitude=point["lat"], grid_longitude=point["lon"],
                grid_distance_km=distance(*POINTS[station], point["lat"], point["lon"]),
                grid_method="nearest_cell_0.25deg",
                forecast_quality_flag="review_pm25_gt500" if point["nearest"] > 500 else "verified_grib",
                source_id=source_id,
            ))
    frame = pd.DataFrame(rows).sort_values(["station_id", "valid_time_utc", "lead_time_hours"])
    assert (frame.init_time_utc + pd.to_timedelta(frame.lead_time_hours, unit="h")).eq(frame.valid_time_utc).all()
    assert not frame.duplicated(["station_id", "forecast_source", "init_time_utc", "lead_time_hours"]).any()
    assert frame.pm25_forecast.ge(0).all() and np.isfinite(frame.pm25_forecast).all()
    assert frame.valid_time_utc.dt.hour.isin(HOURS).all() and frame.lead_time_hours.isin(LEADS).all()
    return frame, manifest


def join(forecast, obs, weather):
    label = obs.loc[obs.variable.eq("pm25"),
                    ["station_id", "valid_time_utc", "value", "quality_flag", "source_id", "usable"]]
    label = label.rename(columns={"value": "pm25_observed", "quality_flag": "observation_quality_flag",
                                  "source_id": "observation_source_id"})
    label.loc[~label.usable, "pm25_observed"] = np.nan
    times = weather.loc[weather.usable & weather.variable.isin(WEATHER_JOIN)
                        & weather.valid_time_utc.dt.minute.eq(0)]
    met = times.pivot(index="valid_time_utc", columns="variable", values="value").reindex(columns=WEATHER_JOIN)
    met["weather_station_id"] = "vvts"
    met["weather_source_id"] = times.groupby("valid_time_utc").source_id.first()
    merged = forecast.merge(label.drop(columns="usable"), how="left", validate="many_to_one",
                            on=["station_id", "valid_time_utc"])
    merged = merged.merge(met, how="left", validate="many_to_one", on="valid_time_utc")
    merged["observation_quality_flag"] = merged.observation_quality_flag.fillna("hour_absent")
    merged["forecast_error"] = merged.pm25_forecast - merged.pm25_observed
    assert len(merged) == len(forecast)
    return merged


def availability(raw, frequency, period_for):
    rows = []
    for (source, station, variable), group in raw.groupby(["source", "station_id", "variable"]):
        limits = period_for.get(source)
        if not limits:
            continue
        bins = pd.date_range(limits[0], limits[1], freq=frequency, tz="UTC", inclusive="left")
        groups = group.groupby(group.valid_time_utc.dt.strftime("%Y-%m"))
        for month, n in pd.Series(bins.strftime("%Y-%m")).value_counts().sort_index().items():
            if month not in groups.groups:
                count = usable = invalid = flagged = 0
            else:
                sub = groups.get_group(month)
                count, usable = len(sub), int(sub.usable.sum())
                invalid = int(sub.quality_flag.eq("invalid_range").sum())
                flagged = int(sub.quality_flag.str.startswith("review_").sum())
            rows.append(dict(source=source, station_id=station, variable=variable, month=month,
                             expected_slots=n, reported=count, usable=usable, invalid=invalid,
                             flagged=flagged, coverage=usable/n))
    return rows


def metrics(verified):
    frame = verified.loc[verified.pm25_observed.notna()].copy()
    frame["month"] = frame.valid_time_utc.dt.strftime("%Y-%m")
    frame["target_hour_utc"] = frame.valid_time_utc.dt.hour
    frame["scope"] = np.where(frame.station_id.eq("cmt8"), "cmt8_all", "historical")
    core = frame.loc[frame.station_id.eq("cmt8") & between(frame.valid_time_utc, CORE)].assign(scope="cmt8_core")
    august = core.loc[between(core.valid_time_utc, AUGUST)].assign(scope="august")
    frame = pd.concat([frame, core, august], ignore_index=True)
    rows = []
    base = ["scope", "forecast_source", "lead_time_hours"]
    count = frame.groupby(["scope", "forecast_source", "station_id", "valid_time_utc"])
    common = frame.loc[count.lead_time_hours.transform("nunique").eq(len(LEADS))]
    supports = (("available", frame), ("common_all_leads", common))
    for support, matched in supports:
        for idx, group in matched.groupby(base):
            rows.append(score(group, dict(zip(base, idx)), support))
        if support == "common_all_leads":
            continue
        for keys in (["station_id"], ["station_id", "month"], ["station_id", "target_hour_utc"]):
            for idx, group in matched.groupby(base + keys):
                rows.append(score(group, dict(zip(base + keys, idx)), support))
    return pd.DataFrame(rows)


def score(group, strata, support):
    y, forecast, e = group.pm25_observed, group.pm25_forecast, group.forecast_error
    valid_corr = len(group) >= 3 and y.nunique() > 1 and forecast.nunique() > 1
    return dict(
        **strata, support=support,
        n=len(group), target_hours=group.valid_time_utc.nunique(),
        station_hours=group[["station_id", "valid_time_utc"]].drop_duplicates().shape[0],
        mae=e.abs().mean(), rmse=np.sqrt(e.pow(2).mean()), bias=e.mean(),
        median_absolute_error=e.abs().median(), forecast_gt500=int(forecast.gt(500).sum()),
        pearson=forecast.corr(y) if valid_corr else np.nan,
        spearman=forecast.rank().corr(y.rank()) if valid_corr else np.nan,
        bilinear_mae=(group.pm25_bilinear-y).abs().mean(),
    )


def timing_sensitivity(forecast, observed):
    """Report sensitivity to label timestamps with identical support across offsets."""
    pm = observed.loc[
        observed.variable.eq("pm25") & observed.usable,
        ["station_id", "valid_time_utc", "value"],
    ]
    shifted = forecast.loc[forecast.lead_time_hours.eq(24),
                           ["station_id", "valid_time_utc", "pm25_forecast"]].copy()
    offsets = (-7, -1, 0, 1, 7)
    columns = [f"obs_{h:+}" for h in offsets]
    for offset, name in zip(offsets, columns):
        labels = pm.assign(valid_time_utc=pm.valid_time_utc - pd.Timedelta(hours=offset))
        shifted = shifted.merge(labels.rename(columns={"value": name}),
                                on=["station_id", "valid_time_utc"], how="left",
                                validate="many_to_one")
    rows = []
    for station, group in shifted.dropna(subset=columns).groupby("station_id"):
        for offset, name in zip(offsets, columns):
            delta = group.pm25_forecast - group[name]
            rows.append(dict(station_id=station, lead_time_hours=24, observation_offset_hours=offset,
                             n=len(group), mae=delta.abs().mean(), bias=delta.mean(),
                             pearson=group.pm25_forecast.corr(group[name])))
    return pd.DataFrame(rows)


def inventory_rows(source_log):
    oaq = source_log["openaq"]
    rows = [
        dict(source_id="healthyair-v1", source="HealthyAir", licence="CC BY 4.0",
             **source_log["healthyair"]["file"]),
        dict(source_id="cams-ads", source="CAMS", url=ADS_PROCESS,
             licence="Copernicus licence (see catalogue)", mode=f"HTTP {source_log['cams']['execution_http']}"),
    ]
    if oaq["prior_extract"]:
        rows.append(dict(source_id="openaq-legacy", source="OpenAQ",
                         licence="CC BY 4.0", **oaq["prior_extract"]))
    for item in oaq["objects"]:
        day = item["key"].rsplit("-", 1)[-1].split(".")[0]
        rows.append(dict(source_id=f"openaq-{day}", source="OpenAQ", licence="CC BY 4.0", **item))
    for item in source_log["iem"]:
        rows.append(dict(source_id=f"iem-{item['start']}", source="IEM",
                         licence="IEM public domain", **item))
    return rows


def variable_inventory(observations, weather):
    rows = []
    for data in (observations, weather):
        for (source, station_id, name, unit), group in data.groupby(
            ["source", "station_id", "variable", "units"]
        ):
            usable = int(group.usable.sum())
            rows.append(dict(
                source=source, station_id=station_id, variable=name, units=unit,
                received=len(group), usable=usable,
                status="sampled" if usable else "empty_field",
            ))
    entries = {}
    for path in sorted((RAW / "noaa").glob("*.idx")):
        for line in path.read_text(encoding="utf-8").splitlines():
            fields = line.split(":")
            if len(fields) < 7:
                continue
            name, level, *detail = fields[3:5] + fields[6:]
            descriptor = " · ".join(detail)
            extracted = name == "PMTF" and level == "surface" and detail[:2] in (
                ["aerosol=Total aerosol", "aerosol_size <2.5e-06"],
                ["aerosol=Total Aerosol", "aerosol_size <2.5e-06"],
            )
            key = name, level, descriptor.lower()
            entry = entries.setdefault(key, dict(
                source="NOAA", variable=name, level=level, descriptor=descriptor,
                units="µg/m³" if extracted else None,
                status="sampled" if extracted else "indexed_only", example=path.name,
            ))
            entry["indexed_samples"] = entry.get("indexed_samples", 0) + 1
    rows.extend(entries.values())
    ads = json.loads((RAW / "cams" / "process.json").read_text(encoding="utf-8"))
    values = ads["inputs"]["variable"]["schema"]["items"]["enum"]
    for name in values:
        rows.append(dict(source="CAMS", variable=name, status="catalogue_only"))
    return pd.DataFrame(rows)


def table_summary(frame, time_col):
    result = dict(rows=len(frame), columns=len(frame.columns),
                  nulls={key: int(n) for key, n in frame.replace("", np.nan).isna().sum().items() if n},
                  station_count=frame.station_id.nunique() if "station_id" in frame else None,
                  variables=sorted(frame.variable.unique()) if "variable" in frame else None)
    if time_col in frame:
        result.update(start=frame[time_col].min().isoformat(), end=frame[time_col].max().isoformat())
    return result


def report_summary(tables, source_log, qc_details):
    merged = tables["forecast_verification"]
    labels = tables["air_observations"]
    joins = {}
    for region, limits in (("august", AUGUST), ("cmt8_core", CORE), ("cmt8_all", MODERN),
                           ("historical", HEALTHY)):
        subset = merged.loc[between(merged.valid_time_utc, limits)]
        usable = subset.loc[subset.pm25_observed.notna()]
        expected = len(pd.date_range(*limits, inclusive="left")) * len(LEADS) * len(HOURS)
        joins[region] = dict(
            expected_fields=expected, fields=subset.source_id.nunique(), forecast_rows=len(subset),
            predicted_hours=subset.valid_time_utc.nunique(), matched_rows=len(usable),
            matched_hours=usable.valid_time_utc.nunique(),
            matched_station_hours=usable[["station_id", "valid_time_utc"]].drop_duplicates().shape[0],
            matched_with_weather=int(usable[WEATHER_JOIN[:4]].notna().all(axis=1).sum()),
            unique_nearest_cells=subset[["grid_latitude", "grid_longitude"]].drop_duplicates().shape[0],
            forecast_gt500=int(subset.pm25_forecast.gt(500).sum()),
            matched_forecast_gt500=int(usable.pm25_forecast.gt(500).sum()),
            max_forecast=float(subset.pm25_forecast.max()),
        )
    by_source = {}
    for source, group in labels.groupby("source"):
        by_source[source] = table_summary(group, "valid_time_utc")
    core = labels.loc[labels.station_id.eq("cmt8") & labels.variable.eq("pm25")
                      & labels.usable & between(labels.valid_time_utc, CORE)]
    expected = pd.date_range(*CORE, freq="h", tz="UTC", inclusive="left")
    absent = pd.Series(expected.isin(core.valid_time_utc))
    gaps = (~absent).groupby(absent.cumsum()).sum().max()
    return dict(
        tables={key: table_summary(frame, "valid_time_utc") for key, frame in tables.items()},
        by_source=by_source, joins=joins, qc=qc_details, core_pm25_hours=len(core),
        core_pm25_expected=len(expected), core_pm25_max_gap=int(gaps),
        cams=source_log["cams"], healthyair=source_log["healthyair"],
        noaa_logs={path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(LOG.glob("noaa-*.json"))},
    )


def main():
    log = json.loads((LOG / "observation-sources.json").read_text(encoding="utf-8"))["results"]
    modern, modern_qc = openaq()
    history, history_qc = healthyair()
    observations = pd.concat([modern, history], ignore_index=True).sort_values(
        ["station_id", "valid_time_utc", "variable"]
    )
    assert observations.valid_time_utc.eq(observations.valid_time_utc.dt.floor("h")).all()
    weather, weather_qc = iem(log["iem"])
    modeled, manifest = forecasts()
    verified = join(modeled, observations, weather)
    coverage = availability(observations.loc[observations.station_id.ne("one_verandah")],
                            "h", {"OpenAQ": MODERN, "HealthyAir": HEALTHY})
    coverage.extend(availability(observations.loc[observations.station_id.eq("one_verandah")],
                                 "h", {"OpenAQ": PREVIOUS}))
    for window in (HEALTHY, MODERN):
        weather_window = weather.loc[between(weather.valid_time_utc, window) & weather.variable.isin(WEATHER_JOIN)]
        weather_hourly = weather_window.loc[weather_window.valid_time_utc.dt.minute.eq(0)]
        coverage.extend(availability(weather_hourly, "h", {"IEM": window}))
    fc_quality = modeled.assign(
        source="NOAA", usable=True, quality_flag=modeled.forecast_quality_flag, variable="pm25"
    ).sort_values("pm25_forecast", ascending=False).drop_duplicates(["station_id", "valid_time_utc"])
    for window in (HEALTHY, MODERN):
        coverage.extend(availability(fc_quality.loc[between(fc_quality.valid_time_utc, window)],
                                     "6h", {"NOAA": window}))
    tables = {
        "stations": stations(), "air_observations": observations, "weather_observations": weather,
        "air_forecasts": modeled, "forecast_verification": verified,
        "source_manifest": pd.DataFrame(inventory_rows(log) + manifest),
        "quality_report": pd.DataFrame(coverage), "verification_metrics": metrics(verified),
        "timing_sensitivity": timing_sensitivity(modeled, observations),
        "variable_inventory": variable_inventory(observations, weather),
    }
    cams_candidates = verified.loc[
        verified.station_id.eq("cmt8") & between(verified.valid_time_utc, AUGUST)
        & verified.init_time_utc.dt.hour.isin([0, 12]) & verified.pm25_observed.notna(),
        ["station_id", "init_time_utc", "valid_time_utc", "lead_time_hours"],
    ]
    write_csv(cams_candidates, "cams_august_candidate_keys")
    for key, frame in tables.items():
        write_csv(frame, key)
        print(key, len(frame), flush=True)
    summary = report_summary(tables, log, {"OpenAQ": modern_qc, "HealthyAir": history_qc, "IEM": weather_qc})
    summary["cams_compatible_keys_august"] = len(cams_candidates)
    record(OUT / "summary.json", summary)


if __name__ == "__main__":
    main()
