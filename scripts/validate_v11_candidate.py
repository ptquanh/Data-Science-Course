"""Build and compare the v1.1 candidate before publishing it."""
import argparse
import os
import shutil
from collections import Counter
from pathlib import Path

import duckdb
import pandas as pd

from globalairbench.openaq import timestamp
from globalairbench.release import VIEW, check_release, release_data, sha256, view
from globalairbench.stations import POLLUTANTS
from globalairbench.storage import load, save, write


def editions(old,new,out):
    old_result=check_release(old)
    result=check_release(new)
    old_stations=load(old/"stations.json")
    new_stations=load(new/"stations.json")
    assert {s["station_id"]:s["selected_sensors"] for s in old_stations} == {
        s["station_id"]:s["selected_sensors"] for s in new_stations
    }
    previous=load(old/"splits.json")
    current=load(new/"splits.json")
    assert previous["splits"]["train"]==current["splits"]["train"]
    assert previous["splits"]["validation"]==current["splits"]["validation"]
    assert previous["splits"]["test"][0]==current["splits"]["test"][0]
    old_schema={c["name"] for c in load(old/"schema.json")["columns"]}
    new_schema={c["name"] for c in load(new/"schema.json")["columns"]}
    columns=[]
    for p in POLLUTANTS:
        columns.extend([f"o.{p} AS old_{p}",f"n.{p} AS new_{p}",
                        f"n.{p}_aq_source AS new_{p}_source"])
    with duckdb.connect() as con:
        con.execute("SET TimeZone='UTC'")
        for root, name in [(old,"old_release"),(new,"new_release")]:
            pattern=(root/"table/year=*/*.parquet").resolve().as_posix().replace("'","''")
            con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{pattern}', hive_partitioning=false)")
        con.execute("CREATE TEMP TABLE delta AS SELECT "
                    "coalesce(o.station_id,n.station_id) AS station_id, coalesce(o.datetime_utc,n.datetime_utc) AS utc,"
                    "o.station_id IS NOT NULL AS old_row, n.station_id IS NOT NULL AS new_row, "
                    +", ".join(columns)+
                    " FROM old_release o FULL OUTER JOIN new_release n USING(station_id, datetime_utc)")
        totals=[]
        for p in POLLUTANTS:
            values=con.execute(f"""SELECT
                count(*) FILTER (WHERE old_{p} IS NULL AND new_{p} IS NOT NULL AND old_row),
                count(*) FILTER (WHERE new_{p} IS NOT NULL AND NOT old_row),
                count(*) FILTER (WHERE old_{p} IS NOT NULL AND new_{p} IS NULL),
                count(*) FILTER (WHERE old_{p} IS NOT NULL AND new_{p} IS NOT NULL AND old_{p}<>new_{p}),
                count(*) FILTER (WHERE new_{p}_source='openaq_v3' AND new_{p} IS NOT NULL),
                count(DISTINCT station_id) FILTER (WHERE new_{p}_source='openaq_v3' AND new_{p} IS NOT NULL)
                FROM delta""").fetchone()
            totals.append(dict(zip(["pollutant","filled_existing_hours","valid_in_new_hours","removed","corrected",
                                    "api_selected","stations_with_api"],[p,*values])))
        pm_diff=con.execute("""SELECT station_id,utc,old_row,new_row,old_pm25,new_pm25,new_pm25_source
            FROM delta WHERE old_pm25 IS DISTINCT FROM new_pm25 ORDER BY station_id,utc""").fetchdf()
        no_receipt=con.execute("""SELECT count(*) FROM new_release
            WHERE pm25 IS NOT NULL AND (pm25_fetched_at IS NULL OR pm25_fetched_at < datetime_utc)""").fetchone()[0]
        no_old_rows=con.execute("SELECT count(*) FROM delta WHERE NOT new_row").fetchone()[0]
        conflicts=pd.read_csv(out/"s3_api_conflicts.csv")
        con.register("source_conflicts",conflicts)
        # Reconciliation covers the same collection period and frozen IDs.
        winner_errors=0
        for p in POLLUTANTS:
            winner_errors+=con.execute(f"""SELECT count(*) FROM source_conflicts c
                JOIN new_release n ON c.station_id=n.station_id AND CAST(c.measurement_end_utc AS TIMESTAMPTZ)=n.datetime_utc
                WHERE c.pollutant=? AND (n.{p}_aq_source IS DISTINCT FROM 'openaq_s3'
                OR n.{p} IS NULL OR ABS(n.{p}-c.s3_value)>1e-8)""",[p]).fetchone()[0]
        duplicate_times=con.execute("SELECT count(*) FROM delta WHERE NOT old_row").fetchone()[0]
    assert not no_receipt and not no_old_rows and not winner_errors
    assert totals[0]["api_selected"]>0
    assert any(t["filled_existing_hours"] or t["valid_in_new_hours"] for t in totals)
    pm_diff.to_csv(out/"pm25_edition_deltas.csv",index=False)
    pd.DataFrame(totals).to_csv(out/"edition_deltas_by_pollutant.csv",index=False)
    save(out/"edition_comparison.json",dict(before=old_result,after=result,added_grid_rows=duplicate_times,
         schema_added=sorted(new_schema-old_schema),schema_removed=sorted(old_schema-new_schema),
         split_before=previous["splits"],split_after=current["splits"],pollutants=totals,
         missing_or_future_pm25_receipts=no_receipt,old_rows_removed=no_old_rows,conflict_winner_errors=winner_errors))
    print(totals,flush=True)


