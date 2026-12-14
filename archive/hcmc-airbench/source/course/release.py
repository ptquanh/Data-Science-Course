"""Build and validate a staged, non-overwriting HCMC-AirBench course release."""
import argparse
from datetime import datetime, timedelta, timezone
import calendar
import hashlib
from pathlib import Path
from shutil import copy2
import sqlite3

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal

from v2 import checkpoint as cp
from course.native import CORE, CYCLES, EVIDENCE, JULY, LEADS, ROOT, WORK, expected, zulu

VERSION = "course-2026"
RESULT = ROOT/"releases"/VERSION
STAGING = WORK/"release_candidate"
PRIOR = ROOT/"data/v2_work/evidence"
KEY = ["forecast_source","station_id","variable","init_time_utc","lead_time_hours"]
PAIRKEY = ["station_id","variable","init_time_utc","lead_time_hours","valid_time_utc"]
CORE_DB = "hcmc_airbench_v1_2.sqlite"
DB = "hcmc_airbench_course.sqlite"
CORE_RELEASE_SHA = "ab7381eb46b6779218ceb06676bfbf2247f94ba5b48469a5240f7cda4852c93c"
TRANSFORMS = ["csv","parquet"]
BENCH_FILES = ["benchmark_results.csv","benchmark_predictions.csv","benchmark_paired_ci.csv"]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def csv(path):
    return pd.read_csv(path, float_precision="round_trip")


def iso_series(values):
    return pd.to_datetime(values,utc=True,format="mixed").dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def read_core(name):
    return pd.read_parquet(CORE/"parquet"/(name+".parquet"))


def assert_key(frame, keys, label):
    if frame[keys].isna().any().any() or frame.duplicated(keys).any():
        raise cp.CheckpointError(f"Missing or duplicate key for {label}: {keys}")


