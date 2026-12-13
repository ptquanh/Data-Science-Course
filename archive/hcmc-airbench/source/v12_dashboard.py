"""Create the offline V1.2 dashboard from release and audited benchmark files."""

import json

import pandas as pd

from v12_release import RELEASE, ROOT, WORK, read_csv, write_csv


def records(frame):
    return json.loads(frame.to_json(orient="records", double_precision=10))


def main():
    stages = RELEASE / "parquet"
    stations = pd.read_parquet(stages / "stations.parquet")
    grids = pd.read_parquet(stages / "grid_matches.parquet").merge(
        stations[["station_id", "name", "latitude", "longitude"]], on="station_id", validate="many_to_one")
    air = pd.read_parquet(stages / "air_observations.parquet")
    weather = pd.read_parquet(stages / "weather_observations.parquet")
    long_fields = ["station_id", "forecast_source", "init_time_utc", "valid_time_utc", "lead_time_hours",
                   "pm25_forecast", "pm25_observed", "observation_quality_flag", "available_at_utc", "source_id"]
    long = pd.read_parquet(stages / "forecast_verification.parquet", columns=long_fields)
    for col in ("init_time_utc", "valid_time_utc", "available_at_utc"):
        long[col] = long[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    observation_fields = ["station_id", "valid_time_utc", "variable", "units", "value", "quality_flag", "source_id"]
    for frame in (air, weather):
        frame["valid_time_utc"] = frame.valid_time_utc.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    comparison = read_csv(WORK / "cams_noaa_metrics.csv")
    paired = pd.read_parquet(stages / "paired_model_comparison.parquet")
    small = paired[["station_id", "init_time_utc", "valid_time_utc", "lead_time_hours", "pm25_observed",
                    "noaa_pm25_forecast", "cams_pm25_forecast", "paired_label", "noaa_source_id", "cams_source_id"]]
    sample = pd.concat([part.loc[part.paired_label].head(12) for _, part in small.groupby("station_id")])
    write_csv(sample, WORK / "paired_model_comparison_preview.csv")
    sources = {key: records(frame[observation_fields].head(36)) for key, frame in
               (("OpenAQ", air.loc[air.source.eq("OpenAQ")]), ("HealthyAir", air.loc[air.source.eq("HealthyAir")]),
                ("IEM", weather))}
    for key in ("NOAA", "CAMS"):
        part = long.loc[long.forecast_source.eq(key) & long.pm25_observed.notna()]
        sources[key] = records(part.groupby("station_id", group_keys=False).head(5))
    catalogue = [
        ["OpenAQ", len(air.loc[air.source.eq("OpenAQ")]), "Quan trắc không khí • AirGradient"],
        ["HealthyAir", len(air.loc[air.source.eq("HealthyAir")]), "Quan trắc không khí • sáu vị trí"],
        ["IEM", len(weather), "Khí tượng METAR • VVTS"],
        ["NOAA", int(long.forecast_source.eq("NOAA").sum()), "Dự báo PM₂.₅ • GEFS-Aerosols"],
        ["CAMS", int(long.forecast_source.eq("CAMS").sum()), "Dự báo PM₂.₅ • Copernicus ADS"],
    ]
    # Compact row arrays keep offline interactions responsive and include all forecast rows.
    long_columns = ["station_id", "forecast_source", "valid_time_utc", "init_time_utc",
                    "lead_time_hours", "pm25_forecast", "pm25_observed"]
    ordered = long.sort_values("valid_time_utc")
    compact = json.loads(ordered[long_columns].to_json(orient="values", double_precision=8))
    quality = pd.read_parquet(stages / "quality_report.parquet")
    payload = dict(
        summary=json.loads((RELEASE / "dataset_audit.json").read_text(encoding="utf-8")),
        sources=sources, catalogue=catalogue, forecast=compact, grids=records(grids),
        sites=records(stations[["station_id", "name", "station_type", "latitude", "longitude"]]),
        quality=records(quality), raw=records(comparison.loc[comparison.dimension.isin(["all", "lead"])]),
        sensitivity=records(read_csv(WORK / "healthyair_sensitivity.csv")),
        raw_ci=records(read_csv(WORK / "cams_noaa_paired_ci.csv")),
        scores=records(read_csv(WORK / "benchmark_results.csv")),
        ci=records(read_csv(WORK / "benchmark_paired_ci.csv")),
    )
    template = (ROOT / "dashboard_v12.template.html").read_text(encoding="utf-8")
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    assert template.count("<!-- V12_PAYLOAD -->") == 1
    (RELEASE / "dashboard.html").write_text(template.replace("<!-- V12_PAYLOAD -->", data), encoding="utf-8")


if __name__ == "__main__":
    main()
