"""Describe forecast support, matched errors and weather associations without refitting."""
import json
import numpy as np
import pandas as pd
from scipy.stats import rankdata

from analysis_course import metrics
from analysis_course.common import (INIT, KEY, LABEL, LEAD, OUT, SOURCE, STATION, TIME, VALUE,
                                    cohort, native, output, read, reference, save, wide_native)


def calendar(frame):
    result=frame.copy()
    ict=result[TIME].dt.tz_convert("Asia/Ho_Chi_Minh")
    result["month_ict"]=ict.dt.strftime("%Y-%m")
    result["hour_ict"]=ict.dt.hour
    result["cohort"]=cohort(result)
    return result


def match(frame, label="course"):
    columns=KEY+[LABEL]
    left=frame.loc[frame[SOURCE].eq("NOAA"),columns+[VALUE]].rename(columns={VALUE:"NOAA"})
    right=frame.loc[frame[SOURCE].eq("CAMS"),columns+[VALUE]].rename(columns={VALUE:"CAMS",LABEL:"check_label"})
    rows=left.merge(right,on=KEY,validate="one_to_one")
    assert np.isclose(rows[LABEL],rows.check_label,equal_nan=True,rtol=0,atol=1e-8).all(),label
    return rows.drop(columns="check_label")


def weather_analysis(obs, forecasts):
    cols=[STATION,TIME,"variable","units","value","usable"]
    weather=read("weather_observations",cols)
    weather=weather.loc[weather[STATION].eq("vvts")&weather.usable&weather.value.notna()]
    assert not weather.duplicated([TIME,"variable"]).any()
    units=weather[["variable","units"]].drop_duplicates()
    assert units.variable.is_unique
    fields=weather.pivot(index=TIME,columns="variable",values="value")
    cols=list(fields.columns)
    measurement=calendar(obs).merge(fields,on=TIME,how="left",validate="many_to_one")
    # Average forecast errors across leads/runs for a station-hour before pairing with weather.
    f=forecasts.loc[forecasts[LABEL].notna()].copy()
    f["signed_error"]=f[VALUE]-f[LABEL]
    f["absolute_error"]=f.signed_error.abs()
    f=f.groupby([SOURCE,STATION,TIME],as_index=False)[["signed_error","absolute_error"]].mean()
    f=calendar(f).merge(fields,on=TIME,how="left",validate="many_to_one")
    stats=[]
    for sample,targets,groups in [(measurement,[LABEL],["cohort",STATION]),
                                  (f,["absolute_error","signed_error"],["cohort",STATION,SOURCE])]:
        for key,block in sample.groupby(groups):
            dimensions=dict(zip(groups,key))
            for target in targets:
                for field in cols:
                    # Direction is circular; do not report a linear correlation of degrees.
                    if field=="wind_direction":
                        continue
                    data=block.dropna(subset=[target,field])
                    a,b=data[target].to_numpy(),data[field].to_numpy()
                    stats.append(dict(**dimensions,target=target,weather_variable=field,station_hours=len(data),
                                      pearson=metrics.corr(a,b),spearman=metrics.corr(rankdata(a),rankdata(b)),
                                      units=units.set_index("variable").units[field]))
    output("eda_weather_associations.csv",pd.DataFrame(stats))
    return measurement


def missing(verification):
    counts=[]
    for grouping in [["cohort",STATION,SOURCE],["cohort",STATION,SOURCE,"month_ict"],
                     ["cohort",STATION,SOURCE,"hour_ict"],["cohort",STATION,SOURCE,LEAD],
                     ["cohort",STATION,SOURCE,"observation_quality_flag"]]:
        for keys,group in verification.groupby(grouping,dropna=False):
            rows=len(group)
            labels=group.loc[group[LABEL].notna()]
            counts.append(dict(grouping="+".join(grouping),**dict(zip(grouping,keys)),forecast_rows=rows,
                               label_rows=len(labels),label_missing_rows=rows-len(labels),
                               forecast_missing_values=int(group[VALUE].isna().sum()),
                               labeled_station_hours=labels[[STATION,TIME]].drop_duplicates().shape[0],
                               candidate_station_hours=group[[STATION,TIME]].drop_duplicates().shape[0],
                               observed_fraction=len(labels)/rows))
    output("eda_missingness.csv",pd.DataFrame(counts))
    src=read("quality_report")
    output("eda_source_slot_coverage.csv",src)