def assets_and_coverage(through, include_completed=False):
    frames, audits, batches = [], [], []
    for source in CYCLES:
        patterns=[f"{source.lower()}_*_batch.json"]
        if include_completed:
            patterns.append(f"??????_{source.lower()}_*_batch.json")
        files=sorted(path for pattern in patterns for path in EVIDENCE.glob(pattern))
        for manifest in files:
            row = cp.load(manifest)
            prefix = manifest.name.removesuffix("_batch.json")
            forecast_path = EVIDENCE/(prefix+"_rows.csv")
            keys_path = EVIDENCE/(prefix+"_keys.csv")
            if digest(forecast_path) != row["row_sha256"] or digest(keys_path) != row["key_sha256"]:
                raise cp.CheckpointError(f"Acquisition exports do not match checkpoint: {manifest.name}")
            frames.append(csv(forecast_path))
            audits.append(csv(keys_path))
            batches.append(row)
    if not frames:
        raise cp.CheckpointError("No validated forecast acquisitions were found")
    all_rows = pd.concat(frames,ignore_index=True)
    all_status = pd.concat(audits,ignore_index=True)
    audit_key = ["forecast_source","init_time_utc","lead_time_hours"]
    assert_key(all_rows,KEY,"known acquisitions")
    assert_key(all_status,audit_key,"known acquisition status")
    anchor_start=JULY.strftime("%Y-%m-%d")
    anchor_end=JULY.replace(day=through).strftime("%Y-%m-%d")
    current_first,current_last=anchor_start,anchor_end
    month_list=([datetime.fromisoformat(value+"-01T00:00:00+00:00") for value in
                 ["2025-12",*[f"2026-{value:02d}" for value in range(1,12)]]]
                if include_completed else [JULY])
    expectations = pd.DataFrame([dict(forecast_source=source,init_time_utc=zulu(t),lead_time_hours=lead)
        for month in month_list for source in CYCLES
        for t,lead in expected(source,1,calendar.monthrange(month.year,month.month)[1],month)])
    all_status["init_date"]=all_status.init_time_utc.str.slice(0,10)
    checked=all_status.loc[all_status.in_cache.eq(True)].groupby(["init_date","forecast_source"]).size().unstack()
    full=set(checked.index[checked.CAMS.eq(122)&checked.NOAA.eq(84)])
    if include_completed:
        left=pd.Timestamp(anchor_start)
        while (left-pd.Timedelta(days=1)).strftime("%Y-%m-%d") in full:
            left-=pd.Timedelta(days=1)
        right=pd.Timestamp(anchor_end)
        while (right+pd.Timedelta(days=1)).strftime("%Y-%m-%d") in full:
            right+=pd.Timedelta(days=1)
        current_first,current_last=left.strftime("%Y-%m-%d"),right.strftime("%Y-%m-%d")
    coverage = expectations.merge(all_status[audit_key+["in_cache","missing_reason"]],how="left",on=audit_key,
                                  validate="one_to_one")
    coverage["in_cache"] = coverage["in_cache"].eq(True)
    coverage["eligible_period"] = coverage.init_time_utc.str.slice(0,10).between(current_first,current_last)
    if (~coverage.in_cache & coverage.eligible_period).any():
        raise cp.CheckpointError("A selected release day lacks an expected NOAA or CAMS key")
    coverage["released"] = coverage.in_cache & coverage.eligible_period
    coverage["status"] = np.select([coverage.released,coverage.in_cache],
                                    ["released","verified_outside_release"],default="missing_or_not_acquired")
    coverage["valid_time_utc"] = (pd.to_datetime(coverage.init_time_utc,utc=True) +
            pd.to_timedelta(coverage.lead_time_hours,unit="h")).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = all_rows.loc[all_rows.init_time_utc.str.slice(0,10).between(current_first,current_last)].copy()
    published_days=(pd.Timestamp(current_last)-pd.Timestamp(current_first)).days+1
    if len(rows)!=int(coverage.released.sum()) or len(rows)!=published_days*(4*21+2*61):
        raise cp.CheckpointError("Native field count disagrees with the exact released day range")
    assert_key(rows,KEY,"official native rows")
    for length_col in ["asset_sha256","message_sha256"]:
        if not rows[length_col].str.fullmatch("[a-f0-9]{64}").all():
            raise cp.CheckpointError(f"Missing native lineage {length_col}")
    calculated = (pd.to_datetime(rows.init_time_utc,utc=True)+
                  pd.to_timedelta(rows.lead_time_hours,unit="h")).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    if (not calculated.eq(rows.valid_time_utc).all() or not rows.units.eq("µg/m³").all()
            or not np.isfinite(rows.pm25_forecast).all() or rows.pm25_forecast.lt(0).any()
            or not rows.station_id.eq("cmt8").all() or not rows.variable.eq("pm25").all()):
        raise cp.CheckpointError("Invalid native time, station, units or PM value")
    rows["available_at_utc"] = None
    rows["grid_x_y_method"] = "nearest_native_grid_cell"
    rows["forecast_run_id"] = rows.forecast_source + "|" + rows.init_time_utc
    rows["stock_pipeline"] = "native-course-v2"
    rows["timestamp_basis"] = "archive_receipt_only_or_unknown"
    manifest = (rows.groupby(["forecast_source","asset_id","asset_sha256"],as_index=False,dropna=False)
                    .agg(fields_in_release=("message_sha256","nunique"),
                         bytes_of_included_messages=("message_byte_size","sum"),
                         collected_at_utc=("collected_at_utc","first"),origin=("origin","first"),
                         first_init_utc=("init_time_utc","min"),last_init_utc=("init_time_utc","max")))
    daily=(coverage.assign(init_date_utc=coverage.init_time_utc.str[:10],expected=1)
            .groupby(["forecast_source","init_date_utc"],as_index=False)
            .agg(expected_fields=("expected","sum"),validated_fields=("in_cache","sum"),released_fields=("released","sum")))
    daily["missing_fields"] = daily.expected_fields - daily.validated_fields
    return rows.sort_values(KEY),coverage.sort_values(audit_key),daily,manifest,batches,(current_first,current_last)


