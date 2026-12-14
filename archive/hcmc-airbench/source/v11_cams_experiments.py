"""Measure the added value of CAMS on identical V1 train and evaluation support."""

from time import perf_counter

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, rankdata
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import benchmark_v1 as v
from v1_common import csv_file, json_file, load, metrics, sha256
from v11_cams import KEY
from v11_cams_verify import RESULTS
from v11_experiments import rf_fit

CAMS = "cams_pm25_ug_m3"
MODELS = ("B0", "B2", "B_CAMS", "M2_pair", "M4", "E4_pair", "E5")
CONTROLS = ("pm_recent", "past_temperature", "past_bias")
FEATURE_TIMES = ("air_feature_time_utc", "seasonal_time_utc",
                 "met_feature_time_utc", "residual_feature_time_utc")
GROUPS = ("design", "fold", "assumed_delay_h")


def fit_pair(train, frame, method, features):
    if method == "rf":
        model = rf_fit(train, features)
    else:
        model = make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                              StandardScaler(), Ridge(alpha=v.P["ridge_alpha"]))
        model.fit(train[features], train[v.Y]-train.pm25_forecast)
    pred = np.clip(frame.pm25_forecast.to_numpy()+model.predict(frame[features]), 0, None)
    return pd.Series(pred, index=frame.index)


def predictions(frame, delay, design, fold, start, stop):
    cutoff = start-pd.Timedelta(hours=v.P["fit_embargo_hours"])
    fit = frame.loc[frame[v.T].ge(v.utc(v.P["start"])) & frame[v.T].lt(cutoff)
                    & frame[v.Y].notna() & frame[CAMS].notna()]
    test = frame.loc[frame[v.T].between(start, stop, inclusive="left")].copy()
    if fit.empty or test.empty:
        raise ValueError(f"{fold} lacks overlapping training or evaluation forecasts")
    assert set(fit[v.T]).isdisjoint(test[v.T])
    assert fit[v.T].max()+pd.Timedelta(hours=delay) <= test[v.I].min()
    output = test[KEY + [v.Y, *FEATURE_TIMES]].copy()
    output["feature_cutoff_utc"] = test[v.I]-pd.Timedelta(hours=delay)
    assert all((output[name].isna() | output[name].le(output.feature_cutoff_utc)).all()
               for name in FEATURE_TIMES)
    output["training_end_exclusive_utc"] = cutoff
    output["B0"], output["B2"], output["B_CAMS"] = test.pm25_forecast, test.seasonal, test[CAMS]
    base_support = test[list(CONTROLS)].notna().all(axis=1)
    extended_support = base_support & test[CAMS].notna()
    for algo, baseline, full in (("rf", "M2_pair", "M4"), ("ridge", "E4_pair", "E5")):
        output[baseline] = fit_pair(fit, test, algo, v.FULL).where(base_support)
        output[full] = fit_pair(fit, test, algo, [*v.FULL, CAMS]).where(extended_support)
    eligible = output[[v.Y, *MODELS]].notna().all(axis=1)
    output["common_support"] = eligible & eligible.groupby(output[v.T]).transform("sum").eq(5)
    output["design"], output["fold"], output["assumed_delay_h"] = design, fold, delay
    return output, dict(design=design, fold=fold, delay_hours=delay, train_rows=len(fit),
                        training_end_exclusive=cutoff.isoformat(), eval_label_rows=int(test[v.Y].notna().sum()),
                        scored_rows=int(output.common_support.sum()))


def performance(pred):
    groups = pd.concat([pred, pred.loc[pred.design.eq("rolling_test")].assign(fold="pooled")])
    results, intervals = [], []
    for (design, fold, delay), frame in groups.groupby(list(GROUPS)):
        for lead, scope in [("all", frame), *frame.groupby(v.L)]:
            shared = scope.loc[scope.common_support]
            for name in MODELS:
                labels = scope[v.Y].notna()
                available = int((labels & scope[name].notna()).sum())
                results.append(dict(
                    design=design, fold=fold, assumed_delay_h=delay, lead_time_hours=lead, model=name,
                    label_rows=int(labels.sum()), candidate_rows=len(scope), available_rows=available,
                    coverage=available/max(1, labels.sum()), scored_rows=len(shared),
                    target_hours=shared[v.T].nunique(), **metrics(shared[v.Y], shared[name]),
                ))
            if shared.empty or fold not in ("retrospective_test", "pooled"):
                continue
            errors = shared.assign(**{name: (shared[name]-shared[v.Y]).abs() for name in MODELS})
            for new, comparator in (("M4", "M2_pair"), ("E5", "E4_pair"), ("M4", "B_CAMS"),
                                    ("M4", "B2"), ("B_CAMS", "B0")):
                diffs = v.day_block_ci(errors, new, comparator, "delta_mae_ug_m3",
                                       v.P["bootstrap_block_days"], v.P["bootstrap_reps"],
                                       v.P["bootstrap_seed"])
                intervals.extend(dict(design=design, fold=fold, assumed_delay_h=delay,
                                      lead_time_hours=lead, **row) for row in diffs)
    return pd.DataFrame(results), pd.DataFrame(intervals)