def distribution(official):
    output("eda_pm25_observation_distribution.csv",official.groupby(["cohort",STATION,"source"],as_index=False).agg(
        hours=(LABEL,"size"),mean=(LABEL,"mean"),sd=(LABEL,"std"),minimum=(LABEL,"min"),
        p05=(LABEL,lambda a:a.quantile(.05)),median=(LABEL,"median"),p95=(LABEL,lambda a:a.quantile(.95)),
        p99=(LABEL,lambda a:a.quantile(.99)),maximum=(LABEL,"max")))
    rows=[]
    for grouping in [["cohort",STATION,"source","month_ict"],["cohort",STATION,"source","hour_ict"]]:
        grouped=official.groupby(grouping,as_index=False).agg(hours=(LABEL,"size"),mean=(LABEL,"mean"),
                                                              median=(LABEL,"median"),p95=(LABEL,lambda a:a.quantile(.95)))
        rows.append(grouped.assign(grouping="+".join(grouping)))
    output("eda_observation_month_hour.csv",pd.concat(rows,ignore_index=True))


def source_metrics(verification, samples):
    rows=[]
    groups=[["cohort"],["cohort",STATION],["cohort",LEAD],["cohort","hour_ict"],["cohort","month_ict"],
            ["cohort",STATION,LEAD]]
    for scope, table in [("course_separate",verification),*samples.items()]:
        for source in ("NOAA","CAMS"):
            active=table.loc[table[SOURCE].eq(source)] if SOURCE in table else table
            pred=VALUE if SOURCE in table else source
            for group in groups:
                rows.extend(metrics.grouped(active,group,pred,scope=scope,grouping="+".join(group),forecast_source=source))
    output("eda_forecast_metrics.csv",pd.DataFrame(rows))


def robustness(course, native_common):
    ci=[]
    outliers=[]
    for scope,table in [("course_exact_common",course),("native_exact_common",native_common)]:
        for phase,group in table.groupby("cohort"):
            ci.extend(dict(scope=scope,cohort=phase,lead_time_hours="ALL",**item)
                      for item in metrics.paired_blocks(group,"NOAA","CAMS"))
            for lead, subset in group.groupby(LEAD):
                ci.extend(dict(scope=scope,cohort=phase,lead_time_hours=lead,**item)
                          for item in metrics.paired_blocks(subset,"NOAA","CAMS",sizes=(7,)))
            paired=group.dropna(subset=[LABEL,"NOAA","CAMS"]).copy()
            abs_noaa=(paired.NOAA-paired[LABEL]).abs()
            quantile=float(abs_noaa.quantile(.99))
            masks=[("all_labels",pd.Series(True,index=paired.index),None),
                   ("exclude_noaa_forecast_gt_250",paired.NOAA.le(250),250.0),
                   ("retain_both_at_most_500",paired.NOAA.le(500)&paired.CAMS.le(500),500.0),
                   ("exclude_top_1pct_noaa_abs_error",abs_noaa.le(quantile),quantile)]
            for rule,mask,threshold in masks:
                data=paired.loc[mask]
                for model in ("NOAA","CAMS"):
                    outliers.append(dict(scope=scope,cohort=phase,rule=rule,threshold=threshold,
                                         removed_rows=len(paired)-len(data),forecast_source=model,**metrics.scores(data,model)))
                if rule!="all_labels":
                    ci.extend(dict(scope=scope,cohort=phase,sensitivity_rule=rule,lead_time_hours="ALL",**item)
                              for item in metrics.paired_blocks(data,"NOAA","CAMS",sizes=(7,)))
            peak=paired.assign(noaa_abs_error=abs_noaa).nlargest(20,"noaa_abs_error")
            output(f"eda_top_errors_{scope}_{phase}.csv",peak)
    output("eda_paired_ci.csv",pd.DataFrame(ci))
    output("eda_noaa_outlier_sensitivity.csv",pd.DataFrame(outliers))