def integrated(native):
    original=read_core("air_forecasts")
    original["init_time_utc"]=iso_series(original.init_time_utc)
    original["valid_time_utc"]=iso_series(original.valid_time_utc)
    assert_key(original,KEY,"preserved core forecast")
    shared=native.merge(original[KEY+["pm25_forecast","grid_latitude","grid_longitude","message_sha256"]],
                        how="inner",on=KEY,suffixes=("_native","_core"),validate="one_to_one")
    shared["value_abs_difference"]=(shared.pm25_forecast_native-shared.pm25_forecast_core).abs()
    shared["same_value_within_tolerance"]=np.isclose(shared.pm25_forecast_native,shared.pm25_forecast_core,
                                                      rtol=1e-6,atol=1e-5)
    shared["same_grid"]=(np.isclose(shared.grid_latitude_native,shared.grid_latitude_core,atol=1e-6,rtol=0)
                         & np.isclose(shared.grid_longitude_native,shared.grid_longitude_core,atol=1e-6,rtol=0))
    shared["same_message_sha256"]=shared.message_sha256_native.eq(shared.message_sha256_core)
    shared["integrated_selection"]="v1.2_core"
    if not shared.same_grid.all():
        raise cp.CheckpointError("Core and native overlap disagree on grid cell")
    native_tagged=native.merge(shared[KEY].assign(in_core=True),on=KEY,how="left",validate="one_to_one")
    new=native_tagged.loc[~native_tagged.in_core.eq(True)]
    columns=KEY+["valid_time_utc","units","pm25_forecast","grid_latitude","grid_longitude","message_sha256",
                 "native_units","collected_at_utc","available_at_utc"]
    history=original[columns].copy()
    for col in ["collected_at_utc","available_at_utc"]:
        history[col]=iso_series(history[col])
    using=pd.concat([history.assign(data_track="v1.2_core"),
                    new[columns].assign(data_track="native_extension")],ignore_index=True).sort_values(KEY)
    assert_key(using,KEY,"deduplicated course forecasts")
    assert (pd.to_datetime(using.init_time_utc,utc=True)+pd.to_timedelta(using.lead_time_hours,unit="h")
            ).eq(pd.to_datetime(using.valid_time_utc,utc=True)).all()
    assert using.units.eq("µg/m³").all()
    reference=read_core("forecast_verification")
    reference["init_time_utc"]=iso_series(reference.init_time_utc)
    reference["valid_time_utc"]=iso_series(reference.valid_time_utc)
    fields=["pm25_observed","observation_quality_flag","observation_source_id","label_present"]
    legacy=history.merge(reference[KEY+fields],on=KEY,validate="one_to_one")
    legacy["data_track"]="v1.2_core"
    obs=read_core("air_observations")
    obs=obs.loc[obs.station_id.eq("cmt8") & obs.source.eq("OpenAQ") & obs.variable.eq("pm25") & obs.usable].copy()
    obs["valid_time_utc"]=iso_series(obs.valid_time_utc)
    label_key=["station_id","variable","valid_time_utc"]
    assert_key(obs,label_key,"CMT8 official labels")
    obs=obs.rename(columns={"value":"pm25_observed","quality_flag":"observation_quality_flag",
                            "source_id":"observation_source_id"})
    extras=new[columns].merge(obs[label_key+fields[:3]],on=label_key,how="left",validate="many_to_one")
    extras["label_present"]=extras.pm25_observed.notna()
    extras["observation_quality_flag"]=extras.observation_quality_flag.fillna("openAQ_hour_absent_or_unusable")
    extras["data_track"]="native_extension"
    verification=pd.concat([legacy,extras],ignore_index=True).sort_values(KEY)
    verification["forecast_error"]=verification.pm25_forecast-verification.pm25_observed
    assert_key(verification,KEY,"course verification")
    paired=verification.loc[verification.forecast_source.eq("NOAA"),
                PAIRKEY+["pm25_forecast","pm25_observed","data_track"]].merge(
        verification.loc[verification.forecast_source.eq("CAMS"),PAIRKEY+["pm25_forecast","pm25_observed","data_track"]],
        on=PAIRKEY,validate="one_to_one",suffixes=("_noaa","_cams"))
    if not np.isclose(paired.pm25_observed_noaa,paired.pm25_observed_cams,rtol=0,atol=1e-10,equal_nan=True).all():
        raise cp.CheckpointError("Source-dependent observation labels at shared keys")
    paired["pm25_observed"]=paired.pop("pm25_observed_noaa")
    paired=paired.drop(columns=["pm25_observed_cams"])
    paired["label_present"]=paired.pm25_observed.notna()
    assert_key(paired,PAIRKEY,"paired model comparison")
    lead=verification.assign(abs_error=verification.forecast_error.abs()).groupby(
        ["station_id","forecast_source","lead_time_hours"],as_index=False
    ).agg(forecast_rows=("pm25_forecast","size"),matched_rows=("pm25_observed","count"),
          mae_ug_m3=("abs_error","mean"))
    independent=verification.loc[verification.label_present].groupby(
        ["station_id","forecast_source","lead_time_hours"],as_index=False).valid_time_utc.nunique(
    ).rename(columns={"valid_time_utc":"unique_labeled_station_hours"})
    lead=lead.merge(independent,how="left",on=["station_id","forecast_source","lead_time_hours"],validate="one_to_one")
    lead["unique_labeled_station_hours"]=lead.unique_labeled_station_hours.fillna(0).astype("int64")
    return using,verification,paired,lead,shared,obs