def verify_features(candidate,out):
    from globalairbench.forecast import FEATURES
    from globalairbench.processing import WEATHER

    lags = (1,3,6,12,24,48)
    lag_sql = ", ".join(f"lag(pm25,{h}) over station_hour AS actual_{h}" for h in lags)
    lag_columns = ", ".join(f"pm25_lag{h}" for h in lags)
    mismatches = ", ".join(f"count(*) filter (WHERE pm25_lag{h} IS DISTINCT FROM actual_{h})" for h in lags)
    with duckdb.connect() as con:
        con.execute("SET TimeZone='UTC'")
        view(con,candidate)
        result=con.execute(f"""
            WITH features AS (
                SELECT datetime_utc,pm25,pm25_valid,{lag_columns},pm25_rolling_mean_24h,{lag_sql},
                       lag(datetime_utc) over station_hour AS prior,
                       count(pm25) over prior_hours AS observed,
                       avg(pm25) over prior_hours AS prior_mean
                FROM {VIEW}
                WINDOW station_hour AS (PARTITION BY station_id ORDER BY datetime_utc),
                       prior_hours AS (PARTITION BY station_id ORDER BY datetime_utc ROWS BETWEEN 24 PRECEDING AND 1 PRECEDING)
            )
            SELECT count(*), {mismatches},
                   count(*) filter(WHERE prior IS NOT NULL AND epoch(datetime_utc-prior)<>3600),
                   count(*) filter(WHERE (observed<>24 AND pm25_rolling_mean_24h IS NOT NULL)
                                  OR (observed=24 AND (pm25_rolling_mean_24h IS NULL OR abs(pm25_rolling_mean_24h-prior_mean)>1e-8))),
                   count(*) filter(WHERE pm25_valid IS DISTINCT FROM (pm25 IS NOT NULL) OR pm25<0)
            FROM features
        """).fetchone()
    assert not any(result[1:])
    assert not set(WEATHER).intersection(FEATURES)
    entry=dict(status="PASS",rows=result[0],lag_mismatches=dict(zip(lags,result[1:7])),
               non_hourly_steps=result[7],rolling_mismatches=result[8],target_mask_errors=result[9],
               operational_features=list(FEATURES),weather_features_in_operational_model=[])
    save(out/"feature_verification.json",entry)
    print(entry,flush=True)