def main():
    ref=calendar(reference())
    cols=KEY+[SOURCE,VALUE,LABEL,"observation_quality_flag","data_track","message_sha256"]
    course=calendar(read("course_forecast_verification",cols))
    prior=calendar(read("forecast_verification",[c for c in cols if c!="data_track"]))
    n=native()
    native_common=calendar(wide_native(n))
    paired=calendar(match(course,"course"))
    from_published=read("course_paired_model_comparison",KEY+[LABEL,"pm25_forecast_noaa","pm25_forecast_cams"])
    compared=paired.merge(from_published,on=KEY,validate="one_to_one",suffixes=("","_pub"))
    assert len(compared)==len(paired)==len(from_published)
    for a,b in [(LABEL,LABEL+"_pub"),("NOAA","pm25_forecast_noaa"),("CAMS","pm25_forecast_cams")]:
        assert np.isclose(compared[a],compared[b],rtol=0,atol=1e-9,equal_nan=True).all()
    prior_native=calendar(match(prior,"core")).merge(native_common[KEY],on=KEY,validate="one_to_one")
    n_common_compat=native_common.merge(prior_native[KEY],on=KEY,validate="one_to_one")
    compatibility=n.merge(prior[KEY+[SOURCE,VALUE,LABEL,"message_sha256"]],on=KEY+[SOURCE],
                          validate="one_to_one",suffixes=("_native","_core"))
    compatibility["abs_forecast_difference"]=(compatibility.pm25_forecast_native-compatibility.pm25_forecast_core).abs()
    compatibility["same_message_sha256"]=compatibility.message_sha256_native.eq(compatibility.message_sha256_core)
    compatibility["same_labels"]=np.isclose(compatibility.pm25_observed_native,compatibility.pm25_observed_core,
                                             rtol=0,atol=1e-8,equal_nan=True)
    assert len(compatibility)==10950 and compatibility.same_message_sha256.all() and compatibility.same_labels.all()
    output("eda_native_core_overlap.csv",compatibility)
    new=native_common.merge(prior_native[KEY].assign(keep_prior=True),on=KEY,how="left",validate="one_to_one")
    scopes={"course_exact_common":paired,"native_source_schedule":calendar(n),
            "native_exact_common":native_common,"native_core_compatible":n_common_compat,
            "core_on_native_compatible":prior_native,"native_common_new_keys":new.loc[~new.keep_prior.eq(True)]}
    distribution(ref)
    missing(course)
    source_metrics(course,scopes)
    robustness(paired,native_common)
    weather_analysis(ref,course)
    native_schedule=read("native_expected_actual_coverage")
    assert not native_schedule.duplicated([SOURCE,INIT,LEAD]).any()
    assert native_schedule.released.all()
    assert native_schedule[TIME].eq(native_schedule[INIT]+pd.to_timedelta(native_schedule[LEAD],unit="h")).all()
    actual=n[[SOURCE,INIT,LEAD]].merge(native_schedule[[SOURCE,INIT,LEAD]],on=[SOURCE,INIT,LEAD],how="outer",
                                     indicator=True,validate="one_to_one")
    assert actual._merge.eq("both").all()
    lineage=read("course_forecasts",[SOURCE,"data_track","available_at_utc","collected_at_utc","message_sha256"])
    status=[]
    for (source,track), group in lineage.groupby([SOURCE,"data_track"]):
        for field in ["available_at_utc","collected_at_utc","message_sha256"]:
            status.append(dict(forecast_source=source,data_track=track,field=field,rows=len(group),
                               missing=int(group[field].isna().sum()),present=int(group[field].notna().sum())))
    output("eda_provenance_missingness.csv",pd.DataFrame(status))
    support={label:{"raw_rows":len(group),"labeled_rows":int(group[LABEL].notna().sum()),
                    "unique_labeled_station_hours":group.loc[group[LABEL].notna(),[STATION,TIME]].drop_duplicates().shape[0]}
             for label,group in {"course":course,**scopes}.items()}
    save("eda_audit.json",dict(support=support,native_expected_keys=len(native_schedule),
         course_forecast_key_unique=not course.duplicated(KEY+[SOURCE]).any(),
         course_paired_label_count=int(paired[LABEL].notna().sum()),
         overlap_outer_source_checks=compatibility.groupby(SOURCE).size().to_dict(),
         overlap_max_abs_delta=float(compatibility.abs_forecast_difference.max()),
         timezone_grouping="Asia/Ho_Chi_Minh",bootstrap_day_timezone="UTC",
         research_weather="Same-hour VVTS actuals, descriptive only; one station-hour per source",
         air_observation_hours=len(ref)))
    print("EDA verified exact paired table and calendar:",support,flush=True)


if __name__=="__main__":
    main()