def string_value_types(frame):
    kinds={}
    for col in frame:
        kind=pd.api.types.infer_dtype(frame[col],skipna=True)
        if kind in {"empty","string","unicode"}:
            frame[col]=frame[col].astype("string").replace("",pd.NA)
            kinds[col]="string"
        elif kind=="boolean":
            frame[col]=frame[col].astype("boolean")
            kinds[col]="boolean"
        elif kind=="integer":
            frame[col]=frame[col].astype("Int64")
            kinds[col]="Int64"
        elif kind in {"floating","mixed-integer-float","decimal"}:
            frame[col]=frame[col].astype("Float64")
            kinds[col]="Float64"
        else:
            raise cp.CheckpointError(f"Unspecified storage type for {col}: {kind}")
    return kinds


def export(name,frame,keys,db,output):
    if keys:
        assert_key(frame,keys,name)
    frame=frame.reset_index(drop=True).copy()
    kinds=string_value_types(frame)
    for col in frame.columns:
        if not col.replace("_","").isalnum():
            raise cp.CheckpointError(f"Unsafe data column field {col}")
    p_csv=output/"csv"/(name+".csv")
    p_parquet=output/"parquet"/(name+".parquet")
    frame.to_csv(p_csv,index=False,float_format="%.17g")
    frame.to_parquet(p_parquet,index=False)
    types={"Int64":"INTEGER","boolean":"INTEGER","Float64":"REAL","string":"TEXT"}
    column_sql=[f'"{col}" {types[kind]}' + (" NOT NULL" if col in keys else "") for col,kind in kinds.items()]
    if keys:
        column_sql+=["PRIMARY KEY ("+",".join(keys)+")"]
    db.execute(f"CREATE TABLE {name} ("+",".join(column_sql)+")")
    frame.to_sql(name,db,index=False,if_exists="append",chunksize=8000)
    back_sql=pd.read_sql_query(f"SELECT * FROM {name} ORDER BY rowid",db).astype(kinds)
    back_pq=pd.read_parquet(p_parquet).astype(kinds)
    back_csv=pd.read_csv(p_csv,keep_default_na=False,na_values=[""],dtype=kinds,float_precision="round_trip")
    for back in (back_csv,back_pq,back_sql):
        assert_frame_equal(frame,back,check_exact=False,rtol=1e-12,atol=1e-12)
    frame.head(35).to_csv(output/"preview"/(name+"_preview.csv"),index=False)
    return dict(rows=len(frame),columns=dict(kinds),primary_key=keys,csv_sha256=digest(p_csv),
                parquet_sha256=digest(p_parquet),formats_verified=True)


