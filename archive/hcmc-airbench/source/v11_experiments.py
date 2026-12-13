"""Paired additions to V1; retain the V1 protocol, split and fixed RF parameters."""

import argparse
import os
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

import benchmark_v1 as v
from v1_common import ROOT, SNAPSHOT, csv_file, json_file, load, metrics, sha256

WORK = ROOT / "data" / "v11_work"
FROZEN = WORK / "frozen"
NOAA = ["pm25_forecast"]
AIR = [x for x in v.AIR if x not in v.BASE]
MET = [x for x in v.MET if x not in v.AIR]
RESID = [x for x in v.FULL if x not in v.MET]
FEATURES = {
    "RF_TIME_NOAA": v.BASE,
    "RF_PLUS_AIR": v.AIR,
    "RF_PLUS_MET": v.MET,
    "RF_NO_GRID": [x for x in v.MET if x not in NOAA],
    "RF_DIRECT_WITH_NOAA": v.MET,
    "RF_MINUS_AIR": [x for x in v.FULL if x not in AIR],
    "RF_MINUS_MET": [x for x in v.FULL if x not in MET],
}
SUPPORT = {"RF_PLUS_AIR": ["pm_recent"], "RF_PLUS_MET": ["pm_recent", "past_temperature"],
           "RF_NO_GRID": ["pm_recent", "past_temperature"],
           "RF_DIRECT_WITH_NOAA": ["pm_recent", "past_temperature"], "RF_MINUS_AIR": ["past_temperature", "past_bias"],
           "RF_MINUS_MET": ["pm_recent", "past_bias"]}
METHODS = v.METHODS + list(FEATURES)
TRAIN_ARCHIVES = ["forecast_verification", "air_observations", "weather_observations"]


def rf_fit(train, columns, direct=False):
    model = make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                          RandomForestRegressor(**v.P["random_forest"]))
    target = train[v.Y] if direct else train[v.Y] - train.pm25_forecast
    return model.fit(train[columns], target)


def freeze(frames):
    from json import loads

    config = ROOT / "v11_protocol.json"
    p = loads(config.read_text(encoding="utf-8"))
    from sys import version
    import sklearn

    FROZEN.mkdir(parents=True, exist_ok=True)
    manifest = FROZEN / "model_manifest.json"
    if manifest.exists():
        record = loads(manifest.read_text(encoding="utf-8"))
        for name, digest in record["sha256"].items():
            assert sha256(FROZEN / name) == digest
        assert record["protocol_sha256"] == sha256(config)
        return
    features = v.build_features(*frames, delay=p["frozen_assumed_delay_h"])
    rows = features[v.T].between(v.utc(p["frozen_training_start"]),
                                 v.utc(p["frozen_training_end_exclusive"]), inclusive="left")
    train = features.loc[rows & features[v.Y].notna(), v.KEYS + [v.Y, "forecast_error"] + [
        col for col in v.FULL if col != v.L
    ]].copy()
    training = FROZEN / "training_matrix.parquet"
    train.to_parquet(training, index=False, compression="zstd")
    train = pd.read_parquet(training)
    definitions = {
        "B0": {"recipe": "NOAA raw nearest cell", "features": NOAA},
        "B1": {"recipe": "latest eligible PM2.5", "features": ["pm_recent"]},
        "B2": {"recipe": "most recent eligible same local hour", "features": ["seasonal"]},
        "B3": {"recipe": "raw minus training bias by nominal lead", "features": NOAA+[v.L]},
        "B4": {"recipe": "raw minus 30-day same-lead residual mean", "features": NOAA+RESID},
        "M2": {"recipe": "RF residual, median fit plus missing indicators", "features": v.FULL,
               "artifact": "m2_full.joblib"},
        "RF_TIME_NOAA": {"recipe": "RF residual, median fit plus missing indicators", "features": v.BASE,
                         "artifact": "rf_time_noaa.joblib"},
    }
    config_record = dict(
        fit_rows=len(train), station="cmt8",
        min_target_utc=train[v.T].min().isoformat(), max_target_utc=train[v.T].max().isoformat(),
        training_assumed_delay_h=p["frozen_assumed_delay_h"], rf_params=v.P["random_forest"],
        imputer={"strategy": "median", "add_indicator": True}, clamp_lower=0,
        v1_protocol_sha256=sha256(v.PROTOCOL), python=version.split()[0], sklearn=sklearn.__version__,
        historical_feature_max_age_hours=v.P["historical_feature_max_age_hours"],
        rolling_residual_days=v.P["rolling_residual_days"],
        rolling_residual_min_count=v.P["rolling_residual_min_count"], models=definitions,
        fixed_bias_by_lead=train.groupby(v.L).forecast_error.mean().to_dict(),
    )
    json_file(FROZEN / "training_config.json", config_record)
    for key in ("M2", "RF_TIME_NOAA"):
        cfg = definitions[key]
        joblib.dump(rf_fit(train, cfg["features"]), FROZEN / cfg["artifact"], compress=3)
    files = [training, FROZEN / "training_config.json", *FROZEN.glob("*.joblib")]
    indices = np.linspace(0, len(train)-1, 15, dtype=int)
    reloaded = joblib.load(FROZEN / "rf_time_noaa.joblib")
    assert np.isfinite(reloaded.predict(train.iloc[indices][v.BASE])).all()
    json_file(manifest, dict(
        frozen_at_utc=pd.Timestamp.now(tz="UTC").isoformat(),
        protocol_sha256=sha256(config), input_sha256={
            f"{n}.csv": sha256(SNAPSHOT / "data" / f"{n}.csv") for n in TRAIN_ARCHIVES
        }, sha256={file.name: sha256(file) for file in files}, definitions=definitions,
        active_models=p["active_models"], retrospective_only=p["retrospective_only_models"],
    ))
    print("Frozen model artifacts and training matrix", flush=True)


