"""Paths, provenance helpers, and PM2.5 metrics shared by the V1 pipeline."""

from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / "releases" / "v0.1"
RELEASE = ROOT / "releases" / "v1.0"
REVIEW = ROOT / "reports" / "review_v1"
WORK = ROOT / "data" / "v1_work"
RAW = ROOT / "data" / "raw"
OBS_KEYS = ["station_id", "valid_time_utc", "variable"]
FC_KEYS = ["station_id", "forecast_source", "init_time_utc", "lead_time_hours", "variable"]
METRICS = ["mae", "rmse", "medae", "bias", "pearson", "spearman"]


def sha256(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False, default=str),
                    encoding="utf-8")
    temp.replace(path)


def csv_file(data, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(path, index=False, date_format="%Y-%m-%dT%H:%M:%SZ", float_format="%.10g")


def load(name, root=SNAPSHOT / "data"):
    data = pd.read_csv(root / f"{name}.csv", low_memory=False)
    times = ("valid_time_utc", "init_time_utc", "available_at_utc", "collected_at_utc")
    for column in set(times) & set(data):
        data[column] = pd.to_datetime(data[column], utc=True).astype("datetime64[ns, UTC]")
    return data


def metrics(obs, forecast):
    if not len(obs):
        return {m: np.nan for m in METRICS}
    obs, forecast = pd.Series(np.asarray(obs)), pd.Series(np.asarray(forecast))
    error = forecast - obs
    corr = len(obs) >= 3 and obs.nunique() > 1 and forecast.nunique() > 1
    return dict(mae=error.abs().mean(), rmse=(error.pow(2).mean())**0.5,
                medae=error.abs().median(), bias=error.mean(),
                pearson=obs.corr(forecast) if corr else np.nan,
                spearman=obs.rank().corr(forecast.rank()) if corr else np.nan)