def existing_sources():
    return pd.DataFrame([
        ("NOAA","forecast","official","NOAA/NCEP GEFS-Aerosols","https://registry.opendata.aws/noaa-gefs/","Open NODD"),
        ("CAMS","forecast","official","Copernicus CAMS ECMWF ADS","https://doi.org/10.24381/04a0b097","CAMS terms"),
        ("OpenAQ","air_observation","official","AirGradient / Thomas Versteeg via OpenAQ",
         "https://explore.openaq.org/locations/3276359","Core site terms in V1.2"),
        ("HealthyAir","air_observation","official","Rakholia et al. HealthyAir v1",
         "https://doi.org/10.17632/pk6tzrjks8.1","CC BY 4.0"),
        ("IEM","weather_context","official","Iowa Environmental Mesonet / VVTS METAR",
         "https://mesonet.agron.iastate.edu/disclaimer.php","IEM and source terms"),
        ("AirGradient","comparison","exploratory","AirGradient / Thomas Versteeg public map",
         "https://www.airgradient.com/documentation/kb/kb-diy-data-ownership-and-sharing/","CC BY-SA 4.0"),
        ("OpenAQ-7440","air_observation","research_separate","OpenAQ / AirNow US Consulate",
         "https://explore.openaq.org/locations/7440","Upstream redistribution unresolved"),
        ("EPA-AirNow","alias_evidence","research_separate","U.S. Department of State feed",
         "https://gispub.epa.gov/airnowembassy/","Upstream redistribution unresolved"),
    ],columns=["source_id","role","release_role","attribution","source_url","terms"])


def station_registry():
    record=csv(ROOT/"data/v2_hardening/construction/station_registry.csv")
    record.insert(0,"registry_row_id",[f"registry-{i:02d}" for i in range(1,len(record)+1)])
    record["analysis_role"]=np.where(record.deployment_id.eq("us_consulate_hcmc"),"research_separate",
                            np.where(record.deployment_id.eq("cmt8"),"official_station_with_alias",
                            np.where(record.disposition.eq("baseline"),"v1.2_registry","candidate_only")))
    return record


def exploratory(output):
    ag=csv(PRIOR/"airgradient_history_sample.csv")
    ag["station_id"]="cmt8"
    ag["quality_flag"]="calibration_or_aggregation_difference_unresolved"
    ag["units"]="µg/m³"
    ag["release_role"]="exploratory_same_physical_device"
    fields=csv(PRIOR/"multi_pollutant_forecast_observation.csv")
    fields["pilot_record_id"]=[f"exploratory-{i:04}" for i in range(1,len(fields)+1)]
    fields["release_role"]="exploratory"
    aod=csv(PRIOR/"aod_forecast_overlap.csv")
    aod["release_role"]="exploratory_same_column_different_products"
    available=csv(PRIOR/"pollutant_availability_matrix.csv")
    return {"airgradient_comparison":(ag,["api_location_id","variable","bucket","timebucket_utc"]),
            "exploratory_multi_pollutant":(fields,["pilot_record_id"]),
            "exploratory_aod":(aod,["station_id","init_time_utc","lead_h","variable"]),
            "exploratory_pollutant_availability":(available,["variable"])}


