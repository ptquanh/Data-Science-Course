"""Prespecified retrospective calibration benchmark and paired inference."""

import json
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from v1_common import ROOT, WORK, csv_file, json_file, load, metrics, sha256

PROTOCOL = ROOT / "benchmark_protocol.json"
P = json.loads(PROTOCOL.read_text(encoding="utf-8"))
T, I, L = "valid_time_utc", "init_time_utc", "lead_time_hours"
Y = "pm25_observed"
BASE = ["pm25_forecast", L, "hour_sin", "hour_cos", "year_sin", "year_cos"]
AIR = BASE + ["pm_recent", "pm_24h_mean", "pm_age_h", "seasonal"]
MET = AIR + ["past_temperature", "past_relative_humidity", "past_wind_speed",
             "past_wind_sin", "past_wind_cos", "met_age_h"]
FULL = MET + ["past_bias", "past_bias_count"]
METHODS = ["B0", "B1", "B2", "B3", "B4", "M1", "M2", "M3", "E0", "E1", "E2", "E3", "E4"]
KEYS = ["station_id", "forecast_source", I, T, L]


def utc(date):
    return pd.Timestamp(date, tz="UTC")


def asof(keys, history, tolerance=None):
    valid = keys.rename("cutoff").to_frame().assign(position=np.arange(len(keys)))
    result = pd.merge_asof(valid.sort_values("cutoff"), history.sort_values("stamp"),
                           left_on="cutoff", right_on="stamp", tolerance=tolerance)
    assert (result.stamp.isna() | result.stamp.le(result.cutoff)).all()
    result = result.sort_values("position").drop(columns=["position", "cutoff"])
    return result.set_axis(keys.index)


def build_features(verification, obs, weather, delay):
    f = verification.loc[verification.station_id.eq(P["station"])].reset_index(drop=True).copy()
    cutoff = f[I] - pd.Timedelta(hours=delay)
    max_age = pd.Timedelta(hours=P["historical_feature_max_age_hours"])
    core_air = obs.loc[obs.station_id.eq(P["station"]) & obs.variable.eq("pm25") & obs.usable]
    series = core_air.set_index(T).value.sort_index()
    hourly = series.rolling("24h", min_periods=6).mean().rename("pm_24h_mean")
    a = asof(cutoff, pd.concat([series.rename("pm_recent"), hourly], axis=1)
             .rename_axis("stamp").reset_index(), tolerance=max_age)
    f[["pm_recent", "pm_24h_mean"]] = a[["pm_recent", "pm_24h_mean"]]
    f["pm_age_h"] = (f[I] - a.stamp).dt.total_seconds() / 3600
    f["air_feature_time_utc"] = a.stamp
    # Use the most recent same target hour that could have been reported by init.
    days = np.ceil((f[L]+delay)/24).astype(int)
    seasonal_time = f[T] - pd.to_timedelta(days, unit="D")
    f["seasonal"] = series.reindex(seasonal_time).to_numpy()
    f["seasonal_time_utc"] = seasonal_time.where(f.seasonal.notna())

    cols = ["temperature", "relative_humidity", "wind_speed", "wind_direction"]
    met = weather.loc[weather.variable.isin(cols) & weather.usable].pivot(
        index=T, columns="variable", values="value").reindex(columns=cols)
    # A valid weather report requires the three scalar fields. Direction can be absent.
    met = met.dropna(subset=cols[:3]).rename(columns=lambda name: f"past_{name}")
    direction = np.deg2rad(met.pop("past_wind_direction"))
    met["past_wind_sin"], met["past_wind_cos"] = np.sin(direction), np.cos(direction)
    b = asof(cutoff, met.rename_axis("stamp").reset_index(), tolerance=max_age)
    f[list(met.columns)] = b[list(met.columns)]
    f["met_age_h"] = (f[I] - b.stamp).dt.total_seconds() / 3600
    f["met_feature_time_utc"] = b.stamp

    f["past_bias"] = np.nan
    f["past_bias_count"] = np.nan
    f["residual_feature_time_utc"] = pd.Series(pd.NaT, index=f.index, dtype="datetime64[ns, UTC]")
    for lead, sub in f.groupby(L):
        errors = sub.set_index(T).forecast_error.sort_index().dropna()
        roll = errors.rolling(f"{P['rolling_residual_days']}D",
                              min_periods=P["rolling_residual_min_count"])
        stats = pd.DataFrame({"past_bias": roll.mean(), "past_bias_count": roll.count()})
        latest = asof(cutoff.loc[sub.index], stats.rename_axis("stamp").reset_index(), tolerance=max_age)
        f.loc[sub.index, ["past_bias", "past_bias_count"]] = latest[["past_bias", "past_bias_count"]]
        f.loc[sub.index, "residual_feature_time_utc"] = latest.stamp

    local = f[T].dt.tz_convert("Asia/Ho_Chi_Minh")
    hour = local.dt.hour * 2 * np.pi / 24
    year = (local.dt.dayofyear - 1) * 2 * np.pi / 365.25
    f["hour_sin"], f["hour_cos"] = np.sin(hour), np.cos(hour)
    f["year_sin"], f["year_cos"] = np.sin(year), np.cos(year)
    for col in ("air_feature_time_utc", "met_feature_time_utc",
                "seasonal_time_utc", "residual_feature_time_utc"):
        assert (f[col].isna() | f[col].le(cutoff)).all(), col
    return f


