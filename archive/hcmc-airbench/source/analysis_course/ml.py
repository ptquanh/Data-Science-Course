"""Fixed retrospective native benchmark with recorded forecast and observation cutoffs."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from analysis_course import metrics
from analysis_course.common import (INIT, KEY, LABEL, LEAD, LOCK, OUT, SOURCE, STATION, TIME,
                                    UTC, VALUE, native, output, reference, save, wide_native)

FOLDS=(("Sep","2026-09-01","2026-10-01"),("Oct","2026-10-01","2026-11-01"),
       ("Nov","2026-11-01","2026-12-01"))
DELAY=pd.Timedelta(hours=3)
EMBARGO=pd.Timedelta(hours=78)
HIST_COLUMNS=["last_pm25","cutoff_pm25","cutoff_minus_3h_pm25","cutoff_minus_6h_pm25",
              "cutoff_minus_24h_pm25","trailing_24h_pm25_median","last_pm25_age_hours"]
TIME_COLUMNS=["lead_time_hours","hour_sin","hour_cos","year_sin","year_cos","week_sin","week_cos"]
OBS_FEATURE_TIME_COLUMNS=["last_obs_feature_time_utc","cutoff_lag_0_obs_time_utc","cutoff_lag_3_obs_time_utc",
                          "cutoff_lag_6_obs_time_utc","cutoff_lag_24_obs_time_utc",
                          "trailing_window_last_obs_time_utc"]
DIRECT={"native_noaa":["NOAA"],"native_cams":["CAMS"],"native_common":["NOAA","CAMS"]}
MATRIX=["Persistence","HistoricalHourlyMedian","SeasonalNaive","Ridge","RF_TIME","RF_TIME_HISTORY","RF_TIME_HISTORY_NWP"]


def historical(frame, obs):
    frame=frame.copy()
    frame["decision_time_proxy_utc"]=frame[INIT]
    frame["obs_cutoff_utc"]=frame[INIT]-DELAY
    cutoff=frame.obs_cutoff_utc
    series=obs.set_index(TIME)[LABEL].sort_index()
    values=series.reindex(pd.date_range(series.index.min(),series.index.max(),freq="h"))
    ahead=frame[TIME]-cutoff
    seasonal=frame[TIME]-pd.to_timedelta(np.ceil(ahead/pd.Timedelta(hours=24))*24,unit="h")
    frame["SeasonalNaive"]=series.reindex(seasonal).to_numpy()
    frame["seasonal_obs_time_utc"]=seasonal.where(frame.SeasonalNaive.notna())
    pos=series.index.searchsorted(cutoff,side="right")-1
    assert (pos>=0).all()
    last=pd.Series(series.index.take(pos),index=frame.index).astype(UTC)
    within=(cutoff-last).le(pd.Timedelta(hours=24))
    frame["last_obs_feature_time_utc"]=last.where(within)
    frame["last_pm25"]=np.where(within,series.to_numpy()[pos],np.nan)
    frame["last_pm25_age_hours"]=(cutoff-frame.last_obs_feature_time_utc)/pd.Timedelta(hours=1)
    frame["Persistence"]=frame.last_pm25
    for lag,column in [(0,"cutoff_pm25"),(3,"cutoff_minus_3h_pm25"),(6,"cutoff_minus_6h_pm25"),(24,"cutoff_minus_24h_pm25")]:
        stamp=cutoff-pd.Timedelta(hours=lag)
        frame[column]=series.reindex(stamp).to_numpy()
        frame[f"cutoff_lag_{lag}_obs_time_utc"]=stamp.where(frame[column].notna())
    frame["trailing_24h_pm25_median"]=values.rolling("24h",min_periods=6).median().reindex(cutoff).to_numpy()
    frame["trailing_window_last_obs_time_utc"]=last.where(frame.trailing_24h_pm25_median.notna())
    for hour,group in obs.groupby(obs[TIME].dt.hour,sort=False):
        group=group.sort_values(TIME)
        med=group[LABEL].expanding().median().to_numpy()
        keys=frame[TIME].dt.hour.eq(hour)
        idx=group[TIME].searchsorted(cutoff.loc[keys],side="right")-1
        assert (idx>=0).all()
        frame.loc[keys,"HistoricalHourlyMedian"]=med[idx]
        frame.loc[keys,"hourly_median_last_obs_time_utc"]=group[TIME].iloc[idx].array
    ref_times=OBS_FEATURE_TIME_COLUMNS+["seasonal_obs_time_utc","hourly_median_last_obs_time_utc"]
    for field in ref_times:
        frame[field]=pd.to_datetime(frame[field],utc=True).astype(UTC)
        assert (frame[field].isna() | frame[field].le(cutoff)).all(),field
    frame["latest_obs_feature_time_utc"]=frame[OBS_FEATURE_TIME_COLUMNS].max(axis=1)
    for field, unit, frequency in [("hour",frame[TIME].dt.hour,24),
                                  ("week",frame[TIME].dt.dayofweek,7),
                                  ("year",frame[TIME].dt.dayofyear-1,365.25)]:
        phase=unit*2*np.pi/frequency
        frame[field+"_sin"]=np.sin(phase)
        frame[field+"_cos"]=np.cos(phase)
    return frame


def fit(frame, schedule, cfg):
    records=[]
    for name,begin,end in FOLDS:
        start=pd.Timestamp(begin,tz="UTC")
        stop=pd.Timestamp(end,tz="UTC")
        ceiling=start-EMBARGO
        train=frame.loc[frame[TIME].lt(ceiling)&frame[LABEL].notna()]
        test=frame.loc[frame[TIME].ge(start)&frame[TIME].lt(stop)].copy()
        assert len(train)>1000 and len(test)>1000
        assert (train[TIME]+DELAY).max()<test[INIT].min()
        test["fold"]=name
        test["schedule"]=schedule
        test["fit_valid_end_exclusive_utc"]=ceiling
        test["fit_max_label_valid_utc"]=train[TIME].max()
        test["fit_training_rows"]=len(train)
        y=train[LABEL]
        history=TIME_COLUMNS+HIST_COLUMNS
        forecast=DIRECT[schedule]
        tasks=[
            ("Ridge",history,make_pipeline(SimpleImputer(strategy="median",add_indicator=True),
                                          StandardScaler(),Ridge(alpha=cfg["ridge_alpha"]))),
            ("RF_TIME",TIME_COLUMNS,RandomForestRegressor(**cfg["random_forest"])),
            ("RF_TIME_HISTORY",history,make_pipeline(SimpleImputer(strategy="median",add_indicator=True),
                                                    RandomForestRegressor(**cfg["random_forest"]))),
            ("RF_TIME_HISTORY_NWP",history+forecast,make_pipeline(SimpleImputer(strategy="median",add_indicator=True),
                                                                 RandomForestRegressor(**cfg["random_forest"]))),
        ]
        for model,columns,estimator in tasks:
            estimator.fit(train[columns],y)
            test[model]=np.maximum(estimator.predict(test[columns]),0)
        print(f"{schedule} {name}: {len(train)} train, {len(test)} eval",flush=True)
        records.append(test)
    return pd.concat(records,ignore_index=True)


def main():
    cfg=json.loads(LOCK.read_text(encoding="utf-8"))
    obs=reference()
    obs=obs.loc[obs[STATION].eq("cmt8"),[TIME,LABEL]].reset_index(drop=True)
    inputs=native()
    choices={"native_common":wide_native(inputs),
             "native_noaa":inputs.loc[inputs[SOURCE].eq("NOAA"),KEY+[VALUE,LABEL]].rename(columns={VALUE:"NOAA"}),
             "native_cams":inputs.loc[inputs[SOURCE].eq("CAMS"),KEY+[VALUE,LABEL]].rename(columns={VALUE:"CAMS"})}
    results, predictions, intervals, support=[],[],[],[]
    for schedule,raw in choices.items():
        grid=fit(historical(raw,obs),schedule,cfg)
        models=DIRECT[schedule]+MATRIX
        grid["eligible_common_methods"]=grid[models+[LABEL]].notna().all(axis=1)
        for (fold,lead), block in grid.groupby(["fold",LEAD]):
            support.append(dict(schedule=schedule,fold=fold,lead_time_hours=lead,candidate_rows=len(block),
                                available_labels=int(block[LABEL].notna().sum()),
                                scoring_common_rows=int(block.eligible_common_methods.sum())))
        for scope,subset in [("available_per_method",grid),("common_methods",grid.loc[grid.eligible_common_methods])]:
            for model in models:
                results.append(dict(schedule=schedule,support=scope,fold="ALL",lead_time_hours="ALL",
                                    model=model,**metrics.scores(subset,model)))
                for grouping in [["fold"],[LEAD],["fold",LEAD]]:
                    for stats in metrics.grouped(subset,grouping,model,schedule=schedule,support=scope,model=model):
                        results.append({"fold":"ALL",LEAD:"ALL",**stats})
        common=grid.loc[grid.eligible_common_methods]
        contrasts=[(model,ref) for ref in DIRECT[schedule]+["SeasonalNaive","RF_TIME_HISTORY","RF_TIME"]
                   for model in models if model!=ref and (ref in DIRECT[schedule] or model=="RF_TIME_HISTORY_NWP")]
        for model,ref in contrasts:
            intervals.extend(dict(schedule=schedule,**item) for item in
                             metrics.paired_blocks(common,model,ref,reps=cfg["bootstrap_reps"],
                                                   sizes=cfg["bootstrap_block_days"]))
        fields=KEY+[LABEL,"schedule","fold","decision_time_proxy_utc","obs_cutoff_utc",
                    "fit_valid_end_exclusive_utc","fit_max_label_valid_utc","fit_training_rows",
                    "latest_obs_feature_time_utc","seasonal_obs_time_utc","hourly_median_last_obs_time_utc",
                    "eligible_common_methods"]+OBS_FEATURE_TIME_COLUMNS
        for model in models:
            predictions.append(grid[fields+[model]].rename(columns={model:"prediction"}).assign(model=model))
    results_df=pd.DataFrame(results)
    pred=pd.concat(predictions,ignore_index=True)
    assert not pred.duplicated(["schedule","fold","model"]+KEY).any()
    for col in OBS_FEATURE_TIME_COLUMNS+["latest_obs_feature_time_utc","seasonal_obs_time_utc","hourly_median_last_obs_time_utc"]:
        assert (pred[col].isna()|pred[col].le(pred.obs_cutoff_utc)).all()
    assert (pred.fit_max_label_valid_utc+DELAY < pred.decision_time_proxy_utc).all()
    output("benchmark_native_results.csv",results_df)
    output("benchmark_native_predictions.csv",pred)
    output("benchmark_native_paired_ci.csv",pd.DataFrame(intervals))
    output("benchmark_native_support.csv",pd.DataFrame(support))
    save("ml_audit.json",dict(folds=list(FOLDS),delay_hours=3,embargo_hours=78,
         forecast_availability="initialization proxy only",ridge_alpha=cfg["ridge_alpha"],
         random_forest=cfg["random_forest"],features_by_family={"time":TIME_COLUMNS,"observation":HIST_COLUMNS,
         "raw_forecasts":DIRECT},prediction_rows=len(pred), leakage_check="pass",
         observation_timestamp_fields=OBS_FEATURE_TIME_COLUMNS))
    cols=["model","mae","rmse","coverage","scored_rows"]
    print(results_df.loc[results_df.schedule.eq("native_common")&results_df.support.eq("common_methods")&
                         results_df.fold.eq("ALL")&results_df[LEAD].eq("ALL"),cols].to_string(index=False))


if __name__=="__main__":
    main()