def preserve_core(output):
    baseline=CORE/"release_manifest.json"
    if digest(baseline)!=CORE_RELEASE_SHA:
        raise cp.CheckpointError("Frozen V1.2 manifest hash mismatch")
    manifest=cp.load(baseline)
    keep=[name for name in manifest["file_sha256"] if name.startswith(("csv/","parquet/"))]
    original_counts=manifest["rows"]
    for rel in [*keep,CORE_DB]:
        path=CORE/rel
        target=output/rel if rel!=CORE_DB else output/DB
        if digest(path)!=manifest["file_sha256"][rel]:
            raise cp.CheckpointError(f"Frozen V1.2 file differs from manifest: {rel}")
        copy2(path,target)
        if digest(target)!=manifest["file_sha256"][rel]:
            raise cp.CheckpointError(f"Core copy differs: {rel}")
    for tab in original_counts:
        pd.read_csv(output/"csv"/(tab+".csv"),nrows=35).to_csv(output/"preview"/(tab+"_preview.csv"),index=False)
    copy2(baseline,output/"provenance"/"v1_2_release_manifest.json")
    copy2(CORE/"schema.json",output/"provenance"/"v1_2_schema.json")
    copy2(CORE/"dashboard.html",output/"v1_2_dashboard.html")
    for item in BENCH_FILES:
        copy2(ROOT/"data/v12_work"/item,output/"benchmark"/item)
        pd.read_csv(output/"benchmark"/item,nrows=35).to_csv(output/"preview"/(item.removesuffix(".csv")+"_preview.csv"),index=False)
    return original_counts


