"""Build an 8-slide streamlined Vietnamese EDA presentation for GlobalAirBench V2 (`global_air_quality_v5.parquet`).

Generates crisp 300-DPI basic charts directly from `global_air_quality_v5.parquet`
and exposes `build_base_v5_presentation()` for assembly into `GlobalAirBench_EDA_v4_ERA5_Morph.pptx`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

# ---------------------------------------------------------------------------
# Paths & Output Locations
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parents[2]
PARQUET_PATH = ROOT_DIR / "data" / "global_air_quality_v5.parquet"
SOURCE_ASSETS_DIR = ROOT_DIR / "final_project" / "globalairbench" / "eda" / "assets"
BUILD_DIR = ROOT_DIR / "build" / "eda"
ASSETS_DIR = BUILD_DIR / "charts"
PPTX_OUT_PATH = BUILD_DIR / "GlobalAirBench_EDA_v4_ERA5_Morph_8slides.pptx"

# ---------------------------------------------------------------------------
# Design Tokens (extracted from GlobalAirBench_v10.pptx)
# ---------------------------------------------------------------------------
SLIDE_W = 13.333
SLIDE_H = 7.5
TOTAL_SLIDES = 8
FONT_NAME = "Arial"

C_BG = RGBColor(248, 250, 253)          # #F8FAFD
C_TEAL = RGBColor(22, 125, 141)         # #167D8D
C_TEAL_LIGHT = RGBColor(116, 213, 232)  # #74D5E8
C_NAVY = RGBColor(35, 53, 74)           # #23354A
C_SLATE = RGBColor(83, 103, 122)        # #53677A
C_LINE_LIGHT = RGBColor(210, 224, 233)  # #D2E0E9
C_LINE_MED = RGBColor(167, 184, 200)    # #A7B8C8
C_LINE_TABLE = RGBColor(181, 195, 204)  # #B5C3CC
C_FILL_OPENAQ = RGBColor(229, 240, 243) # #E5F0F3
C_FILL_ERA5 = RGBColor(233, 238, 246)   # #E9EEF6
C_FILL_DERIVED = RGBColor(241, 243, 245)# #F1F3F5
C_FILL_HEADER = RGBColor(229, 237, 242) # #E5EDF2
C_WHITE = RGBColor(255, 255, 255)       # #FFFFFF
C_AMBER = RGBColor(153, 106, 57)        # #996A39
C_RUST = RGBColor(196, 91, 59)          # #C45B3B

HEX_BG = "#F8FAFD"
HEX_TEAL = "#167D8D"
HEX_NAVY = "#23354A"
HEX_SLATE = "#53677A"
HEX_LINE = "#D2E0E9"
HEX_AMBER = "#996A39"
HEX_RUST = "#C45B3B"
HEX_OPENAQ_SOFT = "#E5F0F3"
HEX_ERA5_SOFT = "#E9EEF6"

CONTINENT_ORDER = ["Châu Á", "Châu Phi", "Châu Âu", "Nam Mỹ", "Bắc Mỹ", "Châu Đại Dương"]
CONTINENT_STYLES = [
    ("Châu Á", HEX_RUST, "-", 2.2, "o"),
    ("Châu Phi", HEX_AMBER, "-", 1.9, "s"),
    ("Châu Âu", HEX_TEAL, "-", 1.9, "^"),
    ("Nam Mỹ", "#6B5B95", "-", 1.7, "D"),
    ("Bắc Mỹ", HEX_NAVY, "--", 1.7, "v"),
    ("Châu Đại Dương", "#4F9D69", "--", 1.7, "P"),
]

POLLUTANT_COLS = ["pm25", "pm10"]
WEATHER_COLS = [
    "temperature",
    "humidity",
    "wind_speed",
    "wind_direction",
    "precipitation",
    "pressure",
    "solar_radiation",
    "boundary_layer_height",
    "cloud_cover",
    "elevation",
]
CALENDAR_COLS = ["local_hour", "day_of_week", "month", "is_weekend"]
LAG_ROLLING_COLS = [
    "pm25_lag1",
    "pm25_lag3",
    "pm25_lag6",
    "pm25_lag24",
    "pm25_rolling_mean_24h",
]
OPENAQ_COLS = ["station_id", "latitude", "longitude", "datetime_utc"] + POLLUTANT_COLS

COL_LABELS_VI = {
    "station_id": "Mã trạm",
    "pm25": "PM2.5 (µg/m³)",
    "pm10": "PM10 (µg/m³)",
    "temperature": "Nhiệt độ (°C)",
    "humidity": "Độ ẩm (%)",
    "wind_speed": "Tốc độ gió (m/s)",
    "wind_direction": "Hướng gió (°)",
    "precipitation": "Lượng mưa (mm)",
    "pressure": "Áp suất (hPa)",
    "solar_radiation": "Bức xạ (W/m²)",
    "boundary_layer_height": "Chiều cao lớp biên (m)",
    "cloud_cover": "Mây che phủ (%)",
    "elevation": "Độ cao (m)",
}

COL_NAMES_VI = {
    "station_id": "Mã trạm",
    "pm25": "PM2.5",
    "pm10": "PM10",
    "temperature": "Nhiệt độ",
    "humidity": "Độ ẩm",
    "wind_speed": "Tốc độ gió",
    "wind_direction": "Hướng gió",
    "precipitation": "Lượng mưa",
    "pressure": "Áp suất",
    "solar_radiation": "Bức xạ mặt trời",
    "boundary_layer_height": "Chiều cao lớp biên",
    "cloud_cover": "Mây che phủ",
    "elevation": "Độ cao địa hình",
}


def fmt_int(val: int | float) -> str:
    """Format integer with Vietnamese thousands separator '.'."""
    return f"{int(round(val)):,}".replace(",", ".")


def fmt_dec(val: float, decimals: int = 2) -> str:
    """Format float with Vietnamese decimal ',' and '.' thousands."""
    formatted = f"{val:,.{decimals}f}"
    return formatted.replace(",", "_").replace(".", ",").replace("_", ".")


@dataclass
class EdaSummary:
    """Container for computed dataset statistics."""

    n_rows: int
    n_cols: int
    n_unique_coords: int
    dt_min: pd.Timestamp
    dt_max: pd.Timestamp
    n_complete_cols: int
    n_incomplete_cols: int
    col_stats: pd.DataFrame
    year_counts: pd.Series
    year_continent_counts: pd.DataFrame
    monthly_pm25: pd.DataFrame
    diurnal_pm25: pd.DataFrame
    diurnal_continent_pm25: pd.DataFrame
    continent_monthly_pm25: pd.DataFrame
    continent_summary: pd.DataFrame
    missing_by_continent: pd.DataFrame
    station_pm25_by_continent: pd.DataFrame
    pm25_buckets_by_continent: pd.DataFrame
    weather_continent_med: pd.DataFrame
    station_summary: pd.DataFrame
    precip_zero_pct: float
    solar_zero_pct: float
    weekend_pct: float
    pm25_gt35_pct: float
    pm25_gt100_pct: float
    pm25_gt500_count: int


def compute_eda_summary(df: pd.DataFrame) -> EdaSummary:
    """Compute all EDA metrics from `global_air_quality_v5.parquet`."""
    n_rows, n_cols = df.shape
    n_unique_coords = int(df[["latitude", "longitude"]].drop_duplicates().shape[0])
    dt_min = df["datetime_utc"].min()
    dt_max = df["datetime_utc"].max()

    records = []
    for col in df.columns:
        s = df[col]
        n_null = int(s.isna().sum())
        pct_null = n_null / n_rows * 100.0
        if pd.api.types.is_numeric_dtype(s) and s.dtype != "bool":
            q = s.quantile([0.0, 0.25, 0.5, 0.75, 0.95, 1.0])
            records.append(
                {
                    "col": col,
                    "dtype": str(s.dtype),
                    "n_null": n_null,
                    "pct_null": pct_null,
                    "mean": float(s.mean()),
                    "std": float(s.std()),
                    "min": float(q[0.0]),
                    "p25": float(q[0.25]),
                    "median": float(q[0.5]),
                    "p75": float(q[0.75]),
                    "p95": float(q[0.95]),
                    "max": float(q[1.0]),
                    "skew": float(s.skew()),
                }
            )
        else:
            records.append(
                {
                    "col": col,
                    "dtype": str(s.dtype),
                    "n_null": n_null,
                    "pct_null": pct_null,
                    "mean": np.nan,
                    "std": np.nan,
                    "min": np.nan,
                    "p25": np.nan,
                    "median": np.nan,
                    "p75": np.nan,
                    "p95": np.nan,
                    "max": np.nan,
                    "skew": np.nan,
                }
            )
    col_stats = pd.DataFrame(records)
    n_incomplete = int((col_stats["n_null"] > 0).sum())
    n_complete = n_cols - n_incomplete

    year_counts = df["datetime_utc"].dt.year.value_counts().sort_index()

    st_geo_path = SOURCE_ASSETS_DIR / "station_continents.csv"
    st_geo = pd.read_csv(st_geo_path, keep_default_na=False)
    st_geo["coord_key"] = list(zip(st_geo["latitude"].round(6), st_geo["longitude"].round(6)))

    df_geo = df[["latitude", "longitude", "datetime_utc", "local_hour", "temperature", "humidity", "wind_speed", "boundary_layer_height"] + POLLUTANT_COLS].copy()
    df_geo["coord_key"] = list(zip(df_geo["latitude"].round(6), df_geo["longitude"].round(6)))
    df_geo = df_geo.merge(
        st_geo[["coord_key", "continent_vi", "country_code"]].drop_duplicates("coord_key"),
        on="coord_key",
        how="left",
    )

    pm25_df = df_geo[["coord_key", "continent_vi", "datetime_utc", "pm25"]].dropna(subset=["pm25"]).copy()
    pm25_df["month_ts"] = pm25_df["datetime_utc"].dt.tz_localize(None).dt.to_period("M").dt.to_timestamp()
    full_months = pd.date_range(
        dt_min.tz_localize(None).to_period("M").to_timestamp(),
        dt_max.tz_localize(None).to_period("M").to_timestamp(),
        freq="MS",
    )
    monthly_pm25 = (
        pm25_df.groupby("month_ts")["pm25"]
        .agg(
            count="count",
            p25=lambda x: x.quantile(0.25),
            median="median",
            mean="mean",
            p75=lambda x: x.quantile(0.75),
        )
        .reindex(full_months)
    )
    monthly_pm25.index.name = "month_ts"
    monthly_pm25 = monthly_pm25.reset_index()

    station_month_med = pm25_df.groupby(["month_ts", "continent_vi", "coord_key"], as_index=False)["pm25"].median()
    continent_monthly_pm25 = station_month_med.groupby(["month_ts", "continent_vi"], as_index=False).agg(
        n_stations=("coord_key", "nunique"),
        pm25_med=("pm25", "median"),
    )

    df_geo["n_valid_poll"] = df_geo[POLLUTANT_COLS].notna().sum(axis=1)
    continent_summary = (
        df_geo.groupby("continent_vi", as_index=False)
        .agg(
            n_coords=("coord_key", "nunique"),
            n_countries=("country_code", "nunique"),
            n_rows=("n_valid_poll", "size"),
            total_obs=("n_valid_poll", "sum"),
            mean_poll_per_row=("n_valid_poll", "mean"),
        )
    )
    continent_summary["pct_coords"] = continent_summary["n_coords"] / continent_summary["n_coords"].sum() * 100.0
    continent_summary["pct_rows"] = continent_summary["n_rows"] / continent_summary["n_rows"].sum() * 100.0
    continent_summary["pct_obs"] = continent_summary["total_obs"] / continent_summary["total_obs"].sum() * 100.0
    continent_summary["hours_per_station"] = continent_summary["n_rows"] / continent_summary["n_coords"]
    continent_summary = continent_summary.sort_values("n_rows", ascending=False).reset_index(drop=True)

    missing_by_continent = df_geo.groupby("continent_vi")[POLLUTANT_COLS].apply(lambda g: g.isna().mean() * 100.0)
    missing_by_continent = missing_by_continent.reindex(CONTINENT_ORDER)

    station_pm25_by_continent = (
        df_geo.dropna(subset=["pm25"])
        .groupby(["continent_vi", "coord_key"], as_index=False)["pm25"]
        .median()
        .rename(columns={"pm25": "pm25_median"})
    )

    st_weather = df_geo.groupby(["continent_vi", "coord_key"], as_index=False)[
        ["temperature", "humidity", "wind_speed", "boundary_layer_height"]
    ].median()
    weather_continent_med = st_weather.groupby("continent_vi")[
        ["temperature", "humidity", "wind_speed", "boundary_layer_height"]
    ].median()

    df_geo["year"] = df_geo["datetime_utc"].dt.year
    year_continent_counts = df_geo.groupby(["year", "continent_vi"]).size().unstack(fill_value=0) / 1e6

    st_diurnal = (
        df_geo.dropna(subset=["pm25"])
        .groupby(["continent_vi", "local_hour", "coord_key"], as_index=False)["pm25"]
        .median()
    )
    diurnal_continent_pm25 = st_diurnal.groupby(["local_hour", "continent_vi"])["pm25"].median().unstack()

    diurnal_pm25 = (
        df.groupby("local_hour")["pm25"]
        .agg(
            p25=lambda x: x.quantile(0.25),
            median="median",
            p75=lambda x: x.quantile(0.75),
        )
        .reset_index()
    )

    station_summary = (
        df.groupby(["latitude", "longitude"], as_index=False)
        .agg(
            pm25_median=("pm25", "median"),
            n_hours=("pm25", "size"),
        )
    )

    pm25_valid = df["pm25"].dropna()
    pm25_buckets_by_continent = (
        pm25_df.groupby("continent_vi")["pm25"]
        .agg(
            pct_ok=lambda s: float((s <= 15.0).mean() * 100.0),
            pct_mod=lambda s: float(((s > 15.0) & (s <= 35.0)).mean() * 100.0),
            pct_high=lambda s: float((s > 35.0).mean() * 100.0),
        )
        .reindex(CONTINENT_ORDER)
    )
    return EdaSummary(
        n_rows=n_rows,
        n_cols=n_cols,
        n_unique_coords=n_unique_coords,
        dt_min=dt_min,
        dt_max=dt_max,
        n_complete_cols=n_complete,
        n_incomplete_cols=n_incomplete,
        col_stats=col_stats,
        year_counts=year_counts,
        year_continent_counts=year_continent_counts,
        monthly_pm25=monthly_pm25,
        diurnal_pm25=diurnal_pm25,
        diurnal_continent_pm25=diurnal_continent_pm25,
        continent_monthly_pm25=continent_monthly_pm25,
        continent_summary=continent_summary,
        missing_by_continent=missing_by_continent,
        station_pm25_by_continent=station_pm25_by_continent,
        pm25_buckets_by_continent=pm25_buckets_by_continent,
        weather_continent_med=weather_continent_med,
        station_summary=station_summary,
        precip_zero_pct=float((df["precipitation"] == 0).mean() * 100.0),
        solar_zero_pct=float((df["solar_radiation"] == 0).mean() * 100.0),
        weekend_pct=float(df["is_weekend"].mean() * 100.0),
        pm25_gt35_pct=float((pm25_valid > 35).mean() * 100.0),
        pm25_gt100_pct=float((pm25_valid > 100).mean() * 100.0),
        pm25_gt500_count=int((pm25_valid > 500).sum()),
    )


def _setup_mpl_style() -> None:
    """Configure crisp matplotlib defaults aligned with GlobalAirBench_v10.pptx."""
    plt.rcParams.update(
        {
            "font.family": "Arial",
            "font.size": 10,
            "axes.edgecolor": "#A7B8C8",
            "axes.linewidth": 0.8,
            "axes.facecolor": "#FFFFFF",
            "figure.facecolor": HEX_BG,
            "text.color": HEX_NAVY,
            "axes.labelcolor": HEX_NAVY,
            "xtick.color": HEX_SLATE,
            "ytick.color": HEX_SLATE,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "grid.color": "#E5EDF2",
            "grid.linestyle": "-",
            "grid.linewidth": 0.7,
        }
    )


def _chart_missingness(summary: EdaSummary, out_path: Path) -> None:
    """Plot vertical bar chart of overall missingness % for original columns with NULLs (PM2.5, PM10)."""
    miss = (
        summary.col_stats[
            (summary.col_stats["n_null"] > 0) & (~summary.col_stats["col"].isin(LAG_ROLLING_COLS))
        ]
        .sort_values("pct_null", ascending=True)
        .copy()
    )
    colors = [HEX_TEAL if col == "pm25" else HEX_RUST for col in miss["col"]]
    x_labels = [COL_NAMES_VI.get(col, col.upper()) for col in miss["col"]]

    fig, ax = plt.subplots(figsize=(5.5, 4.35), dpi=300)
    bars = ax.bar(x_labels, miss["pct_null"], color=colors, width=0.38, edgecolor="none", zorder=3)
    ax.set_xlim(-0.55, max(1.55, len(miss) - 0.45))
    ax.set_ylim(0, 92)
    ax.grid(axis="y", zorder=0)
    ax.set_axisbelow(True)
    ax.set_ylabel("Tỷ lệ thiếu (% trên 5,82M dòng)", fontsize=9.5, fontweight="bold")
    ax.set_title("Chỉ 2/16 cột gốc có giá trị thiếu", fontsize=10.5, fontweight="bold", loc="left", pad=8)
    ax.tick_params(axis="x", labelsize=10.5)
    ax.tick_params(axis="y", labelsize=9.0)

    for bar, (_, row) in zip(bars, miss.iterrows()):
        pct_str = fmt_dec(row["pct_null"], 2) + "%"
        cnt_str = f"({fmt_dec(row['n_null']/1e6, 2)}M dòng)" if row["n_null"] >= 1_000_000 else f"({fmt_int(row['n_null']//1000)}k dòng)"
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1.8,
            f"{pct_str}\n{cnt_str}",
            va="bottom",
            ha="center",
            fontsize=8.8,
            color=HEX_NAVY,
            fontweight="bold",
        )

    from matplotlib.patches import Patch
    legend_handles = [
        Patch(facecolor=HEX_TEAL, label="Biến mục tiêu (PM2.5)"),
        Patch(facecolor=HEX_RUST, label="Bụi thô bổ sung (PM10)"),
    ]
    ax.legend(handles=legend_handles, loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#D2E0E9", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def _chart_missingness_continent_bar(summary: EdaSummary, out_path: Path) -> None:
    """Plot simple grouped horizontal bar chart of missingness % (PM2.5 vs PM10) across continents."""
    mat = summary.missing_by_continent[POLLUTANT_COLS].sort_values("pm10", ascending=True)
    y = np.arange(len(mat))
    bar_h = 0.34

    fig, ax = plt.subplots(figsize=(6.4, 4.35), dpi=300)
    b1 = ax.barh(y + bar_h / 2, mat["pm25"], height=bar_h, color=HEX_TEAL, label="PM2.5 (mục tiêu)")
    b2 = ax.barh(y - bar_h / 2, mat["pm10"], height=bar_h, color=HEX_RUST, label="PM10 (bụi thô bổ sung)")

    for bars in (b1, b2):
        for bar in bars:
            w = bar.get_width()
            ax.text(w + 1.2, bar.get_y() + bar.get_height() / 2, fmt_dec(w, 1) + "%", va="center", ha="left", fontsize=8.4, fontweight="bold", color=HEX_NAVY)

    ax.set_yticks(y)
    ax.set_yticklabels(list(mat.index), fontsize=9.8, fontweight="bold")
    ax.set_xlim(0, 114)
    ax.set_xlabel("Tỷ lệ thiếu dữ liệu (%)", fontsize=9.5, fontweight="bold")
    ax.set_title("Tỷ lệ thiếu PM2.5 & PM10 theo từng châu lục", fontsize=10.5, fontweight="bold", loc="left", pad=8)
    ax.grid(axis="x", alpha=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", frameon=True, facecolor="#FFFFFF", edgecolor="#D2E0E9", fontsize=8.6)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def _chart_pm25_continent_simple_bar(summary: EdaSummary, out_path: Path) -> None:
    """Plot clean horizontal bar chart of station-median PM2.5 by continent vs WHO 24h guideline (15 ug/m3)."""
    st_pm = summary.station_pm25_by_continent
    meds = (
        st_pm.groupby("continent_vi")["pm25_median"]
        .median()
        .reindex(["Châu Đại Dương", "Bắc Mỹ", "Nam Mỹ", "Châu Âu", "Châu Phi", "Châu Á"])
    )
    colors = [HEX_RUST if val > 15.0 else HEX_TEAL for val in meds.values]
    y = np.arange(len(meds))

    fig, ax = plt.subplots(figsize=(6.05, 3.88), dpi=300)
    bars = ax.barh(y, meds.values, height=0.56, color=colors, edgecolor="none", zorder=3)
    ax.axvline(15.0, color=HEX_RUST, linestyle="--", linewidth=1.4, zorder=4)
    ax.text(15.4, 0.08, "Ngưỡng WHO 24h (15)", fontsize=8.5, fontweight="bold", color=HEX_RUST, va="bottom")

    for bar, val in zip(bars, meds.values):
        ax.text(val + 0.5, bar.get_y() + bar.get_height() / 2, f"{fmt_dec(val, 1)} µg/m³", va="center", ha="left", fontsize=9.0, fontweight="bold", color=HEX_NAVY)

    ax.set_yticks(y)
    ax.set_yticklabels(list(meds.index), fontsize=9.8, fontweight="bold")
    ax.set_xlim(0, 29.0)
    ax.set_xlabel("Mức PM2.5 đại diện giữa các trạm (µg/m³)", fontsize=9.2, fontweight="bold")
    ax.set_title("Mức nền PM2.5 theo châu lục so với chuẩn WHO", fontsize=10.4, fontweight="bold", loc="left", pad=8)
    ax.grid(axis="x", alpha=0.6, zorder=0)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def _chart_pm25_thresholds_bar(summary: EdaSummary, out_path: Path) -> None:
    """Plot simple 100% stacked horizontal bar chart of PM2.5 hours in 3 intuitive WHO/pollution tiers."""
    bk = summary.pm25_buckets_by_continent.reindex(["Châu Đại Dương", "Bắc Mỹ", "Nam Mỹ", "Châu Âu", "Châu Phi", "Châu Á"])
    y = np.arange(len(bk))
    ok = bk["pct_ok"].to_numpy()
    mod = bk["pct_mod"].to_numpy()
    high = bk["pct_high"].to_numpy()

    fig, ax = plt.subplots(figsize=(6.05, 3.88), dpi=300)
    ax.barh(y, ok, height=0.56, color=HEX_TEAL, label="Đạt WHO (≤ 15)")
    ax.barh(y, mod, left=ok, height=0.56, color=HEX_AMBER, label="Trung bình (15–35)")
    ax.barh(y, high, left=ok + mod, height=0.56, color=HEX_RUST, label="Ô nhiễm cao (> 35)")

    for idx in range(len(bk)):
        if ok[idx] >= 12.0:
            ax.text(ok[idx] / 2, idx, fmt_dec(ok[idx], 1) + "%", ha="center", va="center", fontsize=8.3, fontweight="bold", color="#FFFFFF")
        if mod[idx] >= 12.0:
            ax.text(ok[idx] + mod[idx] / 2, idx, fmt_dec(mod[idx], 1) + "%", ha="center", va="center", fontsize=8.3, fontweight="bold", color="#FFFFFF")
        if high[idx] >= 9.0:
            ax.text(ok[idx] + mod[idx] + high[idx] / 2, idx, fmt_dec(high[idx], 1) + "%", ha="center", va="center", fontsize=8.3, fontweight="bold", color="#FFFFFF")

    ax.set_yticks(y)
    ax.set_yticklabels(list(bk.index), fontsize=9.8, fontweight="bold")
    ax.set_xlim(0, 100)
    ax.set_xlabel("Tỷ lệ % số giờ quan trắc hợp lệ", fontsize=9.2, fontweight="bold")
    ax.set_title("Tỷ lệ giờ sạch vs. giờ ô nhiễm cao (> 35 µg/m³)", fontsize=10.4, fontweight="bold", loc="left", pad=8)
    ax.grid(axis="x", alpha=0.45, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3, frameon=True, facecolor="#FFFFFF", edgecolor="#D2E0E9", fontsize=8.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def _chart_yearly_growth(summary: EdaSummary, out_path: Path) -> None:
    """Plot simple vertical bar chart of total hourly rows per year (2020-2026)."""
    yc = summary.year_counts / 1e6
    years = [str(int(y)) for y in yc.index]
    vals = yc.to_numpy()
    colors = [HEX_TEAL if int(y) >= 2024 else "#9BB0C1" for y in yc.index]

    fig, ax = plt.subplots(figsize=(4.45, 4.30), dpi=300)
    bars = ax.bar(years, vals, color=colors, width=0.58, edgecolor="none", zorder=3)
    for bar, v in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.05, fmt_dec(v, 2) + "M", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color=HEX_NAVY)

    ax.set_ylim(0, 2.58)
    ax.set_ylabel("Số dòng dữ liệu (Triệu lượt đo)", fontsize=9.2, fontweight="bold")
    ax.set_xlabel("Năm quan trắc (UTC)", fontsize=9.2, fontweight="bold")
    ax.set_title("Quy mô dữ liệu theo năm (2024–2026: 83,5%)", fontsize=10.2, fontweight="bold", loc="left", pad=8)
    ax.grid(axis="y", alpha=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(labelsize=8.8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def _chart_weather_dist(df: pd.DataFrame, summary: EdaSummary, out_path: Path) -> None:
    """Plot 2x5 distribution grid for the 10 ERA5 meteorology & elevation variables."""
    fig, axes = plt.subplots(2, 5, figsize=(12.2, 4.15), dpi=300)
    stats_map = summary.col_stats.set_index("col")

    # Sample 600k rows for fast smooth histogram rendering while preserving full-dataset stats
    sub = df[WEATHER_COLS].sample(n=min(600_000, len(df)), random_state=42)

    for ax, col in zip(axes.flat, WEATHER_COLS):
        s = sub[col].to_numpy()
        hi_clip = np.quantile(s, 0.995) if col in {"precipitation", "boundary_layer_height", "wind_speed"} else s.max()
        lo_clip = np.quantile(s, 0.005) if col == "pressure" else s.min()
        s_plot = s[(s >= lo_clip) & (s <= hi_clip)]

        bar_color = HEX_TEAL if col != "elevation" else HEX_AMBER
        ax.hist(s_plot, bins=32, color=bar_color, alpha=0.82, edgecolor="#FFFFFF", linewidth=0.35)
        med = stats_map.loc[col, "median"]
        ax.axvline(med, color=HEX_NAVY, linestyle="--", linewidth=1.2)

        ax.set_title(COL_LABELS_VI[col], fontsize=9.2, fontweight="bold", pad=4)
        ax.text(
            0.97,
            0.92,
            f"Med: {fmt_dec(med, 1)}",
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=7.5,
            fontweight="bold",
            color=HEX_NAVY,
            bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFFFFF", edgecolor="#D2E0E9", alpha=0.9),
        )
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/1000:.0f}k" if x >= 1000 else f"{int(x)}"))
        ax.tick_params(labelsize=7.5)
        ax.grid(axis="y", alpha=0.5)

    fig.tight_layout()
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def _chart_temporal_diurnal(summary: EdaSummary, out_path: Path) -> None:
    """Plot yearly volume stacked by continent and diurnal PM2.5 lines by continent."""
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.1, 4.55), dpi=300)

    # Top panel: Yearly rows stacked by continent
    yc = summary.year_continent_counts
    years = yc.index.astype(str)
    color_map = {c: col for c, col, _, _, _ in CONTINENT_STYLES}
    stack_order = ["Châu Âu", "Châu Á", "Bắc Mỹ", "Châu Phi", "Châu Đại Dương", "Nam Mỹ"]
    bottom = np.zeros(len(years))
    for cont in stack_order:
        vals = yc[cont].to_numpy() if cont in yc.columns else np.zeros(len(years))
        ax1.bar(years, vals, bottom=bottom, width=0.58, color=color_map[cont], alpha=0.90, label=cont)
        bottom += vals

    ax1.set_ylim(0, max(bottom) * 1.25)
    ax1.set_ylabel("Triệu lượt đo", fontsize=9, fontweight="bold")
    ax1.set_title("Số lượng dữ liệu theo năm & châu lục (2020–2026)", fontsize=10, fontweight="bold", loc="left", pad=6)
    ax1.grid(axis="y", alpha=0.6)
    ax1.tick_params(labelsize=8.5)
    for idx, total in enumerate(bottom):
        ax1.text(idx, total + 0.05, fmt_dec(total, 2) + "M", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=HEX_NAVY)
    ax1.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#D2E0E9", fontsize=6.8, ncol=2)

    # Bottom panel: Diurnal PM2.5 by continent (station-level medians)
    dc = summary.diurnal_continent_pm25
    for cont, col, ls, lw, _ in CONTINENT_STYLES:
        if cont in dc.columns:
            ax2.plot(dc.index, dc[cont], color=col, linestyle=ls, linewidth=lw, label=cont)

    ax2.set_xticks(range(0, 24, 3))
    ax2.set_xlim(0, 23)
    ax2.set_ylim(0, 35)
    ax2.set_xlabel("Giờ địa phương (0–23h)", fontsize=9, fontweight="bold")
    ax2.set_ylabel("Trung vị PM2.5 trạm (µg/m³)", fontsize=9, fontweight="bold")
    ax2.set_title("Chu kỳ ngày đêm của PM2.5 tách theo châu lục (trung vị từng trạm)", fontsize=9.8, fontweight="bold", loc="left", pad=6)
    ax2.grid(True, alpha=0.6)
    ax2.tick_params(labelsize=8.5)
    ax2.legend(fontsize=6.8, loc="upper center", frameon=True, facecolor="#FFFFFF", edgecolor="#D2E0E9", ncol=3)

    fig.tight_layout(h_pad=1.2)
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def _load_world_polygons(geojson_path: Path) -> list[np.ndarray]:
    """Load outer land/country polygon rings from Natural Earth GeoJSON."""
    import json

    if not geojson_path.exists():
        import urllib.request

        url = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson"
        geojson_path.write_bytes(urllib.request.urlopen(url, timeout=15).read())

    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    rings: list[np.ndarray] = []
    for feat in data.get("features", []):
        props = feat.get("properties", {})
        if props.get("ADM0_A3") == "ATA":
            continue
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        if gtype == "Polygon" and coords:
            rings.append(np.asarray(coords[0], dtype=float))
        elif gtype == "MultiPolygon":
            for poly in coords:
                if poly:
                    rings.append(np.asarray(poly[0], dtype=float))
    return rings


def _chart_spatial_stations(summary: EdaSummary, out_path: Path) -> None:
    """Plot world map of the 456 unique station coordinates colored by median PM2.5."""
    from matplotlib.collections import PolyCollection

    st = summary.station_summary.dropna(subset=["pm25_median"]).copy()
    rings = _load_world_polygons(SOURCE_ASSETS_DIR / "world_countries_110m.geojson")

    fig, ax = plt.subplots(figsize=(6.2, 4.0), dpi=300)
    ax.set_facecolor("#EAF3F8")

    land_poly = PolyCollection(
        rings,
        facecolor="#E1E8EE",
        edgecolor="#B8C7D4",
        linewidth=0.45,
        zorder=1,
    )
    ax.add_collection(land_poly)

    ax.axhline(0, color="#B0C4D0", linewidth=0.65, linestyle="--", alpha=0.75, zorder=2)
    ax.axvline(0, color="#B0C4D0", linewidth=0.65, linestyle="--", alpha=0.75, zorder=2)
    sc = ax.scatter(
        st["longitude"],
        st["latitude"],
        c=np.clip(st["pm25_median"], 0, 60),
        cmap="YlOrRd",
        s=np.clip(np.sqrt(st["n_hours"]) * 0.24, 16, 70),
        alpha=0.90,
        edgecolors=HEX_NAVY,
        linewidths=0.4,
        zorder=4,
    )
    cbar = fig.colorbar(sc, ax=ax, orientation="horizontal", fraction=0.055, pad=0.08, aspect=34)
    cbar.set_label("Trung vị PM2.5 trạm (µg/m³, cắt ngưỡng 60)", fontsize=8.5, fontweight="bold")
    cbar.ax.tick_params(labelsize=8)

    ax.set_xlim(-155, 178)
    ax.set_ylim(-56, 75)
    ax.set_aspect(1.25, adjustable="box")
    ax.set_xticks([-120, -60, 0, 60, 120])
    ax.set_xticklabels(["120°W", "60°W", "0°", "60°E", "120°E"], fontsize=8)
    ax.set_yticks([-40, -20, 0, 20, 40, 60])
    ax.set_yticklabels(["40°S", "20°S", "0°", "20°N", "40°N", "60°N"], fontsize=8)
    ax.set_title(f"Bản đồ phân bố {summary.n_unique_coords} tọa độ trạm trên thế giới", fontsize=10.5, fontweight="bold", loc="left", pad=8)
    ax.spines["top"].set_visible(True)
    ax.spines["right"].set_visible(True)
    ax.spines["top"].set_color("#C2D0DA")
    ax.spines["right"].set_color("#C2D0DA")
    ax.spines["left"].set_color("#C2D0DA")
    ax.spines["bottom"].set_color("#C2D0DA")

    n_north = int((summary.station_summary["latitude"] >= 0).sum())
    pct_north = n_north / len(summary.station_summary) * 100.0
    ax.text(
        0.02,
        0.05,
        f"Bắc bán cầu: {n_north}/{len(summary.station_summary)} ({fmt_dec(pct_north, 1)}%)",
        transform=ax.transAxes,
        fontsize=8,
        fontweight="bold",
        color=HEX_NAVY,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFFFFF", edgecolor="#D2E0E9", alpha=0.92),
        zorder=5,
    )

    fig.tight_layout()
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def _chart_pm25_timeline(summary: EdaSummary, out_path: Path) -> None:
    """Plot monthly PM2.5 multi-line chart by continent using station-level medians."""
    import matplotlib.dates as mdates

    cm = summary.continent_monthly_pm25
    cm_valid = cm[cm["n_stations"] >= 3].copy()
    full_months = summary.monthly_pm25["month_ts"]

    continent_styles = [
        ("Châu Á", HEX_RUST, "-", 2.4, "o"),
        ("Châu Phi", HEX_AMBER, "-", 2.0, "s"),
        ("Châu Âu", HEX_TEAL, "-", 1.9, "^"),
        ("Nam Mỹ", "#6B5B95", "-", 1.8, "D"),
        ("Bắc Mỹ", HEX_NAVY, "--", 1.7, "v"),
        ("Châu Đại Dương", "#4F9D69", "--", 1.7, "P"),
    ]

    fig, ax = plt.subplots(figsize=(7.65, 4.30), dpi=300)

    for yr in range(2021, 2027):
        ax.axvline(pd.Timestamp(f"{yr}-01-01"), color="#E2EBF2", linewidth=0.9, zorder=1)

    ax.axvspan(pd.Timestamp("2022-06-20"), pd.Timestamp("2022-08-25"), color="#FCEEEB", alpha=0.65, zorder=1)
    ax.text(
        pd.Timestamp("2022-07-23"),
        78,
        "07–08/2022\nKhông có PM2.5",
        ha="center",
        va="center",
        fontsize=8.0,
        color=HEX_RUST,
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFFFFF", edgecolor="#E6B8AE", alpha=0.92),
        zorder=5,
    )

    for cont, col, ls, lw, mk in continent_styles:
        sub = cm_valid[cm_valid["continent_vi"] == cont].set_index("month_ts")["pm25_med"].reindex(full_months)
        ax.plot(
            full_months,
            sub.values,
            color=col,
            linestyle=ls,
            linewidth=lw,
            marker=mk,
            markersize=2.6,
            alpha=0.92,
            label=cont,
            zorder=4 if cont in ("Châu Á", "Châu Phi") else 3,
        )

    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
    ax.xaxis.set_minor_locator(mdates.MonthLocator(bymonth=[7]))
    ax.set_xlim(pd.Timestamp("2019-12-01"), pd.Timestamp("2026-12-15"))
    ax.set_ylim(0, 98)
    ax.set_ylabel("Trung vị PM2.5 giữa các trạm (µg/m³)", fontsize=10, fontweight="bold")
    ax.set_xlabel("Thời gian theo tháng (UTC)", fontsize=10, fontweight="bold")
    ax.set_title("Diễn biến PM2.5 theo châu lục (01/2020 – 11/2026)", fontsize=10.5, fontweight="bold", loc="left", pad=8)
    ax.grid(axis="y", alpha=0.6, zorder=0)
    ax.tick_params(labelsize=8.8)
    ax.legend(loc="upper right", frameon=True, facecolor="#FFFFFF", edgecolor="#D2E0E9", fontsize=8.3, ncol=3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def _chart_continent_coverage(summary: EdaSummary, out_path: Path) -> None:
    """Plot simple 2-metric grouped horizontal bars comparing station count % and row share % by continent."""
    cs = summary.continent_summary.sort_values("n_rows", ascending=True).reset_index(drop=True)
    y = np.arange(len(cs))
    bar_h = 0.34

    fig, ax = plt.subplots(figsize=(5.95, 4.32), dpi=300)
    b1 = ax.barh(y + bar_h / 2, cs["pct_coords"], height=bar_h, color=HEX_NAVY, label=f"Tỷ trọng số trạm (% / {fmt_int(summary.n_unique_coords)} tọa độ)")
    b2 = ax.barh(y - bar_h / 2, cs["pct_rows"], height=bar_h, color=HEX_TEAL, label="Tỷ trọng dữ liệu giờ (% / 5,82M dòng)")

    for bars in (b1, b2):
        for bar in bars:
            w = bar.get_width()
            ax.text(w + 0.9, bar.get_y() + bar.get_height() / 2, fmt_dec(w, 1) + "%", va="center", ha="left", fontsize=8.4, fontweight="bold", color=HEX_NAVY)

    ax.set_yticks(y)
    ax.set_yticklabels(cs["continent_vi"], fontsize=9.8, fontweight="bold")
    ax.set_xlim(0, 56)
    ax.set_xlabel("Tỷ trọng toàn cầu (%)", fontsize=9.4, fontweight="bold")
    ax.set_title("Đóng góp số trạm & dung lượng theo châu lục", fontsize=10.5, fontweight="bold", loc="left", pad=8)
    ax.grid(axis="x", alpha=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", frameon=True, facecolor="#FFFFFF", edgecolor="#D2E0E9", fontsize=8.4)

    fig.tight_layout()
    fig.savefig(out_path, dpi=300, facecolor=HEX_BG)
    plt.close(fig)


def generate_all_charts(df: pd.DataFrame, summary: EdaSummary) -> dict[str, Path]:
    """Generate the core simple EDA figures for the 4 streamlined EDA slides."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    _setup_mpl_style()
    paths = {
        "missingness": ASSETS_DIR / "missingness_bar.png",
        "missingness_bar_cont": ASSETS_DIR / "missingness_continent_bar.png",
        "spatial": ASSETS_DIR / "spatial_stations.png",
        "continent_cov": ASSETS_DIR / "continent_coverage.png",
        "pm25_cont_bar": ASSETS_DIR / "pm25_continent_bar.png",
        "pm25_thresholds": ASSETS_DIR / "pm25_thresholds_bar.png",
        "yearly_growth": ASSETS_DIR / "yearly_growth.png",
        "pm25_timeline": ASSETS_DIR / "pm25_timeline.png",
    }
    _chart_missingness(summary, paths["missingness"])
    _chart_missingness_continent_bar(summary, paths["missingness_bar_cont"])
    _chart_spatial_stations(summary, paths["spatial"])
    _chart_continent_coverage(summary, paths["continent_cov"])
    _chart_pm25_continent_simple_bar(summary, paths["pm25_cont_bar"])
    _chart_pm25_thresholds_bar(summary, paths["pm25_thresholds"])
    _chart_yearly_growth(summary, paths["yearly_growth"])
    _chart_pm25_timeline(summary, paths["pm25_timeline"])
    return paths