def run(frames):
    timer = perf_counter()
    WORK.mkdir(parents=True, exist_ok=True)
    predictions, scores, effects = [], [], []
    for delay in v.P["delay_hours"]:
        f = v.build_features(*frames, delay)
        for design, fold, start, stop in v.windows():
            result, boundary, train = v.fit_predict(f, start, stop, delay)
            test = f.loc[result.index]
            for method, columns in FEATURES.items():
                direct = method in ("RF_NO_GRID", "RF_DIRECT_WITH_NOAA")
                pred = rf_fit(train, columns, direct).predict(test[columns])
                if not direct:
                    pred += test.pm25_forecast
                support = test[SUPPORT.get(method, [])].notna().all(axis=1)
                result[method] = pd.Series(pred, index=result.index).clip(lower=0).where(support)
            result.rename(columns={"common_support": "v1_common_support"}, inplace=True)
            present = result[METHODS + [v.Y]].notna().all(axis=1)
            result["common_support"] = present & present.groupby(result[v.T]).transform("sum").eq(5)
            result["design"], result["fold"], result["assumed_delay_h"] = design, fold, delay
            result["feature_cutoff_utc"] = result[v.I] - pd.Timedelta(hours=delay)
            result["training_end_exclusive_utc"] = boundary
            predictions.append(result)
        print(f"V1.1 completed delay {delay}h at {perf_counter()-timer:.1f}s", flush=True)
    preds = pd.concat(predictions, ignore_index=True)
    rolling = preds.loc[preds.design.eq("rolling_test")].assign(fold="pooled")
    scoring = pd.concat([preds, rolling], ignore_index=True)
    for (design, fold, delay), f in scoring.groupby(["design", "fold", "assumed_delay_h"]):
        for lead, group in [("all", f), *f.groupby(v.L)]:
            paired = group.loc[group.common_support]
            labels = group[v.Y].notna()
            for method in METHODS:
                n = int((labels & group[method].notna()).sum())
                scores.append(dict(design=design, fold=fold, assumed_delay_h=delay, lead_time_hours=lead,
                                   model=method, available_rows=n, label_rows=int(labels.sum()),
                                   candidate_rows=len(group), scored_rows=len(paired),
                                   target_hours=paired[v.T].nunique(), coverage=n/max(1, labels.sum()),
                                   **metrics(paired[v.Y], paired[method])))
            if (design, fold) not in (("fixed_test", "retrospective_test"), ("rolling_test", "pooled")):
                continue
            tested = ["B0", "B2", "RF_NO_GRID", *[m for m in FEATURES if m != "RF_NO_GRID"], "M2"]
            loss = paired.assign(**{m: paired[m].sub(paired[v.Y]).abs() for m in tested})
            comparisons = [("M2", comparator) for comparator in tested[:-1]]
            comparisons.append(("RF_DIRECT_WITH_NOAA", "RF_NO_GRID"))
            for candidate, comparator in comparisons:
                result = v.day_block_ci(loss, candidate, comparator, "delta_mae_ug_m3",
                                        v.P["bootstrap_block_days"], v.P["bootstrap_reps"],
                                        v.P["bootstrap_seed"])
                effects.extend(dict(design=design, fold=fold, assumed_delay_h=delay,
                                    lead_time_hours=lead, **d) for d in result)
    # Round-trip binary64 values. Rounding nearly tied values changes rank scores.
    export = WORK / "benchmark_predictions.csv"
    temporary = export.with_suffix(".partial")
    preds.to_csv(temporary, index=False, date_format="%Y-%m-%dT%H:%M:%SZ", float_format="%.17g")
    temporary.replace(export)
    csv_file(pd.DataFrame(scores), WORK / "benchmark_results.csv")
    csv_file(pd.DataFrame(effects), WORK / "benchmark_paired_ci.csv")
    json_file(WORK / "experiments_execution.json", dict(seconds=round(perf_counter()-timer, 2),
              rows=len(preds), methods=METHODS, v1_protocol_sha256=sha256(v.PROTOCOL)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["freeze", "experiment"])
    stage = parser.parse_args().stage
    os.environ["OPENBLAS_NUM_THREADS"] = "2"
    inputs = [load(name) for name in TRAIN_ARCHIVES]
    (freeze if stage == "freeze" else run)(inputs)
