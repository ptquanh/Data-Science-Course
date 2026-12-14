"""Forecast contract and CPU PM2.5 smoke model."""
from datetime import timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from .processing import last_complete
from .release import VIEW, view
from .storage import save, write

VERSION = "lgbm-pm25-hourly-v1"
FEATURES = (
    "pm25", "last_pm25", "input_age_hours", "pm25_lag1", "pm25_lag3", "pm25_lag6",
    "pm25_lag12", "pm25_lag24", "pm25_lag48", "pm25_rolling_mean_24h", "hour_sin", "hour_cos",
)
HORIZONS = tuple(range(1, 25))


def fit(snapshot, model_path, train_end, *, stride=12):
    from lightgbm import LGBMRegressor

    with duckdb.connect() as connection:
        connection.execute("SET TimeZone='UTC'")
        view(connection, Path(snapshot))
        columns = ", ".join(c for c in FEATURES if c not in {"last_pm25", "input_age_hours"})
        frame = connection.execute(
            f"SELECT station_id, datetime_utc, {columns} FROM {VIEW} WHERE datetime_utc < ? ORDER BY station_id, datetime_utc",
            [train_end],
        ).fetchdf()
    groups = frame.groupby("station_id", sort=False)
    frame["last_pm25"] = groups.pm25.ffill(limit=3)
    observed = frame.datetime_utc.where(frame.pm25.notna())
    frame["input_age_hours"] = (frame.datetime_utc - observed.groupby(frame.station_id).ffill(limit=3)).dt.total_seconds()/3600
    origins = frame.index[(groups.cumcount() % stride == 0) & frame.last_pm25.notna()]
    parts = []
    for horizon in HORIZONS:
        target_time = groups.datetime_utc.shift(-horizon)
        target_value = groups.pm25.shift(-horizon)
        valid = target_time.eq(frame.datetime_utc + pd.Timedelta(hours=horizon)) & target_value.notna()
        mask = origins.intersection(frame.index[valid])
        part = frame.loc[mask, list(FEATURES)].copy()
        part["horizon_hours"] = horizon
        part["target"] = target_value.loc[mask]
        parts.append(part)
    train = pd.concat(parts, ignore_index=True)
    if len(train) < 1500:
        raise ValueError("Insufficient real PM2.5 training pairs")
    model = LGBMRegressor(n_estimators=80, num_leaves=15, learning_rate=.07, n_jobs=4, verbosity=-1,
                          random_state=2024)
    model.fit(train[list(FEATURES) + ["horizon_hours"]], train.target)
    write(Path(model_path), model.booster_.model_to_string().encode())
    metadata = dict(version=VERSION, train_end_utc=train_end.isoformat(), pairs=len(train),
                    stations=int(frame.station_id.nunique()), features=list(FEATURES), data="observed PM2.5",
                    weather_compatible=False)
    save(Path(model_path).with_suffix(".json"), metadata)
    return metadata


def forecast(frame, issued, *, model=None, max_age_hours=3, replay=False):
    if frame.empty:
        return {"status": "UNAVAILABLE", "reason": "station is absent"}
    origin = last_complete(issued)
    frame = frame.loc[frame.datetime_utc.le(origin)].sort_values("datetime_utc")
    if frame.empty or any(name not in frame for name in FEATURES if name not in {"last_pm25", "input_age_hours"}):
        return {"status": "UNAVAILABLE", "reason": "station feature schema is incomplete"}
    available = frame.pm25.notna()
    if not replay:
        if "pm25_fetched_at" not in frame:
            return {"status": "UNAVAILABLE", "reason": "PM2.5-specific receipt provenance is missing"}
        available &= frame.pm25_fetched_at.notna() & frame.pm25_fetched_at.le(issued)
    observed = frame.loc[available]
    if observed.empty:
        return {"status": "UNAVAILABLE", "reason": "No received PM2.5 observation"}
    latest = observed.iloc[-1]
    age = (issued - latest.datetime_utc).total_seconds()/3600
    metadata = dict(station_id=latest.station_id, issued_at_utc=issued.isoformat(), origin_utc=origin.isoformat(),
                    newest_pm25_utc=latest.datetime_utc.isoformat(), observation_age_hours=age,
                    mode="historical_replay" if replay else "operational")
    if not replay:
        metadata["newest_pm25_received_utc"] = latest.pm25_fetched_at.isoformat()
    if age > max_age_hours:
        return dict(metadata, status="STALE", reason="Newest received PM2.5 exceeds freshness threshold", predictions=[])
    anchors = frame.loc[frame.datetime_utc.eq(origin)]
    if len(anchors) != 1:
        return dict(metadata, status="UNAVAILABLE", reason="Missing or duplicate origin row", predictions=[])
    anchor = anchors.iloc[0].copy()
    if not replay:
        series = frame.loc[available].set_index("datetime_utc").pm25
        anchor["pm25"] = series.get(origin, np.nan)
        for lag in (1, 3, 6, 12, 24, 48):
            anchor[f"pm25_lag{lag}"] = series.get(origin - timedelta(hours=lag), np.nan)
        history = series.reindex(pd.date_range(origin - timedelta(hours=24), periods=24, freq="h"))
        anchor["pm25_rolling_mean_24h"] = history.mean() if history.notna().all() else np.nan
    anchor["last_pm25"] = latest.pm25
    anchor["input_age_hours"] = (origin - latest.datetime_utc).total_seconds()/3600
    targets = [origin + timedelta(hours=step) for step in HORIZONS]
    if model is None:
        version, values = "persistence-v1", [float(latest.pm25)] * len(targets)
    else:
        from lightgbm import Booster
        model = model if isinstance(model, Booster) else Booster(model_file=str(model))
        names = list(FEATURES) + ["horizon_hours"]
        if model.feature_name() != names:
            raise ValueError("Incompatible forecast features")
        matrix = pd.DataFrame([{**{name: anchor[name] for name in FEATURES}, "horizon_hours": step}
                               for step in HORIZONS], columns=names)
        version, values = VERSION, np.maximum(0, model.predict(matrix, num_threads=4))
    return dict(metadata, status="OK", model_version=version,
                predictions=[dict(target_utc=target.isoformat(), pm25=float(y))
                             for target, y in zip(targets, values) if target > issued])


def station_frame(snapshot, station_id):
    with duckdb.connect() as connection:
        connection.execute("SET TimeZone='UTC'")
        view(connection, Path(snapshot))
        frame = connection.execute(f"SELECT * FROM {VIEW} WHERE station_id=? ORDER BY datetime_utc", [station_id]).fetchdf()
    for column in ("datetime_utc", "aq_fetched_at", "weather_fetched_at", "pm25_fetched_at",
                   "pm25_archive_object_modified_at"):
        if column in frame:
            frame[column] = pd.to_datetime(frame[column], utc=True)
    return frame