# ---------------------------------------------------------------------------
# PPTX Helper Primitives
# ---------------------------------------------------------------------------
def set_slide_bg(slide, color: RGBColor = C_BG) -> None:
    """Set solid background color on a slide."""
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: RGBColor | None = None,
    line_color: RGBColor | None = None,
    line_width_pt: float = 1.0,
    shape_type: MSO_SHAPE = MSO_SHAPE.RECTANGLE,
):
    """Add a styled rectangle or rounded rectangle shape."""
    shape = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    if fill_color is not None:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill_color
    else:
        shape.fill.background()

    if line_color is not None:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_width_pt)
    else:
        shape.line.fill.background()
    return shape


def add_divider(slide, left: float, top: float, width: float = 12.23, height: float = 0.015, color: RGBColor = C_LINE_LIGHT):
    """Draw a thin horizontal divider bar matching GlobalAirBench_v10.pptx."""
    return add_rect(slide, left, top, width, height, fill_color=color, line_color=None)


def add_vdivider(slide, left: float, top: float, height: float, color: RGBColor = C_LINE_MED):
    """Draw a thin vertical divider bar."""
    return add_rect(slide, left, top, 0.015, height, fill_color=color, line_color=None)


def add_textbox(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str = "",
    font_size: float = 14.0,
    bold: bool = False,
    color: RGBColor = C_NAVY,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.15,
):
    """Add a single-style text box with zero default padding issues."""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    run.font.name = FONT_NAME
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_paragraphs(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: Iterable[tuple[str, float, bool, RGBColor]],
    space_after_pt: float = 4.0,
    line_spacing: float = 1.15,
):
    """Add a multi-paragraph text box where each tuple is (text, font_size, bold, color)."""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (txt, size, is_bold, col) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after_pt)
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = txt
        r.font.name = FONT_NAME
        r.font.size = Pt(size)
        r.font.bold = is_bold
        r.font.color.rgb = col
    return tb


