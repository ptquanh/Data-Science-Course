"""Probe ADS or retrieve and score its August 2026 CAMS pilot after authorization."""

import argparse
import hashlib
import math
from datetime import datetime, timezone

import pandas as pd
import requests

from cams_config import ads_credentials
from noaa import POINTS
from sources import ADS_DATASET, ADS_PROCESS, ADS_REQUEST
from v1_common import ROOT, csv_file, json_file, load, metrics, sha256

OUT = ROOT / "data" / "v11_work" / "cams"
KEY = ["station_id", "init_time_utc", "valid_time_utc", "lead_time_hours"]


def date_time(day, hour_minute):
    return pd.Timestamp(datetime.strptime(f"{day:08d}{hour_minute:04d}", "%Y%m%d%H%M"),
                        tz="UTC")


def decode(file, stations=("cmt8",), *, provenance=False):
    import eccodes as ec

    fields = []
    with file.open("rb") as handle:
        while message := ec.codes_grib_new_from_file(handle):
            try:
                g = lambda key: ec.codes_get(message, key)
                assert g("paramId") == 210073 and g("shortName") == "pm2p5"
                unit = str(g("units")).replace(" ", "").replace("**", "").replace("^", "")
                assert unit == "kgm-3"
                level = g("typeOfLevel")
                assert level == "surface" or (level == "heightAboveGround" and g("level") == 0)
                init = date_time(g("dataDate"), g("dataTime"))
                valid = date_time(g("validityDate"), g("validityTime"))
                lead = (valid-init).total_seconds()/3600
                assert g("stepType") == "instant" and lead in (12, 24, 36, 48, 72)
                assert g("stepUnits") in (1, "h") and int(g("endStep")) == lead
                assert init.hour in (0, 12) and init.minute == valid.minute == 0
                shared = dict(init_time_utc=init, valid_time_utc=valid, lead_time_hours=int(lead),
                              native_units=g("units"), grid_type=g("gridType"))
                if provenance:
                    shared.update(
                        cams_source_file=file.name,
                        cams_message_offset=ec.codes_get_message_offset(message),
                        cams_message_size=ec.codes_get_message_size(message),
                        cams_message_sha256=hashlib.sha256(ec.codes_get_message(message)).hexdigest(),
                    )
                for station in stations:
                    point = ec.codes_grib_find_nearest(message, *POINTS[station])[0]
                    native = float(point.value)
                    assert math.isfinite(native) and 0 <= native < 0.01 and point.distance < 70
                    fields.append(dict(
                        station_id=station, cams_pm25_ug_m3=native * 1e9,
                        cams_grid_latitude=point.lat, cams_grid_longitude=point.lon,
                        distance_km=point.distance, **shared,
                    ))
            finally:
                ec.codes_release(message)
    if not fields:
        raise ValueError("No PM2.5 messages decoded")
    data = pd.DataFrame(fields)
    assert not data.duplicated(KEY).any()
    return data


def assess(grib):
    data = decode(grib)
    noaa = load("forecast_verification")
    subset = noaa.loc[(noaa.station_id == "cmt8") & noaa.init_time_utc.dt.hour.isin([0, 12])
                      & noaa.valid_time_utc.dt.strftime("%Y-%m").eq("2026-08")]
    paired = subset[KEY + ["pm25_observed", "pm25_forecast"]].merge(data, on=KEY, how="left",
                                                                    validate="one_to_one")
    assert len(paired) == len(subset)
    matched = paired.dropna(subset=["pm25_observed", "cams_pm25_ug_m3"])
    csv_file(paired, OUT / "cams_noaa_pilot_predictions.csv")
    rows = []
    for lead, df in [("all", matched), *matched.groupby("lead_time_hours")]:
        for tag, col in (("NOAA", "pm25_forecast"), ("CAMS", "cams_pm25_ug_m3")):
            rows.append(dict(source=tag, lead=lead, n=len(df), unique_hours=df.valid_time_utc.nunique(),
                             **metrics(df.pm25_observed, df[col])))
    csv_file(pd.DataFrame(rows), OUT / "cams_noaa_pilot_metrics.csv")
    return dict(decoded_fields=len(data), compatible_forecast_keys=len(paired),
                matched_forecast_keys=len(matched), distinct_labeled_hours=matched.valid_time_utc.nunique(),
                grib_sha256=sha256(grib))


def main(authorized):
    credentials = ads_credentials()
    if authorized and not credentials:
        raise SystemExit("No ADS token found. Set CDSAPI_KEY in the HCMC-AirBench .env file.")
    metadata = requests.get(ADS_PROCESS, timeout=15)
    result = dict(checked_at_utc=datetime.now(timezone.utc).isoformat(), metadata_http=metadata.status_code,
                  credentials_configured=credentials is not None, request=ADS_REQUEST,
                  auth_required=True, pilot_verified=False)
    if not credentials:
        reply = requests.post(ADS_PROCESS + "/execution", json={"inputs": ADS_REQUEST}, timeout=15)
        result.update(execution_http=reply.status_code, detail=reply.json().get("detail"))
    elif authorized:
        import cdsapi

        OUT.mkdir(parents=True, exist_ok=True)
        final = OUT / "august_2026.grib"
        if not final.exists():
            partial = final.with_suffix(".partial")
            cdsapi.Client(**credentials).retrieve(ADS_DATASET, ADS_REQUEST, str(partial))
            # Validate before replacing checkpoint.
            decode(partial)
            partial.replace(final)
        result.update(**assess(final), pilot_verified=True)
    json_file(OUT / "status.json", result)
    print({k: v for k, v in result.items() if k != "request"}, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Retrieve and verify the pilot if ADS is configured")
    main(parser.parse_args().download)
