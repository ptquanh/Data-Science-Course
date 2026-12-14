"""Compare S3 and authenticated hourly receipts on frozen sensor/time keys."""
import argparse
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from math import isclose
from pathlib import Path

import pandas as pd

from globalairbench.live import live_rows
from globalairbench.openaq import archive_rows, timestamp
from globalairbench.processing import conversion, prepare_measurements
from globalairbench.release import pinned_archive
from globalairbench.storage import load, save


def values(rows, station, start, end):
    raw = (dict(row, source_decimal=row["value"]) for row in rows)
    valid, _, _ = prepare_measurements(raw,station,start,end)
    selected=station["selected_sensors"]
    result={}
    for row in sorted(valid,key=lambda item:(item["aq_fetched_at"],item["source_key"])):
        if selected.get(row["pollutant"])==row["sensor_id"]:
            result[row["pollutant"],row["sensor_id"],row["datetime_utc"]]=row
    return result


def reconcile(snapshot, raw, out):
    records, summaries = [], []
    pins=pinned_archive(snapshot)
    for s in load(snapshot/"stations.json"):
        sid=s["station_id"]
        api=list(live_rows(raw/"live",s))
        if not api:
            continue
        start,end=min(timestamp(r["datetime_utc"]) for r in api),max(timestamp(r["datetime_utc"]) for r in api)
        latest=values(api,s,start,end)
        # Compare actual observed UTC days in contiguous runs. A retired sensor
        # with an empty recent query does not trigger an all-history scan.
        days=sorted({hour.date() for _,_,hour in latest})
        groups=[]
        for day in days:
            if groups and day-groups[-1][-1]==timedelta(days=1):
                groups[-1].append(day)
            else:
                groups.append([day])
        raw_rows=[]
        for group in groups:
            first=max(start,pd.Timestamp(group[0],tz="UTC").to_pydatetime())
            last=min(end,(pd.Timestamp(group[-1],tz="UTC")+pd.Timedelta(hours=23)).to_pydatetime())
            raw_rows.extend(archive_rows(raw/"s3",s,first,last,pins.get(sid,())))
        archive=values(raw_rows,s,start,end)
        count=defaultdict(lambda:dict(api=0,overlap=0,exact=0,float_roundoff=0,different=0))
        for key,a in latest.items():
            p,sensor,hour=key
            count[p]["api"]+=1
            b=archive.get(key)
            if b is None:
                continue
            count[p]["overlap"]+=1
            match="exact" if a["value"]==b["value"] else (
                "float_roundoff" if isclose(a["value"],b["value"],abs_tol=1e-8,rel_tol=0) else "different"
            )
            count[p][match]+=1
            raw_decimal = Decimal(str(b["source_decimal"]))
            mass = raw_decimal * Decimal(str(conversion(1,b["unit"])))
            rounded = float(mass.quantize(Decimal(1).scaleb(mass.adjusted()-2),rounding=ROUND_HALF_UP))
            delta = a["value"]-b["value"]
            explanation = (
                "equal" if match=="exact" else
                "api_matches_s3_rounded_to_3_significant_digits_half_up"
                if isclose(a["value"],rounded,abs_tol=1e-8,rel_tol=0) else
                "source_revision_or_aggregation_unresolved"
            )
            records.append(dict(station_id=sid,pollutant=p,sensor_id=sensor,measurement_end_utc=hour.isoformat(),
                                s3_native_timestamp=b.get("native_timestamp"),s3_value=b["value"],
                                api_value=a["value"],delta=delta,category=match,s3_raw_value=b["source_decimal"],s3_raw_unit=b["unit"],
                                s3_rounded_three_significant_digits=rounded,explanation=explanation,
                                selected_source="openaq_s3",s3_key=b["source_key"],api_endpoint=a["source_key"],
                                api_source_flag=a.get("source_flag",False)))
        summaries.extend(dict(station_id=sid,pollutant=p,**item) for p,item in sorted(count.items()))
    df=pd.DataFrame(records)
    df.to_csv(out/"s3_api_overlap.csv",index=False)
    pd.DataFrame(summaries).to_csv(out/"s3_api_overlap_by_station.csv",index=False)
    conflicts=df.loc[df.category.ne("exact")]
    conflicts.to_csv(out/"s3_api_conflicts.csv",index=False)
    keys=["station_id","sensor_id","measurement_end_utc"]
    pm=df.loc[df.pollutant.eq("pm25")].copy()
    pm["measurement_end_utc"]=pd.to_datetime(pm.measurement_end_utc,utc=True)
    alignment={}
    for shift in (-1,0,1):
        moved=pm.assign(measurement_end_utc=pm.measurement_end_utc+pd.Timedelta(hours=shift))
        paired=pm.merge(moved,on=keys,suffixes=("_archive","_api"))
        alignment[str(shift)]=dict(pairs=len(paired),
                                   equal_at_1e_8=int(paired.s3_value_archive.sub(paired.api_value_api).abs().le(1e-8).sum()))
    summary=dict(by_category={str(k):int(v) for k,v in df.category.value_counts().items()},
                 by_explanation={str(k):int(v) for k,v in df.explanation.value_counts().items()},
                 pm25_alignment=alignment,

                 rows=len(records),pm25_rows=int(df.pollutant.eq("pm25").sum()),
                 pm25_conflicts=int(conflicts.pollutant.eq("pm25").sum()),
                 checked_stations=len({item["station_id"] for item in summaries}))
    assert len(df)>0 and summary["pm25_rows"]>0 and df.category.eq("exact").any()
    save(out/"reconciliation.json",summary)
    print(summary,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--raw",type=Path,default=Path("data/raw"))
    args=parser.parse_args()
    reconcile(args.snapshot,args.raw,args.output)


if __name__=="__main__":
    main()
