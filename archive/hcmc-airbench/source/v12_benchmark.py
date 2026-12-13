"""Add the time-only RF to the unchanged V1.1 retrospective prediction exports."""

from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, rankdata

import benchmark_v1 as v
from v1_common import json_file, load, metrics, sha256
from v11_experiments import TRAIN_ARCHIVES, rf_fit
from v12_release import V11, V11_SHA, WORK, read_csv, v11_csv, write_csv

TIME_ONLY = "RF_TIME_ONLY"
TIME_FEATURES = ["hour_sin", "hour_cos", "year_sin", "year_cos"]
SUITES = {"V1.1_CORE": "", "V1.1_CAMS": "evidence/cams_"}
GROUPS = ["design", "fold", "assumed_delay_h"]
KEY = ["station_id", v.I, v.T, v.L] + GROUPS
FEATURE_TIMES = ["air_feature_time_utc", "seasonal_time_utc", "met_feature_time_utc", "residual_feature_time_utc"]
REFERENCES = ["B2", "RF_NO_GRID", "RF_TIME_NOAA", "M2"]


def time_only(existing):
    snapshots = [load(name) for name in TRAIN_ARCHIVES]
    predictions, splits = [], []
    for delay in v.P["delay_hours"]:
        features = v.build_features(*snapshots, delay)
        for design, fold, start, stop in v.windows():
            boundary = start - pd.Timedelta(hours=v.P["fit_embargo_hours"])
            train = features.loc[features[v.T].ge(v.utc(v.P["start"])) & features[v.T].lt(boundary)
                                 & features[v.Y].notna()]
            test = features.loc[features[v.T].between(start, stop, inclusive="left")]
            assert not train.empty and not test.empty and train[v.T].max() + pd.Timedelta(hours=delay) <= test[v.I].min()
            model = rf_fit(train, TIME_FEATURES, direct=True)
            estimate = model.predict(test[TIME_FEATURES]).clip(min=0)
            part = test[["station_id", v.I, v.T, v.L, v.Y]].assign(
                design=design, fold=fold, assumed_delay_h=delay, RF_TIME_ONLY=estimate,
                rf_time_only_calendar_known_at_utc=test[v.I], rf_time_only_training_max_target_utc=train[v.T].max(),
                rf_time_only_training_end_exclusive_utc=boundary,
            )
            assert part.groupby(v.T)[TIME_ONLY].agg(lambda f: f.max()-f.min()).lt(1e-10).all()
            predictions.append(part)
            splits.append(dict(design=design, fold=fold, assumed_delay_h=delay,
                               training_rows=len(train), distinct_training_targets=train[v.T].nunique(),
                               max_train_target=train[v.T].max(), training_end_exclusive=boundary,
                               eval_rows=len(test)))
        print(f"RF_TIME_ONLY fitted with {delay} h protocol delay", flush=True)
    add = pd.concat(predictions, ignore_index=True)
    for col in (v.I, v.T):
        existing[col] = pd.to_datetime(existing[col], utc=True).astype(add[col].dtype)
    merged = existing.merge(add, on=KEY, how="left", suffixes=("", "_rf_time"), validate="one_to_one")
    assert len(merged) == len(existing) == len(add) and merged[TIME_ONLY].notna().all()
    np.testing.assert_array_equal(merged[v.Y], merged[v.Y + "_rf_time"])
    assert pd.to_datetime(merged.training_end_exclusive_utc, utc=True).eq(merged.rf_time_only_training_end_exclusive_utc).all()
    return merged.drop(columns=[v.Y + "_rf_time"]), pd.DataFrame(splits)


def groups(frame):
    scored = pd.concat([frame, frame.loc[frame.design.eq("rolling_test")].assign(fold="pooled")], ignore_index=True)
    for (design, fold, delay), part in scored.groupby(GROUPS):
        for lead, section in [("all", part), *part.groupby(v.L)]:
            yield (design, fold, delay, str(lead)), section


