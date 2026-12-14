"""Build the standalone scientific figures used by the V1 review."""

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from v1_common import REVIEW, WORK, load


def main():
    target = REVIEW / "figures"
    target.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.alpha": .19,
                         "axes.axisbelow": True, "figure.dpi": 130})
    colors = {"blue": "#126379", "red": "#a34f15", "muted": "#526681"}

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(target / f"{name}.png", dpi=180, bbox_inches="tight", metadata={"Software": "HCMC-AirBench V1"})
        plt.close(fig)

    summary = json.loads((WORK / "scientific_acceptance.json").read_text(encoding="utf-8"))
    bias = pd.Series(summary["monthly_bias"])
    fig, ax = plt.subplots(figsize=(9, 3.4))
    ax.bar(bias.index, bias.values, color=np.where(bias.lt(0), colors["blue"], colors["red"]))
    ax.axhline(0, color="#233244", lw=.8)
    ax.tick_params(axis="x", rotation=35)
    ax.set(title="CMT8 · Bias NOAA theo tháng", ylabel="Dự báo − quan trắc (µg/m³)")
    save(fig, "monthly_bias")

    group = pd.read_csv(WORK / "verification_stratified.csv")
    hourly = group[(group.scope == "cmt8_core") & (group.dimension == "local_hour")]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    for lead, series in hourly.groupby("lead_time_hours"):
        ax.plot(series.hour_local, series.mae, marker="o", label=f"+{lead}h")
    ax.set(title="CMT8 · MAE theo giờ đích địa phương", xlabel="Giờ Việt Nam", ylabel="MAE (µg/m³)",
           xticks=sorted(hourly.hour_local.unique()))
    ax.legend(ncol=3, fontsize=8)
    save(fig, "hourly_mae")

    verify = load("forecast_verification")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for scope, ax in zip(("cmt8", "healthyair"), axes):
        selected = verify[verify.station_id.str.startswith(scope)]
        for col, color, label in (("pm25_forecast", colors["blue"], "NOAA"),
                                  ("pm25_observed", colors["red"], "Quan trắc")):
            subset = selected.drop_duplicates(["station_id", "valid_time_utc"]) if col == "pm25_observed" else selected
            bins = np.geomspace(1, 6000, 38)
            ax.hist(subset[col].dropna().clip(lower=1), bins=bins, density=False,
                    histtype="step", color=color, lw=1.6, label=label)
        ax.set(xscale="log", yscale="log", title="CMT8 toàn kỳ" if scope == "cmt8" else "HealthyAir",
               xlabel="PM₂.₅ (µg/m³), giá trị ≤1 gom vào mốc 1")
    axes[0].set_ylabel("Số bản ghi (log)")
    axes[1].legend()
    save(fig, "pm25_distribution")

    extremes = pd.read_csv(WORK / "grib_independent_check.csv")
    central = extremes[extremes.matched_original_cell].copy()
    fig, ax = plt.subplots(figsize=(9, 4))
    for lead, points in central.groupby("lead_time_hours"):
        ax.scatter(pd.to_datetime(points.valid_time_utc, utc=True), points.decoded_ug_m3, label=f"+{lead}h")
    ax.axhline(500, color=colors["red"], lw=1, linestyle="--", label="Ngưỡng gắn cờ")
    ax.set(title="NOAA tháng 03/2021 · Mẫu giải mã độc lập bằng ecCodes",
           ylabel="PM₂.₅ (µg/m³)", xlabel="Giờ đích UTC")
    ax.legend(ncol=3, fontsize=8)
    fig.autofmt_xdate()
    save(fig, "noaa_extremes")

    scores = pd.read_csv(WORK / "benchmark_results.csv")
    focus = scores[(scores.assumed_delay_h == 3) & scores.lead_time_hours.eq("all")
                   & scores.fold.isin(["retrospective_test", "pooled"]) & scores.model.str.match("[BM]")]
    bars = focus.pivot(index="model", columns="fold", values="mae").rename(
        columns={"retrospective_test": "Fixed test", "pooled": "Rolling-origin"})
    fig, ax = plt.subplots(figsize=(9, 4))
    bars.plot.bar(ax=ax, color=[colors["blue"], colors["muted"]], rot=0)
    ax.set(title="CMT8 · So sánh phương pháp trên 363 giờ đích chung",
           ylabel="MAE (µg/m³)", xlabel="Mã mô hình")
    save(fig, "benchmark_mae")

    effects = pd.read_csv(WORK / "benchmark_paired_ci.csv")
    view = effects[(effects.block_days == 7) & effects.design.eq("fixed_test")
                   & effects.reference.eq("B0") & effects.candidate.str.match("[BM]")]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    x = view.effect.to_numpy()
    ax.errorbar(x, np.arange(len(x)), xerr=[x-view.ci_low, view.ci_high-x], fmt="o", capsize=3,
                color=colors["blue"])
    ax.axvline(0, color="#233244", lw=.8)
    ax.set(yticks=np.arange(len(x)), yticklabels=view.candidate.tolist(),
           xlabel="MAE mô hình − MAE NOAA (µg/m³)", title="CMT8 · Chênh MAE và khoảng tin cậy 95% (khối 7 ngày)")
    save(fig, "paired_bootstrap")


if __name__ == "__main__":
    main()
