"""Validate the exported benchmark and independently re-sample an extreme GRIB."""

import argparse
import hashlib
import json

import numpy as np
import pandas as pd
import requests

from build import OUT
from noaa import CACHE, POINTS
from sources import LOG, RAW, record


def confirm_extreme(forecast):
    from rasterio.io import MemoryFile

    extreme = forecast.loc[forecast.pm25_forecast.idxmax()]
    key = extreme.source_id.removeprefix("noaa-")
    cache = json.loads((CACHE / key[:6] / f"{key}.json").read_text(encoding="utf-8"))
    file = RAW / "noaa" / f"{key}.grib2"
    if file.exists():
        payload = file.read_bytes()
    else:
        response = requests.get(
            cache["url"], headers={"Range": f"bytes={cache['start_byte']}-{cache['end_byte']}"},
            timeout=(10, 25),
        )
        assert response.status_code == 206
        payload = response.content
    assert hashlib.sha256(payload).hexdigest() == cache["payload_sha256"]
    lat, lon = POINTS[extreme.station_id]
    with MemoryFile(payload) as memory, memory.open() as raster:
        raw = float(next(raster.sample([(lon, lat)]))[0])
        other = float(next(raster.sample([(lon + 0.5, lat)]))[0])
        assert raster.tags(1)["GRIB_ELEMENT"] == "PMTF"
    assert np.isclose(raw, extreme.pm25_forecast, rtol=1e-7)
    file.parent.mkdir(parents=True, exist_ok=True)
    if not file.exists():
        file.write_bytes(payload)
    return dict(station=extreme.station_id, valid=extreme.valid_time_utc, lead=int(extreme.lead_time_hours),
                same_point_pm25=raw, nearby_grid_pm25=other, source_id=extreme.source_id,
                file=str(file.relative_to(RAW.parent.parent)).replace("\\", "/"))


def main(download):
    def read(name):
        return pd.read_csv(OUT / f"{name}.csv", low_memory=False)

    forecast = read("air_forecasts")
    observation = read("air_observations")
    weather = read("weather_observations")
    verified = read("forecast_verification")
    provenance = read("source_manifest")
    stations = read("stations")
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    assert stations.station_id.is_unique and provenance.source_id.is_unique
    assert len(forecast) == len(verified)
    for table in (observation, weather, forecast, verified):
        assert table.station_id.isin(stations.station_id).all()
        assert table.source_id.isin(provenance.source_id).all()
    for key in ("weather_source_id", "observation_source_id"):
        assert verified[key].dropna().isin(provenance.source_id).all()
    key = ["station_id", "valid_time_utc", "variable"]
    assert not observation.duplicated(key).any() and not weather.duplicated(key).any()
    key = ["station_id", "init_time_utc", "lead_time_hours", "forecast_source"]
    assert not forecast.duplicated(key).any()
    assert verified[key].equals(forecast[key])
    assert verified.available_at_utc.isna().all()
    assert pd.to_datetime(forecast.init_time_utc, utc=True).add(pd.to_timedelta(
        forecast.lead_time_hours, unit="h"
    )).eq(pd.to_datetime(forecast.valid_time_utc, utc=True)).all()
    assert not verified.station_id.eq("one_verandah").any()
    assert verified.forecast_error.isna().equals(verified.pm25_observed.isna())
    differences = verified.loc[verified.pm25_observed.notna()]
    assert np.allclose(differences.pm25_forecast - differences.pm25_observed,
                       differences.forecast_error, rtol=0, atol=0.0002)
    assert len(differences) == summary["joins"]["cmt8_all"]["matched_rows"] + summary["joins"]["historical"]["matched_rows"]
    assert summary["joins"]["august"]["fields"] == 620
    result = dict(verified_rows=len(verified), matched_rows=len(differences),
                  unique_keys_and_source_references=True, timestamps_and_leads_verified=True,
                  forecast_announcements_verified=False)
    if download:
        result["extreme_grib_check"] = confirm_extreme(forecast)
    record(LOG / "validation.json", result)
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-extreme-grib", action="store_true")
    main(parser.parse_args().check_extreme_grib)
