"""Generate static research figures directly from Course Release and checked analysis outputs."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

from analysis_course.common import LABEL, LEAD, OUT, SOURCE, STATION, TIME, cohort, read, reference

TEAL="#247669"
NAVY="#205e9b"
RUST="#b05936"
CAMS_NOAA={"NOAA":NAVY,"CAMS":RUST}
PHASE={"CMT8":TEAL,"HealthyAir":"#7267a1"}
PAPER="#fbfcfa"

plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,
                     "axes.spines.right":False,"axes.grid":True,"grid.alpha":.22,"figure.facecolor":PAPER})


def load(name):
    return pd.read_csv(OUT/name)


def finish(fig,name):
    path=OUT/"figures"/name
    path.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(path,dpi=160,bbox_inches="tight",facecolor=PAPER)
    plt.close(fig)


def observations():
    obs=reference()
    obs["cohort"]=cohort(obs)
    fig,(left,right)=plt.subplots(1,2,figsize=(11.6,4.1),layout="constrained")
    for name,subset in obs.groupby("cohort"):
        x=np.sort(subset[LABEL].to_numpy())
        left.step(x,np.arange(1,len(x)+1)/len(x),where="post",color=PHASE[name],label=name,lw=2)
    left.set(xlim=(0,min(obs[LABEL].quantile(.995),150)),xlabel="PM₂.₅ (µg/m³)",ylabel="Tỷ lệ tích lũy",
             title="Phân phối quan trắc theo mạng")
    left.yaxis.set_major_formatter(PercentFormatter(1))
    left.legend(frameon=False)
    for name,subset in obs.groupby("cohort"):
        series=subset.groupby(subset[TIME].dt.tz_convert("Asia/Ho_Chi_Minh").dt.hour)[LABEL]
        desc=series.quantile([.25,.5,.75]).unstack()
        right.plot(desc.index,desc[.5],lw=2,color=PHASE[name],label=name)
        right.fill_between(desc.index,desc[.25],desc[.75],color=PHASE[name],alpha=.18)
    right.set(title="Chu kỳ ngày theo giờ Việt Nam",xlabel="Giờ đích ICT",ylabel="Trung vị và khoảng IQR (µg/m³)",
              xticks=[0,4,8,12,16,20,23])
    fig.suptitle("PM₂.₅ quan trắc từ Course Release",weight="bold")
    finish(fig,"01_observation_pm25.png")


def forecast_lead():
    scores=load("eda_forecast_metrics.csv")
    scores=scores.loc[scores.scope.eq("native_exact_common")&scores.grouping.eq("cohort+lead_time_hours")]
    fig,axs=plt.subplots(1,2,figsize=(11.6,4.1),layout="constrained")
    for source,rows in scores.groupby(SOURCE):
        rows=rows.sort_values(LEAD)
        for metric,ax in zip(["mae","rmse"],axs):
            ax.plot(rows[LEAD],rows[metric],color=CAMS_NOAA[source],lw=2,marker=".",label=source)
            ax.set(xlabel="Lead (giờ)",ylabel=metric.upper()+" (µg/m³)")
            ax.legend(frameon=False)
    fig.suptitle("CMT8 native · cùng trạm, init, valid, lead và nhãn",weight="bold")
    finish(fig,"02_native_paired_lead.png")


def cohort_time():
    scores=load("eda_forecast_metrics.csv")
    scores=scores.loc[scores.scope.eq("course_exact_common")]
    fig,axs=plt.subplots(2,2,figsize=(11.8,6.0),layout="constrained")
    for row,phase in zip(axs,["CMT8","HealthyAir"]):
        for dt,ax in zip(["hour_ict","month_ict"],row):
            table=scores.loc[scores.cohort.eq(phase)&scores.grouping.eq("cohort+"+dt)]
            for source,part in table.groupby(SOURCE):
                part=part.sort_values(dt)
                x=pd.to_datetime(part[dt]+"-01") if dt=="month_ict" else part[dt]
                ax.plot(x,part.bias,lw=1.6,marker=".",color=CAMS_NOAA[source],label=source)
            ax.axhline(0,color="#33454a",lw=.8)
            ax.set(title=phase+" · "+("giờ ICT" if dt=="hour_ict" else "tháng ICT"),ylabel="Bias (µg/m³)")
            if dt=="month_ict":
                ax.tick_params(axis="x",labelrotation=22)
            ax.legend(frameon=False)
    fig.suptitle("Sai lệch theo giờ và tháng trên các cặp Course",weight="bold")
    finish(fig,"03_course_paired_bias.png")


def weather():
    obs=reference()
    obs=obs.loc[obs[STATION].eq("cmt8")]
    w=read("weather_observations",[STATION,TIME,"variable","value","usable"])
    w=w.loc[w[STATION].eq("vvts")&w.usable&w.variable.isin(["relative_humidity","wind_speed"])]
    merged=obs.merge(w[[TIME,"variable","value"]].rename(
        columns={"variable":"weather_variable","value":"weather_value"}),on=TIME,validate="one_to_many")
    fig,axs=plt.subplots(1,2,figsize=(11.6,4.1),layout="constrained")
    names=[("relative_humidity","Độ ẩm tương đối VVTS (%)"),("wind_speed","Tốc độ gió VVTS (m/s)")]
    for (key,name),ax in zip(names,axs):
        selected=merged.loc[merged.weather_variable.eq(key)].assign(PM=lambda df:df[LABEL])
        x=selected["weather_value"].to_numpy()
        y=selected.PM.to_numpy()
        hb=ax.hexbin(x,y,gridsize=30,bins="log",mincnt=1,cmap="viridis")
        ax.set(xlabel=name,ylabel="PM₂.₅ CMT8 (µg/m³)",title=f"{len(selected):,} giờ trùng")
        fig.colorbar(hb,ax=ax,label="Số giờ (thang log)")
    fig.suptitle("Quan trắc CMT8 và khí tượng thực đo cùng giờ · EDA",weight="bold")
    finish(fig,"04_weather_associations.png")


def outliers():
    table=load("eda_noaa_outlier_sensitivity.csv")
    table=table.loc[table.scope.eq("course_exact_common")&table.cohort.eq("HealthyAir")]
    rules=["all_labels","retain_both_at_most_500","exclude_noaa_forecast_gt_250","exclude_top_1pct_noaa_abs_error"]
    labels=["Tất cả cặp","Hai dự báo ≤500","NOAA ≤250","Bỏ top 1%\nsai số NOAA"]
    x=np.arange(len(labels))
    fig,axs=plt.subplots(1,2,figsize=(11.6,4.1),layout="constrained")
    for source,delta in [("NOAA",-.16),("CAMS",.16)]:
        block=table.loc[table[SOURCE].eq(source)].set_index("rule").reindex(rules)
        for metric,ax in zip(["mae","rmse"],axs):
            ax.bar(x+delta,block[metric],width=.3,color=CAMS_NOAA[source],label=source)
            ax.set(xticks=x,xticklabels=labels,ylabel=metric.upper()+" (µg/m³)")
            ax.legend(frameon=False)
    fig.suptitle("HealthyAir · độ nhạy với dự báo NOAA cực trị",weight="bold")
    finish(fig,"05_noaa_outlier_sensitivity.png")


def ml():
    rows=load("benchmark_native_results.csv")
    rows=rows.loc[rows.schedule.eq("native_common")&rows.support.eq("common_methods")&rows.fold.eq("ALL")]
    overall=rows.loc[rows[LEAD].eq("ALL")].sort_values("mae",ascending=False)
    fig,(left,right)=plt.subplots(1,2,figsize=(12.2,4.6),layout="constrained")
    left.barh(overall.model,overall.mae,color=[CAMS_NOAA.get(k,TEAL) for k in overall.model])
    left.bar_label(left.containers[0],labels=[f"{v:.2f}" for v in overall.mae],padding=3,fontsize=8)
    left.set(xlabel="MAE (µg/m³)",title="Tất cả lead · cùng support",xlim=(0,overall.mae.max()*1.24))
    names=["NOAA","CAMS","HistoricalHourlyMedian","RF_TIME_HISTORY","RF_TIME_HISTORY_NWP"]
    colors=[NAVY,RUST,"#7866a1","#41605d",TEAL]
    for name,color in zip(names,colors):
        part=rows.loc[rows.model.eq(name)&~rows[LEAD].eq("ALL")].copy()
        part[LEAD]=pd.to_numeric(part[LEAD])
        part=part.sort_values(LEAD)
        right.plot(part[LEAD],part.mae,lw=1.7,color=color,label=name)
    right.set(xlabel="Lead (giờ)",ylabel="MAE (µg/m³)",title="MAE theo lead")
    right.legend(frameon=False,fontsize=8,loc="upper left",bbox_to_anchor=(0,-.17),ncol=2)
    fig.suptitle("Benchmark native CMT8 · 09–11/2026 · đối chứng hồi cứu",weight="bold")
    finish(fig,"06_ml_native_common.png")


if __name__=="__main__":
    observations()
    forecast_lead()
    cohort_time()
    weather()
    outliers()
    ml()