def add_rich_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    bullets: Iterable[tuple[str, str]],
    font_size: float = 11.5,
    lead_color: RGBColor = C_NAVY,
    body_color: RGBColor = C_NAVY,
    space_after_pt: float = 7.0,
    line_spacing: float = 1.2,
):
    """Add scannable bullets formatted as '• <bold lead> <regular detail>'."""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, detail) in enumerate(bullets):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after_pt)
        p.line_spacing = line_spacing

        r_lead = p.add_run()
        r_lead.text = f"• {lead} " if lead else "• "
        r_lead.font.name = FONT_NAME
        r_lead.font.size = Pt(font_size)
        r_lead.font.bold = True
        r_lead.font.color.rgb = lead_color

        if detail:
            r_body = p.add_run()
            r_body.text = detail
            r_body.font.name = FONT_NAME
            r_body.font.size = Pt(font_size)
            r_body.font.bold = False
            r_body.font.color.rgb = body_color
    return tb


def add_notes(slide, text: str) -> None:
    """Attach speaker notes so full technical context stays available off-slide."""
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = text.strip()


def add_chrome(
    slide,
    kicker: str,
    title: str,
    slide_num: int,
    footnote: str = "",
    takeaway_label: str | None = None,
    takeaway_text: str | None = None,
) -> None:
    """Render the standard GlobalAirBench_v10.pptx slide header, footer, and optional takeaway strip."""
    set_slide_bg(slide, C_BG)
    # Left teal pill & kicker
    add_rect(slide, 0.48, 0.39, 0.06, 0.27, fill_color=C_TEAL)
    add_textbox(slide, 0.64, 0.36, 9.70, 0.32, kicker, font_size=13.0, bold=True, color=C_TEAL)
    add_textbox(slide, 10.38, 0.36, 2.46, 0.30, "GlobalAirBench", font_size=10.0, bold=True, color=C_SLATE, align=PP_ALIGN.RIGHT)
    # Title
    add_textbox(slide, 0.55, 0.80, 12.25, 0.96, title, font_size=28.0, bold=True, color=C_NAVY, valign=MSO_ANCHOR.MIDDLE)
    add_divider(slide, 0.55, 1.86)

    # Takeaway strip
    if takeaway_label and takeaway_text:
        add_divider(slide, 0.55, 6.47, color=C_LINE_MED)
        add_textbox(slide, 0.58, 6.57, 1.48, 0.32, takeaway_label, font_size=11.0, bold=True, color=C_TEAL)
        add_textbox(slide, 2.12, 6.53, 10.65, 0.42, takeaway_text, font_size=14.0, bold=True, color=C_NAVY)

    # Footer
    add_divider(slide, 0.55, 7.04)
    if footnote:
        add_textbox(slide, 0.55, 7.10, 10.10, 0.26, footnote, font_size=10.0, bold=False, color=C_SLATE)
    add_textbox(slide, 10.80, 7.10, 1.98, 0.26, f"{slide_num:02d} / {TOTAL_SLIDES:02d}", font_size=10.0, bold=False, color=C_SLATE, align=PP_ALIGN.RIGHT)


