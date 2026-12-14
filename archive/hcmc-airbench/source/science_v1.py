"""Recheck feasibility claims and produce stratified verification and quality data."""

from time import perf_counter

import numpy as np
import pandas as pd

from benchmark_v1 import P, day_block_ci, utc
from v1_common import WORK, csv_file, json_file, load, metrics

T = "valid_time_utc"
Y = "pm25_observed"
C = "pm25_forecast"
L = "lead_time_hours"
LEADS = (12, 24, 36, 48, 72)


def scored(group, forecast=C):
    pairs = group.dropna(subset=[Y, forecast])
    return dict(n_pairs=len(pairs), n_target_hours=pairs[T].nunique(),
                n_station_hours=len(pairs[["station_id", T]].drop_duplicates()),
                **metrics(pairs[Y], pairs[forecast]))


def gap_rows(obs):
    windows = {
        "cmt8": ("2025-02-12", "2026-12-05"),
        "one_verandah": ("2024-11-19", "2025-02-13"),
    }
    windows.update({f"healthyair_{i}": ("2021-02-23", "2022-06-22") for i in range(1, 7)})
    rows, stats = [], []
    for site, (start, stop) in windows.items():
        frame = obs.loc[obs.station_id.eq(site) & obs.variable.eq("pm25")].set_index(T)
        span = pd.date_range(start, stop, freq="h", tz="UTC", inclusive="left")
        labels = frame.value.where(frame.usable).reindex(span)
        missing = labels.isna()
        for _, g in labels.loc[missing].groupby((~missing).cumsum()[missing]):
            rows.append(dict(station_id=site, first_missing_utc=g.index.min(),
                             last_missing_utc=g.index.max(), hours=len(g),
                             touches_window_boundary=bool(g.index.min()==span[0] or g.index.max()==span[-1])))
        stats.append(dict(station_id=site, expected_hours=len(span), usable_hours=int(labels.notna().sum()),
                          zeros=int(labels.eq(0).sum()), over_500=int(labels.gt(500).sum()),
                          median=labels.median(), max=labels.max(),
                          longest_gap=int(missing.groupby((~missing).cumsum()).sum().max()),
                          reported_pm25_missing=int(frame.value.isna().sum()),
                          repeated_value_max_h=int(labels.groupby(labels.ne(labels.shift()).cumsum()).transform("size").where(labels.notna()).max())))
    return pd.DataFrame(rows), pd.DataFrame(stats)


def coverage_by_lead(f):
    rows = []
    f = f.assign(month=f[T].dt.strftime("%Y-%m"))
    for (source, station, month, lead), g in f.groupby(["forecast_source", "station_id", "month", L]):
        rows.append(dict(source=source, station_id=station, variable="pm25", month=month,
                         lead_time_hours=lead, expected_slots=g[T].nunique(), reported=len(g),
                         usable=int(g[Y].notna().sum()), invalid=0,
                         flagged=int(g.forecast_quality_flag.ne("verified_grib").sum()),
                         coverage=g[Y].notna().mean(), coverage_kind="verified_label_on_forecast"))
    return pd.DataFrame(rows)


def stratified(f):
    groupings = {
        "lead": [L], "local_hour": [L, "hour_local"], "month": [L, "month"],
        "season": [L, "season"], "site": [L, "station_id"],
        "grid": [L, "grid_latitude", "grid_longitude"],
    }
    rows = []
    for network, frame in f.groupby("scope"):
        for group, columns in groupings.items():
            for idx, g in frame.groupby(columns):
                key = idx if isinstance(idx, tuple) else (idx,)
                rows.append(dict(scope=network, dimension=group, **dict(zip(columns, key)), **scored(g)))
    return pd.DataFrame(rows)


def weather_associations(f):
    rows = []
    f = f.copy()
    f["absolute_error"] = f.forecast_error.abs()
    wind = np.deg2rad(f.wind_direction)
    f["wind_sin"], f["wind_cos"] = np.sin(wind), np.cos(wind)
    for (scope, lead), g in f.groupby(["scope", L]):
        for name in ("temperature", "relative_humidity", "wind_speed", "wind_sin", "wind_cos", "altimeter"):
            complete = g.dropna(subset=[name, "absolute_error", "forecast_error"])
            for error in ("forecast_error", "absolute_error"):
                stats = metrics(complete[error], complete[name])
                rows.append(dict(scope=scope, lead_time_hours=lead, weather_variable=name, response=error,
                                 pearson=stats["pearson"], spearman=stats["spearman"],
                                 n_pairs=len(complete), n_target_hours=complete[T].nunique()))
    return pd.DataFrame(rows)


