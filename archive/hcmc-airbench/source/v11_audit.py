"""Recompute published scores and inspect receipt evidence independently."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import sqlite3

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, rankdata

from v1_common import ROOT, csv_file, json_file, sha256

WORK = ROOT / "data" / "v11_work"
T, I, L, Y = "valid_time_utc", "init_time_utc", "lead_time_hours", "pm25_observed"
GROUP = ["design", "fold", "assumed_delay_h"]
H = ["air_feature_time_utc", "met_feature_time_utc", "seasonal_time_utc", "residual_feature_time_utc"]
P = json.loads((ROOT / "benchmark_protocol.json").read_text(encoding="utf-8"))


def audit_old():
    path = ROOT / "data" / "v1_work" / "availability" / "noaa_monitor.sqlite"
    now = datetime.now(timezone.utc)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as con:
        attempts = pd.read_sql_query("SELECT * FROM attempts ORDER BY event_time_utc", con)
        receipts = pd.read_sql_query("SELECT * FROM first_receipt ORDER BY first_success_utc", con)
        tables = [row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    events = pd.to_datetime(attempts.event_time_utc, utc=True)
    groups = events.diff().gt(pd.Timedelta(minutes=1)).cumsum()
    bouts = [dict(start=g.min().isoformat(), end=g.max().isoformat(), n=len(g))
             for _, g in events.groupby(groups)]
    start = pd.Timestamp("2026-12-10T00:00:00Z")
    targets = pd.date_range(start, now, freq="6h", inclusive="left")
    expected = {(t, n) for t in targets for n in (12, 24, 36, 48, 72)}
    collected = pd.to_datetime(receipts.first_success_utc, utc=True)
    valid = pd.to_datetime(receipts.valid_time_utc, utc=True)
    observed = set(zip(valid[collected < valid], receipts.lead_h[collected < valid]))
    missed = expected - observed
    csv_file(pd.DataFrame([dict(valid_time_utc=t, lead_time_hours=n,
                                old_receipt_before_target=(t, n) in observed,
                                old_prediction_evidence=False) for t, n in sorted(expected)]),
             WORK / "original_window_elapsed_keys.csv")
    result = dict(
        audited_utc=now.isoformat(), v1_ledger_sha256=sha256(path), tables=tables,
        old_attempt_count=len(attempts), old_receipt_count=len(receipts), unique_poll_bursts=bouts,
        time_since_last_old_event_h=(now-events.max()).total_seconds()/3600,
        original_window_start=start.isoformat(), target_hours_elapsed=len(targets),
        elapsed_keys_expected=len(expected), elapsed_keys_with_on_time_receipt=len(expected & observed),
        elapsed_keys_missing_on_time_receipt=len(missed), elapsed_keys_missing_prediction=len(expected),
        historical_receipts_backfilled=False,
    )
    json_file(WORK / "original_ledger_audit.json", result)
    print(result, flush=True)


def check_scores():
    pred = pd.read_csv(WORK / "benchmark_predictions.csv", low_memory=False, float_precision="round_trip")
    score = pd.read_csv(WORK / "benchmark_results.csv")
    interval = pd.read_csv(WORK / "benchmark_paired_ci.csv")
    for col in [T, I, "feature_cutoff_utc", "training_end_exclusive_utc", *H]:
        pred[col] = pd.to_datetime(pred[col], utc=True)
    assert not pred.duplicated(GROUP + ["station_id", I, L]).any()
    assert (pred[I] + pd.to_timedelta(pred[L], unit="h")).eq(pred[T]).all()
    assert (pred[I] - pd.to_timedelta(pred.assumed_delay_h, unit="h")).eq(pred.feature_cutoff_utc).all()
    assert all((pred[col].isna() | (pred[col] <= pred.feature_cutoff_utc)).all() for col in H)
    assert ((pred.training_end_exclusive_utc + pd.to_timedelta(pred.assumed_delay_h, unit="h")) <= pred[I]).all()
    tools = sorted(score.model.unique())
    true_support = pred[tools+[Y]].notna().all(axis=1)
    full = true_support.groupby([pred[g] for g in GROUP + [T]]).transform("sum").eq(5)
    assert (true_support & full).equals(pred.common_support)

    same = pd.concat([pred, pred[pred.design.eq("rolling_test")].assign(fold="pooled")])
    groups = dict(tuple(same.groupby(GROUP)))

    def select(row):
        fold = groups[row.design, row.fold, row.assumed_delay_h]
        if row.lead_time_hours != "all":
            fold = fold.loc[fold[L].eq(int(row.lead_time_hours))]
        return fold

    def independently_obtained(row, support):
        frame = select(row)
        pairs = frame.loc[frame[support]]
        forecast = pairs[row.model].to_numpy()
        obs = pairs[Y].to_numpy()
        error = forecast - obs
        valid = frame[Y].notna()
        available = int((valid & frame[row.model].notna()).sum())
        expected = dict(scored_rows=len(error), target_hours=pairs[T].nunique(),
                        coverage=available/valid.sum(), available_rows=available,
                        label_rows=int(valid.sum()), candidate_rows=len(frame),
                        mae=np.mean(abs(error)), rmse=np.linalg.norm(error)/np.sqrt(len(error)),
                        medae=np.median(abs(error)), bias=np.mean(error),
                        pearson=pearsonr(forecast, obs).statistic,
                        spearman=pearsonr(rankdata(forecast), rankdata(obs)).statistic)
        for col, calc in expected.items():
            assert np.isclose(calc, getattr(row, col), rtol=0, atol=1e-7, equal_nan=True), (
                row.design,row.fold,row.assumed_delay_h,row.model,row.lead_time_hours,col,calc,getattr(row,col),
            )

    for row in score.itertuples(index=False):
        independently_obtained(row, "common_support")
    original = pd.read_csv(ROOT / "reports" / "review_v1" / "benchmark_results.csv")
    for row in original.itertuples(index=False):
        independently_obtained(row, "v1_common_support")
    for row in interval.itertuples(index=False):
        pair = select(row).loc[lambda df: df.common_support]
        difference = (pair[row.candidate] - pair[Y]).abs() - (pair[row.reference] - pair[Y]).abs()
        assert abs(difference.mean()-row.effect)<1e-7
        assert len(difference)==row.rows and pair[T].nunique()==row.target_hours
        days = pd.date_range(pair[T].min().floor("D"), pair[T].max().floor("D"), freq="D")
        day_offset = (pair[T].dt.floor("D") - days[0]).dt.days.to_numpy()
        sums = np.bincount(day_offset, weights=difference, minlength=len(days))
        counts = np.bincount(day_offset, minlength=len(days))
        block = row.block_days
        rng = np.random.default_rng(P["bootstrap_seed"])
        starters = rng.integers(0, len(days)-block+1,
                               size=(P["bootstrap_reps"], int(np.ceil(len(days)/block))))
        index = np.column_stack([starters[:, j]+n for j in range(starters.shape[1])
                                 for n in range(block)])[:, :len(days)]
        observations = counts[index].sum(axis=1)
        simulated = sums[index].sum(axis=1)[observations>0]/observations[observations>0]
        a, b = np.percentile(simulated, [2.5, 97.5])
        assert len(simulated)==row.reps and np.allclose([a,b], [row.ci_low,row.ci_high], rtol=0, atol=1e-7)
    result = dict(prediction_rows=len(pred), independently_recomputed_v11_rows=len(score),
                  independently_recomputed_v10_rows=len(original), independently_recomputed_ci_rows=len(interval),
                  leakage_cutoff_assertions=True, abs_tolerance=1e-7)
    json_file(WORK/"prediction_audit.json", result)
    print(result, flush=True)


if __name__ == "__main__":
    import sys
    {"old": audit_old, "scores": check_scores}[sys.argv[1]]()