def add_table_styled(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    font_size: float = 10.5,
    header_size: float = 10.5,
) -> None:
    """Create a clean flat table matching GlobalAirBench_v10.pptx header/cell styling."""
    table_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = table_shape.table
    for idx, w in enumerate(col_widths):
        tbl.columns[idx].width = Inches(w)

    def _style_cell(cell, text: str, bg: RGBColor, fg: RGBColor, size: float, bold: bool, align: PP_ALIGN) -> None:
        cell.fill.solid()
        cell.fill.fore_color.rgb = bg
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.08)
        cell.margin_right = Inches(0.08)
        cell.margin_top = Inches(0.04)
        cell.margin_bottom = Inches(0.04)
        tf = cell.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = align
        r = p.add_run()
        r.text = text
        r.font.name = FONT_NAME
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = fg

    for j, h in enumerate(headers):
        _style_cell(tbl.cell(0, j), h, C_FILL_HEADER, C_NAVY, header_size, True, PP_ALIGN.LEFT)

    for i, row in enumerate(rows, start=1):
        bg = C_WHITE if i % 2 == 1 else RGBColor(246, 249, 252)
        for j, val in enumerate(row):
            _style_cell(tbl.cell(i, j), val, bg, C_NAVY, font_size, j == 0, PP_ALIGN.LEFT)