def windows():
    validation, test, end = map(utc, (P["validation_start"], P["test_start"], P["end_exclusive"]))
    yield "fixed_validation", "validation", validation, test
    yield "fixed_test", "retrospective_test", test, end
    start_dates = list(map(utc, P["rolling_test_starts"])) + [end]
    for start, stop in zip(start_dates, start_dates[1:]):
        yield "rolling_test", start.strftime("%Y-%m"), start, stop


def fit_predict(f, start, stop, delay):
    boundary = start - pd.Timedelta(hours=P["fit_embargo_hours"])
    train = f.loc[f[T].ge(utc(P["start"])) & f[T].lt(boundary) & f[Y].notna()].copy()
    test = f.loc[f[T].ge(start) & f[T].lt(stop)].copy()
    assert set(train[T]).isdisjoint(test[T])
    assert (train[T] + pd.Timedelta(hours=delay)).max() <= test[I].min()
    residual = train[Y] - train.pm25_forecast
    bias = train.groupby(L).forecast_error.mean()
    yhat = test.pm25_forecast
    results = test[KEYS + [Y, "air_feature_time_utc", "seasonal_time_utc",
                          "met_feature_time_utc", "residual_feature_time_utc"]].copy()
    for name, output in {
        "B0": yhat, "B1": test.pm_recent, "B2": test.seasonal,
        "B3": yhat - test[L].map(bias), "B4": yhat - test.past_bias, "E0": yhat,
    }.items():
        results[name] = output.clip(lower=0)

    def ridge():
        return make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                             StandardScaler(), Ridge(alpha=P["ridge_alpha"]))

    models = {
        "E1": (ridge(), BASE), "E2": (ridge(), AIR), "E3": (ridge(), MET),
        "E4": (ridge(), FULL),
        "M2": (make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                             RandomForestRegressor(**P["random_forest"])), FULL),
        "M3": (make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                             GradientBoostingRegressor(**P["gradient_boosting"])), FULL),
    }
    full_support = {"E2": ["pm_recent"], "E3": ["pm_recent", "past_temperature"],
                    "E4": ["pm_recent", "past_temperature", "past_bias"]}
    full_support.update({"M2": full_support["E4"], "M3": full_support["E4"]})
    for name, (model, columns) in models.items():
        model.fit(train[columns], residual)
        supported = test[full_support.get(name, [])].notna().all(axis=1)
        results[name] = (yhat + model.predict(test[columns])).clip(lower=0).where(supported)
    results["M1"] = results["E4"]
    paired = results[METHODS+[Y]].notna().all(axis=1)
    n = paired.groupby(results[T]).transform("sum")
    results["common_support"] = paired & n.eq(5)
    return results, boundary, train


def split_table(f):
    rows = []
    for design, fold, start, stop in windows():
        training_end = start - pd.Timedelta(hours=P["fit_embargo_hours"])
        candidate = f.loc[f[T].between(utc(P["start"]), stop, inclusive="left")]
        data = candidate.groupby(["station_id", T], as_index=False)[Y].first()
        data["partition"] = np.select(
            [data[T].lt(training_end), data[T].lt(start)], ["train", "embargo"], default="evaluation",
        )
        data["label_present"] = data.pop(Y).notna()
        data["design"], data["fold"] = design, fold
        data["evaluation_start_utc"], data["training_end_exclusive_utc"] = start, training_end
        rows.append(data)
    return pd.concat(rows, ignore_index=True)


def compare_scores(data, design, fold, delay):
    rows = []
    for lead, group in [("all", data), *data.groupby(L)]:
        for name in METHODS:
            present = group[Y].notna() & group[name].notna()
            selected = group.loc[group.common_support]
            rows.append(dict(
                design=design, fold=fold, assumed_delay_h=delay, lead_time_hours=lead,
                model=name, available_rows=int(present.sum()), label_rows=int(group[Y].notna().sum()),
                candidate_rows=len(group), scored_rows=len(selected), target_hours=selected[T].nunique(),
                coverage=float(present.sum()/max(1, group[Y].notna().sum())),
                **metrics(selected[Y], selected[name]),
            ))
    return rows