def sensitivity(groups):
    result, boot = [], []
    for name, data in groups.items():
        observed = data.dropna(subset=[Y]).copy()
        flagged = observed.loc[observed[C].gt(500) | observed.pm25_bilinear.gt(500),
                               ["station_id", T]].drop_duplicates()
        flagged_index = pd.MultiIndex.from_frame(flagged)
        synchronized = pd.MultiIndex.from_frame(observed[["station_id", T]]).isin(flagged_index)
        for rule, frame in (("all", observed), ("exclude_station_hours_with_any_gt500", observed.loc[~synchronized])):
            for lead, subset in [("all", frame), *frame.groupby(L)]:
                for method, forecast in (("nearest", C), ("bilinear", "pm25_bilinear")):
                    result.append(dict(scope=name, rule=rule, lead_time_hours=lead, collocation=method,
                                       excluded_rows=len(observed)-len(frame), **scored(subset, forecast)))
            loss = frame.assign(nearest=frame[C].sub(frame[Y]).abs(),
                                bilinear=frame.pm25_bilinear.sub(frame[Y]).abs())
            boot.extend(dict(scope=name, rule=rule, **d) for d in day_block_ci(
                loss, "bilinear", "nearest", "delta_mae_ug_m3", P["bootstrap_block_days"],
                P["bootstrap_reps"], P["bootstrap_seed"],
            ))
    return pd.DataFrame(result), pd.DataFrame(boot)


def main():
    timer = perf_counter()
    f, obs = load("forecast_verification"), load("air_observations")
    assert len(f) == 71300 and f[Y].notna().sum() == 56400 and f.available_at_utc.isna().all()
    assert f.dropna(subset=[Y]).groupby(["station_id", T]).size().eq(5).all()
    assert not obs.duplicated(["station_id", T, "variable"]).any()
    assert "one_verandah" not in set(f.station_id)
    gaps, pm_qc = gap_rows(obs)
    local = f[T].dt.tz_convert("Asia/Ho_Chi_Minh")
    f["hour_local"] = local.dt.hour
    f["month"] = f[T].dt.strftime("%Y-%m")
    f["season"] = np.where(local.dt.month.between(5, 11), "rainy_May_Nov", "dry_Dec_Apr")
    historic = f.loc[f.station_id.str.startswith("healthyair_")].assign(scope="healthyair")
    core = f.loc[f.station_id.eq("cmt8") & f[T].between(utc(P["start"]), utc(P["end_exclusive"]),
                                                       inclusive="left")].assign(scope="cmt8_core")
    scoped = pd.concat([core, historic], ignore_index=True)
    detail, paired = sensitivity({"cmt8_core": core, "healthyair": historic})
    past = core.loc[core[T].lt(utc(P["test_start"]))]
    next_q = core.loc[core[T].ge(utc(P["test_start"]))].copy()
    fixed = past.groupby(L).forecast_error.mean()
    next_q["naive_fixed_review"] = (next_q[C] - next_q[L].map(fixed)).clip(lower=0)
    rerun = [{"lead": int(lead), "fit_bias": float(fixed.loc[lead]),
              "noaa_mae": scored(g)["mae"], "fixed_mae": scored(g, "naive_fixed_review")["mae"]}
             for lead, g in next_q.groupby(L)]
    monthly_bias = core.groupby("month").forecast_error.mean()
    extremes = historic.loc[historic[C].gt(500)].sort_values([T, L, "station_id"])
    distribution = []
    for (network, station), group in scoped.groupby(["scope", "station_id"]):
        for field in (C, Y):
            # Report observed label distribution at unique target hours only.
            value = group.drop_duplicates(T)[field] if field == Y else group[field]
            distribution.append(dict(scope=network, station_id=station, field=field,
                                     count=int(value.count()), p05=value.quantile(.05),
                                     median=value.median(), p95=value.quantile(.95),
                                     p99=value.quantile(.99), max=value.max()))
    result = dict(
        verified_rows=len(f), matched_rows=int(f[Y].notna().sum()),
        unique_station_target=f.dropna(subset=[Y])[["station_id", T]].drop_duplicates().shape[0],
        historical_cells=historic[["grid_latitude", "grid_longitude"]].drop_duplicates().shape[0],
        availability_verified=int(f.available_at_utc.notna().sum()),
        monthly_bias=monthly_bias.to_dict(), fixed_bias_exploratory_replication=rerun,
        extremes=dict(rows=len(extremes), paired=int(extremes[Y].notna().sum()),
                      by_month=extremes.groupby("month").size().to_dict(),
                      first=extremes[T].min().isoformat(), last=extremes[T].max().isoformat(),
                      max=float(extremes[C].max())),
        core_lead_metrics={int(lead): scored(g) for lead, g in core.groupby(L)},
        elapsed_s=round(perf_counter()-timer, 2),
    )
    for name, data in {
        "quality_gaps": gaps, "observation_pm25_qc": pm_qc,
        "coverage_by_lead": coverage_by_lead(f), "verification_stratified": stratified(scoped),
        "weather_error_associations": weather_associations(scoped), "outlier_sensitivity": detail,
        "collocation_bootstrap": paired, "noaa_extremes": extremes,
        "pm25_distributions": pd.DataFrame(distribution),
    }.items():
        csv_file(data, WORK / f"{name}.csv")
    json_file(WORK / "scientific_acceptance.json", result)
    print(f"Scientific rechecks passed in {perf_counter()-timer:.1f}s")


if __name__ == "__main__":
    main()