# ---------------------------------------------------------------------------
# Slide Builders (1 to 10)
# ---------------------------------------------------------------------------
def build_slide_01_cover(prs: Presentation, summary: EdaSummary) -> None:
    """Slide 1: Cover page with dataset KPI cards."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_BG)

    # Top dark navy hero band matching Slide 1 palette
    add_rect(slide, 0.0, 0.0, SLIDE_W, 4.35, fill_color=C_NAVY)
    add_rect(slide, 0.65, 0.55, 0.08, 0.32, fill_color=C_TEAL_LIGHT)
    add_textbox(slide, 0.85, 0.55, 11.5, 0.34, "GLOBALAIRBENCH V2  /  KHÁM PHÁ DỮ LIỆU (EDA)", font_size=13.5, bold=True, color=C_TEAL_LIGHT)
    add_textbox(slide, 0.65, 1.25, 12.0, 0.90, "Nguồn dữ liệu & Phân tích khám phá (EDA)", font_size=36.0, bold=True, color=C_WHITE, line_spacing=1.12)
    add_textbox(
        slide,
        0.65,
        2.38,
        11.8,
        0.75,
        "Tổng quan bộ dữ liệu chất lượng không khí & khí tượng toàn cầu theo giờ",
        font_size=18.0,
        bold=False,
        color=RGBColor(199, 220, 232),
        line_spacing=1.25,
    )

    # 4 KPI Cards on light canvas (basic overview only; 16 original columns excluding 9 pipeline-derived features)
    n_orig_cols = len(OPENAQ_COLS) + len(WEATHER_COLS)
    kpis = [
        ("QUY MÔ DỮ LIỆU", fmt_int(summary.n_rows), "Lượt đo theo giờ tại các trạm", C_TEAL),
        ("TRƯỜNG DỮ LIỆU", f"{n_orig_cols} cột gốc", f"{len(OPENAQ_COLS)} OpenAQ · {len(WEATHER_COLS)} ERA5", C_NAVY),
        ("PHẠM VI", "6 châu lục", "Quan trắc chất lượng không khí", C_TEAL),
        ("THỜI GIAN", "2020 – 2026", "01/2020 → 11/2026 (UTC)", C_AMBER),
    ]
    card_w, gap, start_x, y = 2.86, 0.22, 0.65, 4.75
    for idx, (lbl, val, sub, accent) in enumerate(kpis):
        x = start_x + idx * (card_w + gap)
        add_rect(slide, x, y, card_w, 2.05, fill_color=C_WHITE, line_color=C_LINE_LIGHT, line_width_pt=1.0)
        add_rect(slide, x, y, card_w, 0.07, fill_color=accent)
        add_textbox(slide, x + 0.18, y + 0.22, card_w - 0.36, 0.28, lbl, font_size=10.5, bold=True, color=C_SLATE)
        add_textbox(slide, x + 0.18, y + 0.62, card_w - 0.36, 0.56, val, font_size=26.0, bold=True, color=accent)
        add_textbox(slide, x + 0.18, y + 1.32, card_w - 0.36, 0.54, sub, font_size=12.5, bold=False, color=C_NAVY)

    add_notes(
        slide,
        f"Tổng quan bảng chính global_air_quality_v5.parquet: {fmt_int(summary.n_rows)} lượt đo theo giờ ({summary.n_cols} cột tổng = 16 cột gốc + 9 cột tự tính trong pipeline) "
        f"tại 457 trạm (station_id) trên {fmt_int(summary.n_unique_coords)} tọa độ duy nhất trong khoảng 01/01/2020 00:00 → 30/11/2026 23:00 UTC.\n"
        "Giải thích 456 tọa độ vs 457 trạm: có 455 tọa độ đặt 1 trạm và duy nhất 1 tọa độ tại Quito, Ecuador "
        "(-0,161685, -78,480645) có 2 station_id OpenAQ khác nhau đặt trùng vị trí (trùng 879 giờ = 1.758 dòng).",
    )


def build_slide_02_sources_overview(prs: Presentation) -> None:
    """Slide 2: 2-column overview of the two main data sources (OpenAQ & ERA5)."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(
        slide,
        kicker="PHẦN 01  /  NGUỒN DỮ LIỆU CHÍNH",
        title="Hai nguồn dữ liệu chính tạo nên GlobalAirBench V2",
        slide_num=2,
    )

    cols = [
        {
            "tag": "01 / QUAN TRẮC THỰC TẾ",
            "title": "OpenAQ",
            "subtitle": "Dữ liệu cảm biến (sensor) tại trạm",
            "bullets": [
                ("Nguồn gốc:", "Đo trực tiếp từ sensor tại các trạm quan trắc thực tế."),
                ("Dữ liệu:", "Mã trạm (station_id), tọa độ, giờ UTC cùng 2 chỉ số bụi (PM2.5, PM10)."),
                ("Đặc điểm:", "Phản ánh quan trắc thực tế; PM2.5 gần như đủ, PM10 thiếu nhiều ngoài Châu Âu."),
            ],
            "note": "→ 6 cột: Mã trạm, tọa độ, giờ UTC, PM2.5 & PM10",
            "fill": C_FILL_OPENAQ,
            "accent": C_TEAL,
        },
        {
            "tag": "02 / MÔ HÌNH TÁI PHÂN TÍCH",
            "title": "ERA5 (ECMWF)",
            "subtitle": "Tái lập khí tượng theo định luật vật lý",
            "bullets": [
                ("Đầu vào:", "Thu thập số liệu từ các trạm quan trắc thực tế."),
                ("Cơ chế:", "Chạy mô hình tuân thủ định luật vật lý để dự đoán tại từng vị trí."),
                ("Dữ liệu:", "9 biến khí tượng & độ cao địa hình, phủ đủ 100%."),
            ],
            "note": "→ 10 cột: 9 biến khí tượng & độ cao địa hình",
            "fill": C_FILL_ERA5,
            "accent": C_NAVY,
        },
    ]

    x_positions = [0.62, 6.89]
    w = 5.82
    for x, c in zip(x_positions, cols):
        add_rect(slide, x, 2.14, w, 0.05, fill_color=c["accent"])
        add_textbox(slide, x, 2.26, w, 0.28, c["tag"], font_size=11.5, bold=True, color=c["accent"])
        add_textbox(slide, x, 2.58, w, 0.46, c["title"], font_size=26.0, bold=True, color=C_NAVY)
        add_textbox(slide, x, 3.08, w, 0.30, c["subtitle"], font_size=14.0, bold=True, color=C_TEAL)
        add_rect(slide, x, 3.48, w, 2.55, fill_color=c["fill"], line_color=C_LINE_LIGHT)
        add_rich_bullets(
            slide,
            x + 0.24,
            3.70,
            w - 0.48,
            2.20,
            c["bullets"],
            font_size=13.5,
            space_after_pt=16.0,
            line_spacing=1.28,
        )
        add_textbox(slide, x, 6.16, w, 0.45, c["note"], font_size=12.5, bold=True, color=C_SLATE)

    add_notes(
        slide,
        "Chi tiết kỹ thuật hậu trường (dành cho phần hỏi đáp):\n"
        "- OpenAQ tổng hợp từ kho S3 Archive, dữ liệu gộp 1 phút và OpenAQ API v3 (01/01/2020 → 30/11/2026 UTC).\n"
        "- ERA5 (ECMWF) được lấy qua kênh Open-Meteo (weather_model='era5') và lưới Earthmover 0,25° cùng các bản backfill cho lượng mưa, bức xạ & BLH.\n"
        "- Pipeline tính thêm 4 cột lịch (local_hour, day_of_week, month, is_weekend) và 5 cột lịch sử PM2.5 (lag 1/3/6/24h, rolling 24h).",
    )