def audit(csv, results, intervals):
    """Read the round-trip CSV independently and verify support, scores and intervals."""
    predictions_csv = pd.read_csv(csv, float_precision="round_trip")
    time_fields = (v.I, v.T, "feature_cutoff_utc", "training_end_exclusive_utc", *FEATURE_TIMES)
    for name in time_fields:
        predictions_csv[name] = pd.to_datetime(predictions_csv[name], utc=True)
    assert not predictions_csv.duplicated([*GROUPS, *KEY]).any()
    assert all((predictions_csv[name].isna() | predictions_csv[name].le(
        predictions_csv.feature_cutoff_utc)).all() for name in FEATURE_TIMES)
    assert (predictions_csv[v.I]+pd.to_timedelta(predictions_csv[v.L], unit="h")).eq(predictions_csv[v.T]).all()
    assert (predictions_csv[v.I]-pd.to_timedelta(
        predictions_csv.assumed_delay_h, unit="h")).eq(predictions_csv.feature_cutoff_utc).all()
    present = predictions_csv[[v.Y, *MODELS]].notna().all(axis=1)
    expected = present & present.groupby([predictions_csv[k] for k in (*GROUPS, v.T)]).transform("sum").eq(5)
    assert expected.equals(predictions_csv.common_support)
    pooled = predictions_csv.loc[predictions_csv.design.eq("rolling_test")].assign(fold="pooled")
    evaluation = pd.concat([predictions_csv, pooled])
    groups = dict(tuple(evaluation.groupby(list(GROUPS))))

    def scope(row):
        frame = groups[row.design, row.fold, row.assumed_delay_h]
        if row.lead_time_hours != "all":
            frame = frame.loc[frame[v.L].eq(int(row.lead_time_hours))]
        return frame

    for row in results.itertuples(index=False):
        frame = scope(row)
        labels = frame[v.Y].notna()
        available = int((labels & frame[row.model].notna()).sum())
        matched = frame.loc[frame.common_support]
        assert (len(matched), matched[v.T].nunique(), int(labels.sum()), len(frame), available) == (
            row.scored_rows, row.target_hours, row.label_rows, row.candidate_rows, row.available_rows)
        assert np.isclose(available/max(1, labels.sum()), row.coverage)
        if matched.empty:
            assert np.isnan(row.mae)
            continue
        obs, fc = matched[[v.Y, row.model]].to_numpy().T
        error = fc-obs
        expected_metrics = [np.abs(error).mean(), np.sqrt((error**2).mean()), np.median(abs(error)), error.mean()]
        if len(obs) >= 3 and np.ptp(obs) and np.ptp(fc):
            expected_metrics += [pearsonr(obs, fc).statistic, pearsonr(rankdata(obs), rankdata(fc)).statistic]
        else:
            expected_metrics += [np.nan, np.nan]
        assert np.allclose(expected_metrics, [row.mae, row.rmse, row.medae, row.bias, row.pearson, row.spearman],
                           atol=1e-8, rtol=0, equal_nan=True)
    for row in intervals.itertuples(index=False):
        common = scope(row).loc[lambda df: df.common_support]
        delta = (common[row.candidate]-common[v.Y]).abs()-(common[row.reference]-common[v.Y]).abs()
        day = common[v.T].dt.floor("D")
        offset = (day-day.min()).dt.days.to_numpy()
        calendar = int(offset.max())+1
        sums = np.bincount(offset, weights=delta, minlength=calendar)
        n = np.bincount(offset, minlength=calendar)
        block = row.block_days
        rng = np.random.default_rng(v.P["bootstrap_seed"])
        start = rng.integers(0, calendar-block+1, size=(v.P["bootstrap_reps"], int(np.ceil(calendar/block))))
        idx = np.column_stack([start[:, col]+i for col in range(start.shape[1]) for i in range(block)])[:, :calendar]
        counts = n[idx].sum(axis=1)
        effects = sums[idx].sum(axis=1)[counts > 0]/counts[counts > 0]
        assert len(common) == row.rows and common[v.T].nunique() == row.target_hours
        assert np.allclose([delta.mean(), *np.percentile(effects, [2.5, 97.5])],
                           [row.effect, row.ci_low, row.ci_high], atol=1e-8, rtol=0)
    return dict(prediction_rows=len(predictions_csv), reproduced_metric_rows=len(results),
                reproduced_bootstrap_rows=len(intervals), cutoffs_verified=True)


def main():
    started = perf_counter()
    pairs = pd.read_parquet(RESULTS / "cams_noaa_verification.parquet")
    v1 = load("forecast_verification")
    obs, weather = load("air_observations"), load("weather_observations")
    common = pairs.loc[pairs.station_id.eq("cmt8"), KEY+[CAMS]]
    output, splits = [], []
    for delay in v.P["delay_hours"]:
        design_matrix = v.build_features(v1, obs, weather, delay)
        feature = design_matrix.merge(common, on=KEY, how="inner", validate="one_to_one")
        assert len(feature) == len(common)
        for design, fold, start, stop in v.windows():
            pred, split = predictions(feature, delay, design, fold, start, stop)
            output.append(pred)
            splits.append(split)
        print(f"Completed CAMS ablation with {delay} h observation delay", flush=True)
    predictions_df = pd.concat(output, ignore_index=True)
    results, intervals = performance(predictions_df)
    csv = RESULTS / "cams_benchmark_predictions.csv"
    predictions_df.to_csv(csv, index=False, date_format="%Y-%m-%dT%H:%M:%SZ", float_format="%.17g")
    csv_file(results, RESULTS / "cams_benchmark_results.csv")
    csv_file(intervals, RESULTS / "cams_benchmark_paired_ci.csv")
    csv_file(pd.DataFrame(splits), RESULTS / "cams_benchmark_splits.csv")
    record = audit(csv, results, intervals)
    record.update(fit_comparators_on_same_cams_rows=True, v1_protocol_sha256=sha256(v.PROTOCOL),
                  elapsed_s=round(perf_counter()-started, 2))
    json_file(RESULTS / "cams_benchmark_audit.json", record)
    print(record, flush=True)


if __name__ == "__main__":
    main()