def score(frame):
    results, effects = [], []
    for key, part in groups(frame):
        design, fold, delay, lead = key
        core = part.loc[part.common_support]
        labels = int(part[v.Y].notna().sum())
        results.append(dict(design=design, fold=fold, assumed_delay_h=delay, lead_time_hours=lead, model=TIME_ONLY,
                            available_rows=labels, label_rows=labels, candidate_rows=len(part), scored_rows=len(core),
                            target_hours=core[v.T].nunique(), coverage=labels / max(1, labels), **metrics(core[v.Y], core[TIME_ONLY])))
        if fold not in ("retrospective_test", "pooled") or core.empty:
            continue
        losses = core.assign(**{method: (core[method] - core[v.Y]).abs() for method in [TIME_ONLY, *REFERENCES]})
        for ref in REFERENCES:
            for estimate in v.day_block_ci(losses, TIME_ONLY, ref, "delta_mae_ug_m3", v.P["bootstrap_block_days"],
                                           v.P["bootstrap_reps"], v.P["bootstrap_seed"]):
                effects.append(dict(design=design, fold=fold, assumed_delay_h=delay, lead_time_hours=lead, **estimate))
    return pd.DataFrame(results), pd.DataFrame(effects)


def audit():
    pred = read_csv(WORK / "benchmark_predictions.csv")
    result = read_csv(WORK / "benchmark_results.csv")
    ci = read_csv(WORK / "benchmark_paired_ci.csv")
    times = [v.I, v.T, "feature_cutoff_utc", "training_end_exclusive_utc", *FEATURE_TIMES,
             "rf_time_only_calendar_known_at_utc", "rf_time_only_training_max_target_utc",
             "rf_time_only_training_end_exclusive_utc"]
    for col in times:
        pred[col] = pd.to_datetime(pred[col], utc=True)
    assert not pred.duplicated(["benchmark_suite", *KEY]).any()
    assert (pred[v.I] + pd.to_timedelta(pred[v.L], unit="h")).eq(pred[v.T]).all()
    assert (pred[v.I] - pd.to_timedelta(pred.assumed_delay_h, unit="h")).eq(pred.feature_cutoff_utc).all()
    assert all((pred[f].isna() | pred[f].le(pred.feature_cutoff_utc)).all() for f in FEATURE_TIMES)
    core = pred.loc[pred.benchmark_suite.eq("V1.1_CORE")]
    assert core.rf_time_only_calendar_known_at_utc.eq(core[v.I]).all()
    assert core.rf_time_only_training_max_target_utc.lt(core.training_end_exclusive_utc).all()
    assert (core.rf_time_only_training_max_target_utc + pd.to_timedelta(core.assumed_delay_h, unit="h")).le(core[v.I]).all()
    grouped = {(suite, *key): scope for suite, frame in pred.groupby("benchmark_suite") for key, scope in groups(frame)}

    def scope(row):
        return grouped[(row.benchmark_suite, row.design, row.fold, row.assumed_delay_h, str(row.lead_time_hours))]

    for row in result.itertuples(index=False):
        frame = scope(row)
        obs = frame.loc[frame.common_support, v.Y]
        fc = frame.loc[frame.common_support, row.model]
        error = fc - obs
        mask = frame[v.Y].notna()
        avail = int((mask & frame[row.model].notna()).sum())
        assert (len(obs), int(mask.sum()), avail, len(frame), frame.loc[frame.common_support, v.T].nunique()) == (
            row.scored_rows, row.label_rows, row.available_rows, row.candidate_rows, row.target_hours)
        assert np.isclose(avail / max(1, mask.sum()), row.coverage, atol=1e-9)
        if not len(obs):
            assert pd.isna(row.mae) and pd.isna(row.rmse)
            continue
        corr = len(obs) >= 3 and obs.nunique() > 1 and fc.nunique() > 1
        expected = [abs(error).mean(), (error.pow(2).mean())**.5, abs(error).median(), error.mean(),
                    pearsonr(obs, fc).statistic if corr else np.nan,
                    pearsonr(rankdata(obs), rankdata(fc)).statistic if corr else np.nan]
        np.testing.assert_allclose(expected, [row.mae, row.rmse, row.medae, row.bias, row.pearson, row.spearman],
                                   rtol=2e-9, atol=2e-8, equal_nan=True)
    for row in ci.itertuples(index=False):
        frame = scope(row).loc[lambda f: f.common_support]
        delta = abs(frame[row.candidate]-frame[v.Y]) - abs(frame[row.reference]-frame[v.Y])
        days = frame[v.T].dt.floor("D")
        offset = (days-days.min()).dt.days
        calendar = int(offset.max()) + 1
        block = row.block_days
        rng = np.random.default_rng(v.P["bootstrap_seed"])
        starts = rng.integers(0, calendar-block+1, size=(v.P["bootstrap_reps"], int(np.ceil(calendar/block))))
        idx = (starts[:, :, None] + np.arange(block)).reshape(row.reps, -1)[:, :calendar]
        weights = np.bincount(offset, minlength=calendar)[idx].sum(axis=1)
        sums = np.bincount(offset, weights=delta, minlength=calendar)[idx].sum(axis=1)
        low, high = np.percentile(sums[weights > 0]/weights[weights > 0], [2.5, 97.5])
        assert len(frame) == row.rows and frame[v.T].nunique() == row.target_hours
        assert int((weights > 0).sum()) == row.reps
        np.testing.assert_allclose([delta.mean(), low, high], [row.effect, row.ci_low, row.ci_high],
                                   rtol=2e-9, atol=2e-8)
    return dict(prediction_rows=len(pred), metric_rows=len(result), independently_recomputed_ci_rows=len(ci),
                v1_protocol_sha256=sha256(v.PROTOCOL), rf_parameters=v.P["random_forest"], features=TIME_FEATURES,
                input_snapshot_train_hashes={name: sha256(v.ROOT / "releases" / "v0.1" / "data" / f"{name}.csv")
                                             for name in TRAIN_ARCHIVES},
                prospective_model_added=False, timestamps_verified=True)


