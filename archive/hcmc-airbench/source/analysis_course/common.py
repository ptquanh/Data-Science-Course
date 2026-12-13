"""Read frozen Course Release tables and write separate analysis artifacts."""
import hashlib
import json
import os
from pathlib import Path

import pandas as pd
ROOT = Path(__file__).resolve().parents[1]

RELEASE = Path(os.environ.get("AIRBENCH_RELEASE", ROOT / "releases" / "course-2026")).resolve()
OUT = Path(os.environ.get("AIRBENCH_ANALYSIS", ROOT / "reports" / "course_analysis")).resolve()
LOCK = ROOT / "benchmark_protocol.json"
TIME = "valid_time_utc"
INIT = "init_time_utc"
LEAD = "lead_time_hours"
STATION = "station_id"
LABEL = "pm25_observed"
VALUE = "pm25_forecast"
SOURCE = "forecast_source"
KEY = [STATION, "variable", INIT, TIME, LEAD]
UTC = "datetime64[ns, UTC]"

if OUT.is_relative_to(RELEASE):
    raise ValueError("Analysis output must be outside the frozen release")


def read(name, columns=None):
    df = pd.read_parquet(RELEASE / "parquet" / (name + ".parquet"), columns=columns)
    for key in (TIME, INIT):
        if key in df:
            df[key] = pd.to_datetime(df[key], utc=True).astype(UTC)
    return df


def output(name, frame):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, float_format="%.12g", date_format="%Y-%m-%dT%H:%M:%SZ")
    return path


def save(name, data):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def reference():
    """Return only frozen, usable station PM2.5 reference labels."""
    cols = [STATION, TIME, "variable", "value", "source", "usable", "units", "source_id"]
    obs = read("air_observations", cols)
    selected = ((obs[STATION].eq("cmt8") & obs.source.eq("OpenAQ"))
                | (obs[STATION].str.startswith("healthyair_") & obs.source.eq("HealthyAir")))
    labels = obs.loc[selected & obs.variable.eq("pm25") & obs.usable & obs.value.notna()].copy()
    assert labels.units.eq("µg/m³").all() and labels.value.ge(0).all()
    assert not labels.duplicated([STATION, TIME]).any()
    return labels.rename(columns={"value": LABEL})


def native():
    cols = KEY + [SOURCE, VALUE, "units", "asset_id", "message_sha256"]
    forecasts = read("native_forecasts", cols)
    assert not forecasts.duplicated(KEY + [SOURCE]).any()
    assert forecasts.units.eq("µg/m³").all()
    assert forecasts[TIME].eq(forecasts[INIT] + pd.to_timedelta(forecasts[LEAD], unit="h")).all()
    labels = reference().loc[:, [STATION, TIME, LABEL]]
    return forecasts.merge(labels, on=[STATION, TIME], how="left", validate="many_to_one")


def wide_native(frame):
    left = frame.loc[frame[SOURCE].eq("NOAA"), KEY + [VALUE, LABEL]].rename(columns={VALUE: "NOAA"})
    right = frame.loc[frame[SOURCE].eq("CAMS"), KEY + [VALUE]].rename(columns={VALUE: "CAMS"})
    return left.merge(right, on=KEY, validate="one_to_one")


def cohort(df):
    return df[STATION].eq("cmt8").map({True: "CMT8", False: "HealthyAir"})