def build_slide_03_source_columns_detail(prs: Presentation) -> None:
    """Slide 3 (becomes Slide 11): Key fields among the 16 original columns (excluding 9 pipeline-derived features)."""
    n_orig_cols = len(OPENAQ_COLS) + len(WEATHER_COLS)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(
        slide,
        kicker="PHẦN 01  /  CÁC TRƯỜNG DỮ LIỆU CHÍNH",
        title="Các trường dữ liệu chính từ OpenAQ và ERA5",
        slide_num=3,
        footnote=f"Tổng hợp từ {n_orig_cols} cột gốc ({len(OPENAQ_COLS)} OpenAQ + {len(WEATHER_COLS)} ERA5), chưa tính 9 cột tự tạo trong pipeline (tổng 25 cột).",
    )

    rows = [
        ["Định danh & Thời gian", "Mã trạm (station_id), Vĩ độ, Kinh độ, Giờ đo UTC", "OpenAQ", "Định danh từng trạm, vị trí và thời điểm đo"],
        ["Biến mục tiêu", "Nồng độ bụi mịn PM2.5 (µg/m³)", "OpenAQ", "Chỉ số chính cần dự báo (đo trực tiếp)"],
        ["Chỉ số bụi bổ sung", "Nồng độ bụi thô PM10 (µg/m³)", "OpenAQ", "Hạt bụi thô đo cùng tại trạm (bên cạnh PM2.5)"],
        ["Khí tượng cốt lõi", "Nhiệt độ, Độ ẩm, Tốc độ gió, Chiều cao lớp biên", "ERA5", "Ảnh hưởng trực tiếp đến phát tán và giữ bụi"],
        ["Khí tượng & Địa hình", "Lượng mưa, Bức xạ mặt trời, Áp suất, Độ cao địa hình", "ERA5", "Mưa rửa trôi bụi, nắng và độ cao khu vực"],
    ]
    add_table_styled(
        slide,
        left=0.58,
        top=2.12,
        width=12.18,
        height=4.30,
        headers=["Nhóm thông tin", "Các trường chính", "Nguồn gốc", "Vai trò"],
        rows=rows,
        col_widths=[2.25, 4.15, 1.80, 3.98],
        font_size=11.8,
        header_size=12.0,
    )

    add_notes(
        slide,
        f"Danh sách đầy đủ {n_orig_cols} cột gốc trên bảng 25 cột (chưa tính 9 cột tự sinh trong pipeline):\n"
        "- OpenAQ (6 cột): mã trạm (station_id), vĩ độ, kinh độ, giờ đo UTC, PM2.5, PM10.\n"
        "- ERA5 (10 cột): độ cao địa hình, nhiệt độ, độ ẩm, tốc độ gió, hướng gió, lượng mưa, áp suất, bức xạ mặt trời, chiều cao lớp biên, mây che phủ.\n"
        "- 9 cột tự tính trong pipeline (không đếm ở đây): 4 cột lịch (local_hour, day_of_week, month, is_weekend) & 5 cột trễ/trung bình trượt PM2.5.",
    )