def main():
    assert sha256(V11) == V11_SHA
    with ZipFile(V11) as archive:
        exports = {suite: {name: v11_csv(archive, prefix + name + ".csv")
                   for name in ("benchmark_predictions", "benchmark_results", "benchmark_paired_ci")}
                   for suite, prefix in SUITES.items()}
        for name in ("cams_noaa_metrics.csv", "cams_noaa_paired_ci.csv", "healthyair_sensitivity.csv",
                     "cams_source_manifest.csv"):
            WORK.mkdir(parents=True, exist_ok=True)
            (WORK / name).write_bytes(archive.read("review_v1_1_cams/evidence/" + name))
    main = exports["V1.1_CORE"]
    original = main["benchmark_predictions"].copy()
    extended, splits = time_only(original.copy())
    # Confirm that the merge changed neither support nor any inherited predictions.
    for col in (v.I, v.T):
        original[col] = pd.to_datetime(original[col], utc=True).astype(extended[col].dtype)
    pd.testing.assert_frame_equal(extended[original.columns], original, check_exact=True)
    added_metrics, added_ci = score(extended)
    main["benchmark_predictions"] = extended
    for suite, items in exports.items():
        for name, frame in items.items():
            items[name] = frame.assign(benchmark_suite=suite, result_version="1.1")
    for name, frame in (("benchmark_results", added_metrics), ("benchmark_paired_ci", added_ci)):
        main[name] = pd.concat([main[name], frame.assign(benchmark_suite="V1.1_CORE", result_version="1.2")], ignore_index=True)
    for name in main:
        data = []
        for items in exports.values():
            table = items[name]
            if name == "benchmark_predictions":
                for column in (v.I, v.T):
                    table[column] = pd.to_datetime(table[column], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            data.append(table)
        write_csv(pd.concat(data, ignore_index=True), WORK / (name + ".csv"))
    write_csv(splits, WORK / "rf_time_only_splits.csv")
    output = audit()
    json_file(WORK / "benchmark_audit.json", output)
    print(output, flush=True)


if __name__ == "__main__":
    main()