def day_block_ci(frame, a, b, outcome, days_list, reps, seed):
    """Moving-block percentile interval on complete calendar-day clusters."""
    score = frame[a] - frame[b]
    calendar = pd.date_range(frame[T].min().normalize(), frame[T].max().normalize(), freq="D")
    daily = score.groupby(frame[T].dt.normalize()).agg(["sum", "count"]).reindex(calendar).fillna(0)
    sums, counts = daily["sum"].to_numpy(), daily["count"].to_numpy()
    effect = sums.sum()/counts.sum()
    result = []
    for length in days_list:
        if len(calendar) < 2*length:
            continue
        rng = np.random.default_rng(seed)
        starts = rng.integers(0, len(calendar)-length+1, size=(reps, int(np.ceil(len(calendar)/length))))
        rows = (starts[..., None]+np.arange(length)).reshape(reps, -1)[:, :len(calendar)]
        n = counts[rows].sum(axis=1)
        draws = sums[rows].sum(axis=1)[n > 0] / n[n > 0]
        low, high = np.quantile(draws, [0.025, .975])
        result.append(dict(candidate=a, reference=b, effect_metric=outcome, block_days=length,
                           ci_low=low, ci_high=high, effect=effect, rows=len(frame),
                           target_hours=frame[T].nunique(),
                           station_hours=frame[["station_id", T]].drop_duplicates().shape[0],
                           calendar_days=len(calendar), reps=len(draws)))
    return result


def inference(paired, design):
    loss = paired.assign(**{m: paired[m].sub(paired[Y]).abs() for m in METHODS})
    rows = []
    comparisons = [(m, "B0") for m in METHODS if m not in ("B0", "E0", "E4")]
    comparisons += [("E2", "E1"), ("E3", "E2"), ("E4", "E3")]
    for a, b in comparisons:
        rows.extend(dict(design=design, **d) for d in day_block_ci(
            loss, a, b, "delta_mae_ug_m3", P["bootstrap_block_days"], P["bootstrap_reps"],
            P["bootstrap_seed"],
        ))
    return rows


def main():
    timer = perf_counter()
    verification, obs, weather = (load(n) for n in (
        "forecast_verification", "air_observations", "weather_observations",
    ))
    stats, predictions, effects, checks = [], [], [], []
    for delay in P["delay_hours"]:
        features = build_features(verification, obs, weather, delay)
        if delay == P["main_delay_hours"]:
            csv_file(split_table(features), WORK / "benchmark_splits.csv")
        rolling = []
        for design, fold, start, stop in windows():
            result, boundary, train = fit_predict(features, start, stop, delay)
            stats.extend(compare_scores(result, design, fold, delay))
            predictions.append(result.assign(design=design, fold=fold, assumed_delay_h=delay))
            checks.append(dict(design=design, fold=fold, assumed_delay_h=delay,
                               training_end_exclusive=boundary.isoformat(), train_rows=len(train),
                               last_training_target=train[T].max().isoformat(),
                               first_eval_init=result[I].min().isoformat(),
                               latest_assumed_train_label=(train[T].max()+pd.Timedelta(hours=delay)).isoformat(),
                               rows=len(result), common=int(result.common_support.sum())))
            if design == "fixed_test" and delay == P["main_delay_hours"]:
                effects.extend(inference(result.loc[result.common_support], design))
            if design == "rolling_test":
                rolling.append(result)
        combined = pd.concat(rolling, ignore_index=True)
        assert not combined.duplicated(KEYS).any()
        stats.extend(compare_scores(combined, "rolling_test", "pooled", delay))
        if delay == P["main_delay_hours"]:
            effects.extend(inference(combined.loc[combined.common_support], "rolling_test"))
        print(f"Benchmarked delay={delay}h in {perf_counter()-timer:.1f}s", flush=True)
    csv_file(pd.DataFrame(stats), WORK / "benchmark_results.csv")
    csv_file(pd.concat(predictions, ignore_index=True), WORK / "benchmark_predictions.csv")
    csv_file(pd.DataFrame(effects), WORK / "benchmark_paired_ci.csv")
    json_file(WORK / "benchmark_acceptance.json", dict(
        elapsed_s=round(perf_counter()-timer, 2), protocol_sha256=sha256(PROTOCOL),
        no_future_inputs_under_assumed_delays=True, target_grouped_splits=True,
        archive_availability_verified=False, splits=checks, unavailable_models=["M4", "E5"],
    ))


if __name__ == "__main__":
    main()