def seal(old,candidate,out,release):
    check_release(old)
    verified=check_release(candidate)
    comparison=load(out/"edition_comparison.json")
    quality=load(out/"s3_audit.json")
    feature=load(out/"feature_verification.json")
    obs=load(out/"reconciliation.json")
    api=load(out/"integration"/"OPENAQ_INTEGRATION.json")
    weather=load(out/"integration"/"PUBLIC_INTEGRATION.json")
    operational=load(out/"operational_forecast.json")["stations"]
    recommendation=load(out/"recommendation_smoke.json")
    states=load(candidate/"live_status.json")
    assert len(states)==66 and all(item["http_status"]==200 for item in states.values())
    assert comparison["after"]==verified and feature["rows"]==verified["rows"] and feature["status"]=="PASS"
    assert quality["source_parquet_samples"]==quality["source_parquet_sample_matches"]
    assert obs["pm25_rows"]>0 and comparison["conflict_winner_errors"]==0
    assert api["status"]==weather["status"]=="pass" and load(out/"idempotency.json")["status"]=="PASS"
    live_ok=[sid for sid,result in operational.items() if result["status"]=="OK"]
    assert "openaq-3276359-cmt8" in live_ok and len(live_ok)>1
    assert all(len(operational[sid]["predictions"])==24 and len(recommendation[sid])==2 for sid in live_ok)
    assert all(timestamp(p["target_utc"])>timestamp(operational[sid]["issued_at_utc"])
               for sid in live_ok for p in operational[sid]["predictions"])
    unit=(out/"unit-test.txt").read_text(encoding="utf-8-sig")
    live=(out/"integration-test.txt").read_text(encoding="utf-8-sig")
    assert "passed" in unit and "failed" not in unit and "2 passed" in live and "failed" not in live
    cwd=Path.cwd().resolve()
    source,dest=candidate.resolve(),release.resolve()
    if (cwd not in source.parents or dest.parent!=cwd/"releases" or dest.exists()
            or source==old.resolve() or dest==old.resolve()):
        raise ValueError("Require a provisional dataset and a new release path inside this project")
    eligibility = load(out/"station_eligibility.json")
    assert eligibility["counts"]["dataset_station"] == 66
    assert eligibility["counts"]["live_forecast_smoke_passed"] == len(live_ok)
    names = ("station_eligibility.json", "station_eligibility_by_horizon.csv")
    manifest = load(candidate/"manifest.json")
    entries = [item for item in manifest["artifacts"] if item["path"] not in names]
    for name in names:
        target = candidate/name
        shutil.copyfile(out/name,target)
        entries.append(dict(path=name,bytes=target.stat().st_size,sha256=sha256(target)))
    entries.sort(key=lambda item:item["path"])
    manifest["artifacts"] = entries
    manifest["station_eligibility"] = eligibility["counts"]
    save(candidate/"manifest.json",manifest)
    checks = entries + [dict(path="manifest.json",sha256=sha256(candidate/"manifest.json"))]
    write(candidate/"SHA256SUMS","".join(f"{item['sha256']}  {item['path']}\n" for item in checks).encode())
    assert check_release(candidate)==verified
    os.rename(source,dest)
    assert check_release(dest)==verified
    print(f"Sealed {dest.name}: {verified}",flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old",type=Path)
    parser.add_argument("candidate",type=Path)
    parser.add_argument("validation",type=Path)
    parser.add_argument("--raw",type=Path,default=Path("data/raw"))
    parser.add_argument("--publish",type=Path)
    args=parser.parse_args()
    root=args.validation
    if args.publish:
        seal(args.old,args.candidate,root,args.publish)
        return
    source=load(args.old/"manifest.json")
    demos=load(root/"collection-demo.json")
    remaining=load(root/"collection-remaining.json")
    assert demos["cutoff"]==remaining["cutoff"]
    statuses=demos["stations"]|remaining["stations"]
    stations=load(args.old/"stations.json")
    assert set(statuses)=={s["station_id"] for s in stations}
    weather=load(root/"weather.json")
    assert weather and weather["archive_failures"]==0
    paths=[str(p) for p in (args.raw/"weather"/"era5").glob("*.json")]
    if not args.candidate.exists():
        manifest=release_data(args.candidate,args.raw,stations,stations,paths,timestamp(source["start_utc"]),
                              timestamp(demos["cutoff"]),base_snapshot=args.old,live_status=statuses)
        print({k:manifest[k] for k in ("rows","valid_pm25","station_count","columns","freshness")},flush=True)
    editions(args.old,args.candidate,root)
    verify_features(args.candidate,root)


if __name__=="__main__":
    main()