def build_slide_04_lineage_mapping(prs: Presentation, summary: EdaSummary) -> None:
    """Slide 4 (becomes Slide 12): How OpenAQ stations map to ERA5 grid points and join by (station_id, UTC hour)."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(
        slide,
        kicker="PHẦN 01  /  CÁCH GHÉP NGUỒN DỮ LIỆU",
        title="Cách ánh xạ trạm và ghép nối dữ liệu từ hai nguồn",
        slide_num=4,
        footnote=f"Chỉ giữ những giờ có ít nhất 1 chỉ số bụi (PM2.5 hoặc PM10) được đo ({fmt_int(summary.n_rows)} lượt đo tại 457 trạm).",
    )

    steps = [
        (
            "BƯỚC 1 · LẤY MỐC TRẠM & GIỜ",
            "Chuẩn bị bảng đo OpenAQ",
            C_FILL_OPENAQ,
            C_TEAL,
            [
                ("Mã & Vị trí:", "Ghi nhận mã trạm (station_id) cùng tọa độ (vĩ độ, kinh độ)."),
                ("Thời gian:", "Gom số đo PM2.5 và PM10 của từng trạm theo mốc giờ chuẩn UTC."),
            ],
        ),
        (
            "BƯỚC 2 · ÁNH XẠ VỊ TRÍ (MAPPING)",
            "Tìm ô lưới ERA5 gần trạm nhất",
            C_FILL_ERA5,
            C_NAVY,
            [
                ("Chọn điểm lưới:", "Từ tọa độ trạm, chọn điểm lưới ERA5 (0,25°) nằm gần nhất."),
                ("Gắn mã trạm:", "Gán dữ liệu thời tiết của điểm lưới đó cho từng station_id."),
            ],
        ),
        (
            "BƯỚC 3 · NỐI HAI BẢNG DỮ LIỆU",
            "Khớp theo cùng trạm và cùng giờ",
            C_FILL_DERIVED,
            C_AMBER,
            [
                ("Nối bảng:", "Dựa vào cặp (Mã trạm, Giờ UTC) để gắn 10 biến thời tiết vào dòng đo."),
                ("Kết quả:", "Mỗi dòng giữ đủ PM2.5, PM10 thực đo + thời tiết tại đúng giờ đó."),
            ],
        ),
    ]

    x_positions = [0.58, 4.82, 9.06]
    cw = 3.70
    for idx, (x, (tag, sub, bg, acc, bullets)) in enumerate(zip(x_positions, steps)):
        add_rect(slide, x, 2.08, cw, 0.05, fill_color=acc)
        add_textbox(slide, x, 2.18, cw, 0.26, tag, font_size=10.5, bold=True, color=acc)
        add_textbox(slide, x, 2.46, cw, 0.34, sub, font_size=14.0, bold=True, color=C_NAVY)
        add_rect(slide, x, 2.86, cw, 2.05, fill_color=bg, line_color=C_LINE_LIGHT)
        add_rich_bullets(
            slide,
            x + 0.14,
            3.02,
            cw - 0.28,
            1.78,
            bullets,
            font_size=11.8,
            space_after_pt=12.0,
            line_spacing=1.24,
        )
        if idx < 2:
            add_textbox(slide, x + cw + 0.05, 3.65, 0.44, 0.44, "→", font_size=22.0, bold=True, color=C_TEAL, align=PP_ALIGN.CENTER)

    # Bottom concrete illustration (Hanoi station example)
    add_textbox(slide, 0.58, 5.10, 12.18, 0.28, "VÍ DỤ MINH HỌA CÁCH GHÉP 1 DÒNG DỮ LIỆU (TRẠM HÀ NỘI)", font_size=11.0, bold=True, color=C_TEAL)
    add_rect(slide, 0.58, 5.42, 12.18, 1.24, fill_color=C_WHITE, line_color=C_LINE_MED)

    example_boxes = [
        (0.78, 3.45, C_FILL_OPENAQ, C_TEAL, "1. Dữ liệu trạm OpenAQ", "Vị trí: 21,02°N, 105,82°E · 03:00 UTC\nĐo được: PM2.5 = 36 µg/m³"),
        (4.75, 3.55, C_FILL_ERA5, C_NAVY, "2. Ô lưới ERA5 gần nhất", "Tọa độ lưới: 21,00°N, 105,75°E · 03:00 UTC\nThời tiết: 24°C, gió 2,1 m/s, ..."),
        (8.82, 3.74, RGBColor(253, 246, 238), C_AMBER, "3. Dòng dữ liệu sau khi nối", "Trạm Hà Nội · 03:00 UTC\nPM2.5 = 36 + 10 biến thời tiết"),
    ]
    for bx, bw, bbg, bacc, btitle, bsub in example_boxes:
        add_rect(slide, bx, 5.56, bw, 0.96, fill_color=bbg, line_color=bacc, line_width_pt=1.0)
        add_textbox(slide, bx + 0.12, 5.62, bw - 0.24, 0.26, btitle, font_size=11.2, bold=True, color=bacc)
        add_textbox(slide, bx + 0.12, 5.90, bw - 0.24, 0.56, bsub, font_size=10.3, bold=False, color=C_NAVY, line_spacing=1.18)

    add_textbox(slide, 4.28, 5.82, 0.42, 0.42, "+", font_size=20.0, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER)
    add_textbox(slide, 8.35, 5.82, 0.42, 0.42, "=", font_size=20.0, bold=True, color=C_TEAL, align=PP_ALIGN.CENTER)

    add_notes(
        slide,
        "Chi tiết mapping:\n"
        "- Bảng quan trắc OpenAQ lấy mốc giờ kết thúc khoảng đo UTC [02:00, 03:00) gắn nhãn 03:00 UTC, ghép với nhiệt độ ERA5 lúc 03:00 UTC và lượng mưa/bức xạ tích lũy giờ kết thúc 03:00 UTC.\n"
        "- Tọa độ điểm lưới ERA5 gần nhất được lưu truy vết trong metadata (weather_grid_latitude/longitude ở bản đầy đủ).\n"
        "- Nếu thiếu một số biến khí tượng (mưa, bức xạ, chiều cao lớp biên), các bản bổ sung cũng ghép theo đúng cặp (Mã trạm, Giờ UTC).",
    )


def build_slide_05_missingness(prs: Presentation, summary: EdaSummary, chart_path: Path, cont_bar_path: Path) -> None:
    """Slide 5 (becomes Slide 13): Overall missingness bar + simple grouped bar chart by continent."""
    stats = summary.col_stats.set_index("col")
    pm25_miss = stats.loc["pm25", "pct_null"]
    pm10_miss = stats.loc["pm10", "pct_null"]
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(
        slide,
        kicker="PHẦN 02  /  EDA: DỮ LIỆU THIẾU (MISSING DATA)",
        title="PM2.5 gần như đầy đủ (96,8%); chỉ PM10 thiếu nhiều ngoài Châu Âu",
        slide_num=5,
        footnote=f"Tính trên {fmt_int(summary.n_rows)} lượt đo; 14/16 cột gốc còn lại (mã trạm, tọa độ, thời gian, 10 biến ERA5) đầy đủ 100%.",
        takeaway_label="NHẬN XÉT",
        takeaway_text=f"PM2.5 chỉ thiếu {fmt_dec(pm25_miss, 2)}% (chủ yếu ở Châu Âu 6,8%); PM10 thiếu {fmt_dec(pm10_miss, 2)}% (tới 85–96% ở ngoài Châu Âu & Úc).",
    )

    slide.shapes.add_picture(str(chart_path), Inches(0.55), Inches(2.02), height=Inches(4.35))
    slide.shapes.add_picture(str(cont_bar_path), Inches(6.28), Inches(2.02), height=Inches(4.35))

    add_notes(
        slide,
        "Kiểm tra nhanh dữ liệu thiếu trên 16 cột gốc:\n"
        "- Chỉ có 2 cột thiếu dữ liệu: PM2.5 thiếu 3,17% (184 nghìn dòng, tập trung ở Châu Âu 6,8%; Châu Á/Phi/Nam Mỹ gần như 0%) và PM10 thiếu 70,04%.\n"
        "- Toàn bộ 14 cột gốc còn lại (station_id, tọa độ, giờ UTC và cả 10 biến khí tượng/địa hình ERA5) đầy đủ 100%.",
    )


def build_slide_06_spatial_continent(prs: Presentation, summary: EdaSummary, spat_path: Path, cov_path: Path) -> None:
    """Slide 6 (becomes Slide 14): Global station map + simple 2-metric continent contribution bar chart."""
    cs = summary.continent_summary
    eu = cs.loc[cs["continent_vi"] == "Châu Âu"].iloc[0]
    as_row = cs.loc[cs["continent_vi"] == "Châu Á"].iloc[0]
    north_pct = float((summary.station_summary["latitude"] >= 0).mean() * 100.0)
    eu_as_rows_pct = float(eu["pct_rows"] + as_row["pct_rows"])
    eu_as_coords_pct = float(eu["pct_coords"] + as_row["pct_coords"])

    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(
        slide,
        kicker="PHẦN 02  /  EDA: PHÂN BỐ TRẠM & ĐÓNG GÓP THEO CHÂU LỤC",
        title="Trạm tập trung tại Châu Âu & Châu Á (chiếm 2/3 lượng dữ liệu)",
        slide_num=6,
        footnote=f"Bản đồ hiển thị {fmt_int(summary.n_unique_coords)} tọa độ trạm duy nhất trên thế giới ({fmt_dec(north_pct, 1)}% ở Bắc bán cầu).",
        takeaway_label="NHẬN XÉT",
        takeaway_text=(
            f"Châu Âu ({fmt_dec(eu['pct_coords'], 1)}% trạm; {fmt_dec(eu['pct_rows'], 1)}% dữ liệu) và Châu Á "
            f"({fmt_dec(as_row['pct_coords'], 1)}% trạm; {fmt_dec(as_row['pct_rows'], 1)}% dữ liệu) đóng góp {fmt_dec(eu_as_rows_pct, 1)}% tổng bộ dữ liệu."
        ),
    )

    slide.shapes.add_picture(str(spat_path), Inches(0.55), Inches(2.12), width=Inches(6.18))
    slide.shapes.add_picture(str(cov_path), Inches(6.83), Inches(2.02), width=Inches(5.95))

    add_notes(
        slide,
        f"Về phân bố địa lý: {fmt_dec(north_pct, 1)}% tọa độ nằm ở Bắc bán cầu.\n"
        f"- Riêng Châu Âu và Châu Á chiếm {fmt_dec(eu_as_coords_pct, 1)}% tổng số trạm và {fmt_dec(eu_as_rows_pct, 1)}% số dòng dữ liệu toàn cầu.\n"
        "- Bắc Mỹ có 9,9% số trạm nhưng lịch sử đo dài nên đóng góp 14,2% số dòng; Châu Phi chiếm 16,4% trạm (8,6% dòng).",
    )


def build_slide_07_pm25_levels(prs: Presentation, summary: EdaSummary, bar_path: Path, thresh_path: Path) -> None:
    """Slide 7 (becomes Slide 15): Simple continent PM2.5 bar vs WHO + 100% stacked pollution tier bars."""
    stats = summary.col_stats.set_index("col")
    st_pm = summary.station_pm25_by_continent
    as_med = float(st_pm.loc[st_pm["continent_vi"] == "Châu Á", "pm25_median"].median())
    af_med = float(st_pm.loc[st_pm["continent_vi"] == "Châu Phi", "pm25_median"].median())
    eu_med = float(st_pm.loc[st_pm["continent_vi"] == "Châu Âu", "pm25_median"].median())
    bk = summary.pm25_buckets_by_continent
    as_high = float(bk.loc["Châu Á", "pct_high"])
    eu_high = float(bk.loc["Châu Âu", "pct_high"])

    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(
        slide,
        kicker="PHẦN 02  /  EDA: MỨC ĐỘ Ô NHIỄM PM2.5 THEO CHÂU LỤC",
        title="Châu Á & Châu Phi vượt chuẩn WHO; chênh lệch rõ giữa các châu lục",
        slide_num=7,
        footnote="Ngưỡng tham chiếu WHO 24h = 15 µg/m³ · Mức ô nhiễm cao > 35 µg/m³ (tổng 5,64 triệu giờ PM2.5 hợp lệ).",
        takeaway_label="NHẬN XÉT",
        takeaway_text=f"Trung vị PM2.5 Châu Á ({fmt_dec(as_med, 1)}) & Châu Phi ({fmt_dec(af_med, 1)}) vượt chuẩn WHO; Châu Á có tới {fmt_dec(as_high, 1)}% giờ > 35 µg/m³ (so với Châu Âu {fmt_dec(eu_high, 1)}%).",
    )

    add_rect(slide, 0.55, 1.98, 12.23, 0.40, fill_color=C_FILL_OPENAQ, line_color=C_LINE_LIGHT)
    pm_med = fmt_dec(stats.loc["pm25", "median"], 1)
    pm_mean = fmt_dec(stats.loc["pm25", "mean"], 1)
    p10_med = fmt_dec(stats.loc["pm10", "median"], 1)
    p10_mean = fmt_dec(stats.loc["pm10", "mean"], 1)
    add_textbox(
        slide,
        0.72,
        1.98,
        11.90,
        0.40,
        f"Toàn cầu:   PM2.5 Trung vị {pm_med} | Trung bình {pm_mean} µg/m³   ·   PM10 Trung vị {p10_med} | Trung bình {p10_mean} µg/m³   ·   Tỷ lệ giờ chung: 63,1% (≤15) · 21,7% (15–35) · 15,2% (>35)",
        font_size=10.8,
        bold=True,
        color=C_NAVY,
        valign=MSO_ANCHOR.MIDDLE,
    )

    slide.shapes.add_picture(str(bar_path), Inches(0.55), Inches(2.48), width=Inches(6.05))
    slide.shapes.add_picture(str(thresh_path), Inches(6.73), Inches(2.48), width=Inches(6.05))

    add_notes(
        slide,
        "Điểm nhấn khi trình bày 2 biểu đồ đơn giản này:\n"
        f"- Bên trái: Lấy trung vị từng trạm rồi so giữa 6 châu lục, Châu Á ({fmt_dec(as_med, 1)} µg/m³) và Châu Phi ({fmt_dec(af_med, 1)}) đều cao hơn ngưỡng WHO 24h (15 µg/m³); "
        f"Châu Âu ({fmt_dec(eu_med, 1)}), Nam Mỹ (4,8), Bắc Mỹ (4,8) và Úc (4,2) thấp hơn hẳn.\n"
        f"- Bên phải: Tỷ lệ giờ vượt mức ô nhiễm cao (> 35 µg/m³) ở Châu Á lên tới {fmt_dec(as_high, 1)}% và Châu Phi 21,3%, trong khi Bắc Mỹ & Úc dưới 2%.",
    )


def build_slide_08_time_trends(prs: Presentation, summary: EdaSummary, yr_path: Path, line_path: Path) -> None:
    """Slide 8 (becomes Slide 16): Simple yearly volume bars (2020-2026) + monthly PM2.5 continent line chart."""
    recent_rows = int(summary.year_counts.loc[[2024, 2025, 2026]].sum())
    recent_pct = recent_rows / summary.n_rows * 100.0
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(
        slide,
        kicker="PHẦN 02  /  EDA: XU HƯỚNG DỮ LIỆU & PM2.5 THEO THỜI GIAN",
        title="Dữ liệu bùng nổ 2024–2026; PM2.5 Châu Á dao động mạnh theo mùa",
        slide_num=8,
        footnote="Bên phải dùng trung vị từng trạm (≥ 3 trạm/tháng) để không bị lệch bởi một trạm tăng đột biến; 07–08/2022 thiếu PM2.5.",
        takeaway_label="NHẬN XÉT",
        takeaway_text=f"83,5% dữ liệu tập trung ở giai đoạn 2024–2026 (2,21M dòng riêng 2026); PM2.5 Châu Á đỉnh cao vào mùa đông, Châu Âu/Mỹ/Úc ổn định thấp.",
    )

    slide.shapes.add_picture(str(yr_path), Inches(0.55), Inches(2.00), width=Inches(4.45))
    slide.shapes.add_picture(str(line_path), Inches(5.12), Inches(2.00), width=Inches(7.65))

    add_notes(
        slide,
        f"Giai đoạn 2024–2026 chiếm {fmt_dec(recent_pct, 1)}% tổng số dòng (tăng từ ~0,23M dòng năm 2020 lên 2,21M dòng năm 2026).\n"
        "Biểu đồ đường theo tháng cho thấy xu hướng rõ rệt theo khu vực: Châu Á dao động mạnh theo mùa đông, Châu Phi ở mức trung bình, còn Châu Âu, Bắc Mỹ và Úc duy trì ở mức thấp.",
    )


def build_base_v5_presentation() -> tuple[Presentation, EdaSummary]:
    """Compute EDA statistics from `global_air_quality_v5.parquet`, generate simple charts, and build the 8-slide base deck."""
    print(f"Loading {PARQUET_PATH} ...")
    df = pd.read_parquet(PARQUET_PATH)
    summary = compute_eda_summary(df)
    print(
        f"Computed EDA: {summary.n_rows:,} rows x {summary.n_cols} cols | "
        f"{summary.n_unique_coords} unique coords | "
        f"{summary.n_complete_cols} complete cols, {summary.n_incomplete_cols} cols with NULL"
    )

    charts = generate_all_charts(df, summary)
    print(f"Generated {len(charts)} charts in {ASSETS_DIR}")

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)

    build_slide_01_cover(prs, summary)
    build_slide_02_sources_overview(prs)
    build_slide_03_source_columns_detail(prs)
    build_slide_04_lineage_mapping(prs, summary)
    build_slide_05_missingness(prs, summary, charts["missingness"], charts["missingness_bar_cont"])
    build_slide_06_spatial_continent(prs, summary, charts["spatial"], charts["continent_cov"])
    build_slide_07_pm25_levels(prs, summary, charts["pm25_cont_bar"], charts["pm25_thresholds"])
    build_slide_08_time_trends(prs, summary, charts["yearly_growth"], charts["pm25_timeline"])
    return prs, summary


def main() -> None:
    """Build the 8-slide base deck directly into `PPTX_OUT_PATH` (standalone helper)."""
    prs, _ = build_base_v5_presentation()
    prs.save(PPTX_OUT_PATH)
    print(f"Saved presentation to {PPTX_OUT_PATH}")


if __name__ == "__main__":
    main()
