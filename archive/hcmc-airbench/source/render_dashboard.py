"""Render a self-contained Vietnamese HTML report from the benchmark outputs."""

import json

import pandas as pd

from build import OUT, ROOT

TABLES = {
    "Trạm và thiết bị": ("stations", None),
    "OpenAQ AirGradient": ("air_observations", ("source", "OpenAQ")),
    "HealthyAir": ("air_observations", ("source", "HealthyAir")),
    "NOAA GEFS-Aerosols": ("air_forecasts", None),
    "IEM VVTS": ("weather_observations", None),
    "Ghép dự báo và thực đo": ("forecast_verification", None),
    "Truy xuất nguồn": ("source_manifest", None),
    "Kiểm tra độ phủ": ("quality_report", None),
    "Danh mục biến": ("variable_inventory", None),
    "Chỉ số sai số": ("verification_metrics", None),
}


def main():
    data = {}
    for source, (file, predicate) in TABLES.items():
        frame = pd.read_csv(OUT / f"{file}.csv", low_memory=False)
        if predicate:
            frame = frame.loc[frame[predicate[0]].eq(predicate[1])]
        if file == "forecast_verification":
            frame = frame.loc[frame.pm25_observed.notna()]
        preview = frame if file == "stations" else frame.head(8)
        data[source] = dict(table=file, columns=list(frame.columns),
                            rows=json.loads(preview.to_json(orient="values")))
    summaries = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    data["CAMS ADS"] = dict(
        table="Chưa có mẫu dữ liệu", columns=["Kiểm tra", "Kết quả"],
        rows=[["Siêu dữ liệu", summaries["cams"]["process_http"]],
              ["Gửi yêu cầu tải", summaries["cams"]["execution_http"]],
              ["Tháng yêu cầu", "08/2026"]],
    )
    full = pd.read_csv(OUT / "forecast_verification.csv", usecols=[
        "station_id", "valid_time_utc", "lead_time_hours", "pm25_forecast", "pm25_observed",
    ])
    forecasts = {}
    for station, rows in full.groupby("station_id"):
        values = rows.pivot(index="valid_time_utc", columns="lead_time_hours", values="pm25_forecast")
        label = rows.groupby("valid_time_utc").pm25_observed.first()
        values.insert(0, "observed", label.reindex(values.index))
        values = values.round(3).reset_index()
        forecasts[station] = json.loads(values.to_json(orient="values"))
    qc = pd.read_csv(OUT / "quality_report.csv").round(5).to_dict("records")
    bundle = dict(previews=data, forecasts=forecasts, quality=qc, joins=summaries["joins"],
                  core_hours=summaries["core_pm25_hours"], core_expected=summaries["core_pm25_expected"],
                  tables=summaries["tables"], cams=summaries["cams"]["execution_http"])
    payload = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    payload = payload.replace("<", "\\u003c")
    html = (ROOT / "dashboard.template.html").read_text(encoding="utf-8")
    (ROOT / "dashboard.html").write_text(html.replace("<!-- DATA -->", payload), encoding="utf-8")


if __name__ == "__main__":
    main()
