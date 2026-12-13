"""Independent checks on immutable inputs, SQL and prediction-level benchmark outputs."""
import json
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd
from zipfile import ZipFile

from analysis_course import metrics
from analysis_course.common import (INIT, KEY, LABEL, LEAD, OUT, RELEASE, ROOT, SOURCE, STATION,
                                    TIME, UTC, VALUE, native, output, reference, save, sha)
from analysis_course.ml import FOLDS, OBS_FEATURE_TIME_COLUMNS


def frozen():
    path=RELEASE/"provenance/COURSE_RELEASE_MANIFEST.json"
    manifest=json.loads(path.read_bytes())
    for name,item in manifest["files"].items():
        source=RELEASE/name
        assert source.stat().st_size==item["bytes"] and sha(source)==item["sha256"],name
    review=ROOT/"HCMC_AirBench_Course_Release_Review.zip"
    if review.is_file():
        with ZipFile(review) as z:
            assert z.read("provenance/COURSE_RELEASE_MANIFEST.json")==path.read_bytes()
    return dict(release_manifest_sha256=sha(path),frozen_files_verified=len(manifest["files"]),
                source_commit=manifest["source_commit"],dataset_version=manifest["version"])


def sql():
    path=RELEASE/"hcmc_airbench_course.sqlite"
    script=(Path(__file__).parent/"examples.sql").read_text(encoding="utf-8-sig")
    statements=[s for s in script.split(";") if s.strip()]
    sizes=[]
    with sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        for query in statements:
            sizes.append(len(db.execute(query).fetchall()))
        totals=db.execute("SELECT count(*),sum(label_present) FROM course_forecast_verification").fetchone()
        assert totals==(171190,148502)
        assert db.execute("SELECT count(*) FROM v_course_common_labeled").fetchone()[0]==39720
    assert sizes[:2]==[2,1] and sizes[-1]==0
    return {"statements_verified":len(sizes),"sql_result_row_counts":sizes}


def benchmark():
    p=pd.read_csv(OUT/"benchmark_native_predictions.csv", dtype={"fold":"string"})
    dates=[INIT,TIME,"decision_time_proxy_utc","obs_cutoff_utc","fit_valid_end_exclusive_utc",
           "fit_max_label_valid_utc","latest_obs_feature_time_utc","seasonal_obs_time_utc",
           "hourly_median_last_obs_time_utc"]+OBS_FEATURE_TIME_COLUMNS
    for key in dates:
        p[key]=pd.to_datetime(p[key],utc=True).astype(UTC)
    assert not p.duplicated(KEY+["schedule","fold","model"]).any()
    assert p[INIT].eq(p.decision_time_proxy_utc).all()
    assert p[INIT].eq(p.obs_cutoff_utc+pd.Timedelta(hours=3)).all()
    assert p[TIME].eq(p[INIT]+pd.to_timedelta(p[LEAD],unit="h")).all()
    assert p.fit_max_label_valid_utc.lt(p.fit_valid_end_exclusive_utc).all()
    assert (p.fit_max_label_valid_utc+pd.Timedelta(hours=3)<p[INIT]).all()
    for key in dates[6:]:
        assert (p[key].isna()|p[key].le(p.obs_cutoff_utc)).all(),key
    for fold,begin,end in FOLDS:
        span=p.loc[p.fold.eq(fold),TIME]
        assert span.ge(pd.Timestamp(begin,tz="UTC")).all() and span.lt(pd.Timestamp(end,tz="UTC")).all()
    n=native()
    raw=p.loc[p.model.isin(["NOAA","CAMS"])].rename(columns={"model":SOURCE})
    r=raw.merge(n[KEY+[SOURCE,VALUE,LABEL]],on=KEY+[SOURCE],validate="many_to_one",suffixes=("","_data"))
    assert len(r)==len(raw) and np.isclose(r.prediction,r[VALUE],rtol=1e-10,atol=1e-9).all()
    assert np.isclose(r[LABEL],r[LABEL+"_data"],rtol=1e-10,atol=1e-9,equal_nan=True).all()
    obs=reference()
    obs=obs.loc[obs[STATION].eq("cmt8")].set_index(TIME)[LABEL]
    seasons=p.loc[p.model.eq("SeasonalNaive") & p.prediction.notna()]
    assert seasons.seasonal_obs_time_utc.dt.hour.eq(seasons[TIME].dt.hour).all()
    assert np.isclose(seasons.prediction,obs.reindex(seasons.seasonal_obs_time_utc).to_numpy(),rtol=1e-9).all()
    persistence=p.loc[p.model.eq("Persistence") & p.prediction.notna()]
    assert np.isclose(persistence.prediction,obs.reindex(persistence.last_obs_feature_time_utc).to_numpy(),
                      rtol=1e-9).all()
    medians=p.loc[p.model.eq("HistoricalHourlyMedian")].sample(36,random_state=138)
    for row in medians.itertuples():
        values=obs.loc[(obs.index <= row.obs_cutoff_utc)&(obs.index.hour==row.valid_time_utc.hour)]
        assert np.isclose(values.median(),row.prediction,rtol=1e-10) and values.index.max()==row.hourly_median_last_obs_time_utc
    score=pd.read_csv(OUT/"benchmark_native_results.csv",dtype={LEAD:str})
    summaries=score.loc[score.fold.eq("ALL")&score[LEAD].eq("ALL")&score.support.eq("common_methods")]
    additional=[]
    for schedule, table in p.loc[p.eligible_common_methods].groupby("schedule"):
        columns=KEY+[LABEL]
        wide=table.pivot(index=columns,columns="model",values="prediction").reset_index()
        for row in summaries.loc[summaries.schedule.eq(schedule)].itertuples():
            values=wide[row.model]-wide[LABEL]
            assert len(values)==row.scored_rows and np.isclose(values.abs().mean(),row.mae,rtol=1e-10)
            assert np.isclose(np.sqrt((values**2).mean()),row.rmse,rtol=1e-10)
        for model in [col for col in wide if col not in columns and col!="HistoricalHourlyMedian"]:
            additional.extend(dict(schedule=schedule,**row) for row in
                              metrics.paired_blocks(wide,model,"HistoricalHourlyMedian"))
    output("benchmark_native_vs_hourly_median_ci.csv",pd.DataFrame(additional))
    return dict(prediction_rows=len(p),recomputed_summary_mae_rmse_rows=len(summaries),
                historical_median_examples_verified=len(medians),models=sorted(p.model.unique()),source_proxy_only=True)


if __name__=="__main__":
    result=dict(frozen=frozen(),sql=sql(),benchmark=benchmark())
    save("independent_validation.json",result)
    print(json.dumps(result,ensure_ascii=False))
