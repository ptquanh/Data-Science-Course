"""Run paired retrospective +24h diagnostics for the nine-station pilot."""
import argparse
from pathlib import Path

import duckdb
from lightgbm import LGBMRegressor
import numpy as np
import pandas as pd

from globalairbench.openaq import timestamp
from globalairbench.processing import WEATHER
from globalairbench.release import VIEW, view
from globalairbench.stations import POLLUTANTS
from globalairbench.storage import save

PM25 = ["pm25", "pm25_lag1", "pm25_lag3", "pm25_lag6", "pm25_lag12", "pm25_lag24", "pm25_lag48",
        "pm25_rolling_mean_24h", "hour_sin", "hour_cos"]


def data(snapshot, train_end, test_start):
    with duckdb.connect() as con:
        con.execute("SET TimeZone='UTC'")
        view(con, snapshot)
        frame = con.execute(f"SELECT * FROM {VIEW} ORDER BY station_id, datetime_utc").fetchdf()
    groups = frame.groupby("station_id", sort=False)
    target_hour = groups.datetime_utc.shift(-24)
    frame["target"] = groups.pm25.shift(-24)
    extra = []
    for pollutant in POLLUTANTS[1:]:
        for lag in (1, 6):
            name = f"{pollutant}_lag{lag}"
            frame[name] = groups[pollutant].shift(lag)
            extra.append(name)
    valid = frame.pm25.notna() & frame.target.notna() & target_hour.eq(frame.datetime_utc + pd.Timedelta(hours=24))
    train = frame.loc[valid & target_hour.lt(train_end)]
    test = frame.loc[valid & frame.datetime_utc.ge(test_start)]
    sites = set(train.groupby("station_id").size().loc[lambda count: count >= 500].index)
    return train.loc[train.station_id.isin(sites)], test.loc[test.station_id.isin(sites)], extra


def predict(train, test, cols, local):
    result = pd.Series(np.nan, index=test.index)
    for station_id, training in (train.groupby("station_id") if local else [("pooled", train)]):
        rows = test.loc[test.station_id.eq(station_id)] if local else test
        if rows.empty:
            continue
        model = LGBMRegressor(n_estimators=50, num_leaves=15, learning_rate=.07, n_jobs=3,
                              verbosity=-1, random_state=2024)
        model.fit(training[cols], training.target)
        result.loc[rows.index] = np.maximum(0, model.predict(rows[cols]))
    if result.isna().any():
        raise ValueError("Predictions do not share the common reference labels")
    return result


def score(predictions, test):
    error = np.asarray(predictions) - test.target.to_numpy()
    station = pd.Series(abs(error), index=test.index).groupby(test.station_id).mean()
    return dict(mae=round(float(abs(error).mean()), 4), rmse=round(float(np.sqrt(np.mean(error ** 2))), 4),
                mean_bias=round(float(error.mean()), 4), macro_station_mae=round(float(station.mean()), 4))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--train-end", type=timestamp, default="2026-01-01T00:00:00Z")
    parser.add_argument("--test-start", type=timestamp, default="2026-07-01T00:00:00Z")
    args = parser.parse_args()
    train, test, extra = data(args.snapshot, args.train_end, args.test_start)
    if train.empty or test.empty:
        raise ValueError("Insufficient paired training or test labels")
    scores = {"E0_persistence": score(test.pm25, test)}
    for setting, cols in (("E1_PM25", PM25), ("E2_AQ", PM25 + extra), ("E3_AQ_ERA5", PM25 + extra + WEATHER)):
        for local in [True, False]:
            mode = "local" if local else "global"
            scores[f"{setting}_{mode}"] = score(predict(train, test, cols, local), test)
    save(args.output, dict(horizon=24, train_labels=len(train), test_labels=len(test),
                           test_stations=int(test.station_id.nunique()), scores=scores,
                           scope="retrospective paired labels; unknown historical as-of availability"))


if __name__ == "__main__":
    main()