def verified_candidate(through,output,include_completed=False):
    if output.exists():
        raise cp.CheckpointError("Candidate path exists. Select a fresh staging directory.")
    for subdir in [*TRANSFORMS,"preview","provenance","benchmark","docs"]:
        (output/subdir).mkdir(parents=True,exist_ok=True)
    original_counts=preserve_core(output)
    native,keys,daily,sources,batches,date_range=assets_and_coverage(through,include_completed)
    forecasts,verified,paired,lead,duplicates,labels=integrated(native)
    native_labels=native.merge(labels[["station_id","variable","valid_time_utc","pm25_observed"]],
                               on=["station_id","variable","valid_time_utc"],how="left",validate="many_to_one")
    tables={"native_forecasts":(native,KEY),"native_expected_actual_coverage":(keys,
            ["forecast_source","init_time_utc","lead_time_hours"]),
            "native_daily_coverage":(daily,["forecast_source","init_date_utc"]),
            "native_source_manifest":(sources,["forecast_source","asset_id","asset_sha256"]),
            "native_core_overlap":(duplicates,KEY),
            "course_forecasts":(forecasts,KEY),"course_forecast_verification":(verified,KEY),
            "course_paired_model_comparison":(paired,PAIRKEY),
            "course_lead_summary":(lead,["station_id","forecast_source","lead_time_hours"]),
            "station_registry":(station_registry(),["registry_row_id"]),
            "source_registry":(existing_sources(),["source_id"]),**exploratory(output)}
    reports={}
    with sqlite3.connect(output/DB) as db:
        db.execute("PRAGMA foreign_keys=ON")
        for name,(table,key) in tables.items():
            reports[name]=export(name,table,key,db,output)
        db.execute("CREATE VIEW v_course_labeled_forecasts AS SELECT * FROM course_forecast_verification WHERE label_present=1")
        db.execute("CREATE VIEW v_course_common_labeled AS SELECT * FROM course_paired_model_comparison WHERE label_present=1")
        db.execute("CREATE VIEW v_course_observations AS SELECT * FROM air_observations WHERE usable=1")
        if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or db.execute("PRAGMA foreign_key_check").fetchone():
            raise cp.CheckpointError("SQLite integrity check failed")
        for name, count in original_counts.items():
            if db.execute(f"SELECT count(*) FROM {name}").fetchone()[0]!=count:
                raise cp.CheckpointError(f"Frozen SQLite table no longer has expected row count: {name}")
    basic={name:int(original_counts[name]) for name in original_counts}
    native_stats=native_labels.groupby("forecast_source").agg(
        forecast_rows=("pm25_forecast","size"),runs=("forecast_run_id","nunique"),pairs=("pm25_observed","count"),
        first_init_utc=("init_time_utc","min"),last_init_utc=("init_time_utc","max"),
        first_valid_utc=("valid_time_utc","min"),last_valid_utc=("valid_time_utc","max")).to_dict("index")
    nat_common=native_labels.loc[native_labels.forecast_source.eq("NOAA"),PAIRKEY+["pm25_observed"]].merge(
        native_labels.loc[native_labels.forecast_source.eq("CAMS"),PAIRKEY],on=PAIRKEY,validate="one_to_one")
    comparison=dict(pairs=len(nat_common),labeled_pairs=int(nat_common.pm25_observed.notna().sum()),
                    unique_labeled_hours=int(nat_common.loc[nat_common.pm25_observed.notna(),"valid_time_utc"].nunique()))
    minutes=verified.loc[verified.label_present,["station_id","valid_time_utc"]].drop_duplicates()
    audit=dict(version=VERSION,core_parent="v1.2",official_sources=5,core_station_registry_rows=9,
               official_forecast_stations=int(forecasts.station_id.nunique()),forecast_pollutants=["pm25"],
               air_variables=sorted(read_core("air_observations").variable.unique()),
               weather_variables=sorted(read_core("weather_observations").variable.unique()),
               forecast_rows=len(forecasts),forecast_label_rows=int(verified.label_present.sum()),
               independent_labeled_station_hours=len(minutes),official_paired_rows=len(paired),
               official_paired_label_rows=int(paired.label_present.sum()),latest_completed_july_day=through,
               core_forecast_rows=len(forecasts)-int(forecasts.data_track.eq("native_extension").sum()),
               native_init_dates=list(date_range),
               native_completed_days=int((pd.Timestamp(date_range[-1])-pd.Timestamp(date_range[0])).days+1),
               native_planned_keys=int(len(keys)),native_verified_keys_including_unreleased=int(keys.in_cache.sum()),
               native_rows=len(native),native_label_rows=int(native_labels.pm25_observed.notna().sum()),
               native_unique_labeled_hours=int(native_labels.loc[native_labels.pm25_observed.notna(),"valid_time_utc"].nunique()),
               native_added_unique_rows=int(forecasts.data_track.eq("native_extension").sum()),
               native_core_duplicate_keys=len(duplicates),native_core_duplicates_with_value_disagreement=int(
                   (~duplicates.same_value_within_tolerance).sum()),
               native_core_duplicates_with_different_message_sha256=int((~duplicates.same_message_sha256).sum()),
               native_core_max_abs_value_difference=float(duplicates.value_abs_difference.max()) if len(duplicates) else None,
               course_init_range=[forecasts.init_time_utc.min(),forecasts.init_time_utc.max()],
               course_valid_range=[forecasts.valid_time_utc.min(),forecasts.valid_time_utc.max()],
               native_stats=native_stats,native_common=comparison,core_logical_rows=basic,
               additional_tables=reports,sqlite_views=["v_course_observations","v_course_labeled_forecasts","v_course_common_labeled"],
               batches=batches, sqlite_integrity="ok",source_core_manifest_sha256=CORE_RELEASE_SHA)
    cp.save(output/"provenance"/"release_validation.json",audit)
    print({k:v for k,v in audit.items() if k not in {"core_logical_rows","additional_tables","batches"}},flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through",type=int,required=True)
    parser.add_argument("--output",type=Path,default=STAGING)
    parser.add_argument("--include-completed",action="store_true",
                        help="Include the largest adjacent complete interval around the verified July scope")
    args=parser.parse_args()
    if not 7<=args.through<=31:
        parser.error("Minimum official native interval is July 1 through July 7")
    verified_candidate(args.through,args.output,args.include_completed)


if __name__=="__main__":
    main()
