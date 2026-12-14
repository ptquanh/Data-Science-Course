"""Audit immutable OpenAQ S3 versions used by a Course Release."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import gzip
import json
from pathlib import Path

import pandas as pd

from globalairbench.openaq import cached_object, rows_from_gzip, timestamp
from globalairbench.processing import at_deployment, check_value, licenses_at
from globalairbench.storage import load, save


def detail(station, files, snapshot, raw, start, end):
    sid = station["station_id"]
    location = station["location_id"]
    selected = station["selected_sensors"]
    table = pd.concat([pd.read_parquet(p, columns=["datetime_utc", "pm25", "pm25_source_key", "pm25_sensor_id"])
                       for p in sorted((snapshot/"table").glob(f"year=*/{sid}.parquet"))]).set_index("datetime_utc")
    outcomes, cadence, offsets = Counter(), Counter(), Counter()
    pm24 = defaultdict(list)
    sensors_at_hour = defaultdict(list)
    rejected_aligned_selected = set()
    samples, missing_files = [], []
    for obj in sorted(files, key=lambda item: item["key"]):
        cached = cached_object(raw, location, obj)
        if cached is None:
            missing_files.append(obj["key"])
            continue
        for row in rows_from_gzip(cached[0], location, audit=True):
            hour = row["datetime_utc"]
            p, sensor, unit = row["pollutant"], row["sensor_id"], row["unit"]
            is_selected = sensor == selected.get(p)
            if isinstance(hour, str):
                year_month = "invalid"
                reason = "invalid_timestamp"
            else:
                if not start <= hour <= end:
                    continue
                year_month = hour.strftime("%Y-%m")
                minute = hour.minute * 60 + hour.second
                if p == "pm25":
                    delta = datetime.fromisoformat(row["native_timestamp"]).utcoffset()
                    offsets[(sensor, int(delta.total_seconds()/60), minute)] += 1
                    pm24[sensor].append(hour)
                if minute or hour.microsecond:
                    reason = "off_hour_timestamp"
                elif not at_deployment(row, station):
                    reason = "coordinate_mismatch"
                elif not licenses_at(station, hour):
                    reason = "license_restriction"
                else:
                    value, error = check_value(row["value"], unit)
                    reason = error or "accepted_observation"
                    if error is None:
                        sensors_at_hour[(p,sensor,hour)].append(value)
                        if p=="pm25" and is_selected and len(samples)<4 and hour in table.index:
                            sample=table.loc[hour]
                            if sample.pm25_source_key==obj["key"]:
                                samples.append(dict(station_id=sid,sensor_id=sensor,native_timestamp=row["native_timestamp"],
                                                    utc=hour.isoformat(),unit=unit,raw_value=row["value"],
                                                    parquet_value=float(sample.pm25),matches=float(sample.pm25)==value,
                                                    source_key=obj["key"]))
                if p=="pm25" and is_selected and reason not in {"off_hour_timestamp","accepted_observation"}:
                    rejected_aligned_selected.add(hour)
            outcomes[(year_month,p,sensor,unit,is_selected,reason)]+=1
            if row.get("source_flag"):
                outcomes[(year_month,p,sensor,unit,is_selected,"source_quality_flag")]+=1
    for sensor, series in pm24.items():
        ordered=sorted(series)
        for previous, current in zip(ordered,ordered[1:]):
            step=current-previous
            label="duplicate_timestamp" if not step else (
                "subhour" if step<timedelta(hours=1) else "one_hour" if step==timedelta(hours=1) else "over_one_hour"
            )
            cadence[(sensor,label)]+=1
    duplicate = sum(len(values)-1 for values in sensors_at_hour.values())
    duplicate_selected = sum(len(values)-1 for (p,s,_),values in sensors_at_hour.items() if selected.get(p)==s)
    conflicting_selected = sum(len(set(values))>1 for (p,s,_),values in sensors_at_hour.items() if selected.get(p)==s)
    row_out=[dict(station_id=sid,provider=station["provider"],month=month,pollutant=p,sensor_id=s,raw_unit=u,
                  frozen_sensor=frozen,reason=r,records=n)
             for (month,p,s,u,frozen,r),n in outcomes.items()]
    return row_out, [dict(station_id=sid,sensor_id=s,native_utc_offset_minutes=m,utc_second_within_hour=sec,records=n)
                     for (s,m,sec),n in offsets.items()], [
        dict(station_id=sid,sensor_id=s,interval_class=kind,pairs=n) for (s,kind),n in cadence.items()
    ], dict(station_id=sid, files=len(files), missing_source_files=missing_files,
            duplicate_extra_valid_records_all_sensors=duplicate,
            duplicate_extra_valid_records_frozen_sensors=duplicate_selected,
            conflicting_duplicate_frozen_sensor_hours=conflicting_selected,
            rejected_on_grid_frozen_pm25_hours=len(rejected_aligned_selected),
            rejected_on_grid_frozen_pm25_hours_still_missing=sum(pd.isna(table.at[hour,"pm25"])
                                                                for hour in rejected_aligned_selected)), samples


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--s3",type=Path,default=Path("data/raw/s3"))
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    manifest=load(args.snapshot/"manifest.json")
    start,end=timestamp(manifest["start_utc"]),timestamp(manifest["end_utc"])
    by_station=defaultdict(list)
    with gzip.open(args.snapshot/"source_inventory.jsonl.gz","rt",encoding="utf8") as stream:
        for line in stream:
            obj=json.loads(line)
            if obj["source"]=="openaq_s3":
                by_station[obj["station_id"]].append(obj)
    def run(s):
        result=detail(s,by_station[s["station_id"]],args.snapshot,args.s3,start,end)
        print(s["station_id"],result[3]["files"],len(result[3]["missing_source_files"]),flush=True)
        return result
    stations=load(args.snapshot/"stations.json")
    with ThreadPoolExecutor(max_workers=5) as pool:
        results=list(pool.map(run,stations))
    for name,i in [("invalid_records_by_station_sensor_month.csv",0),("pm25_native_offsets.csv",1),
                   ("pm25_cadence.csv",2),("s3_parquet_samples.csv",4)]:
        pd.DataFrame([entry for result in results for entry in result[i]]).to_csv(args.output/name,index=False)
    findings=pd.DataFrame([entry for result in results for entry in result[0]])
    findings.groupby(["pollutant","raw_unit","reason"],dropna=False).records.sum().reset_index().to_csv(
        args.output/"invalid_records_summary.csv",index=False)
    details=[r[3] for r in results]
    samples=[entry for result in results for entry in result[4]]
    save(args.output/"s3_audit.json",dict(stations=details,raw_rows=int(findings.records.sum()),
        source_files=sum(x["files"] for x in details),
        off_hour_pm25=int(findings.loc[findings.pollutant.eq("pm25")&findings.reason.eq("off_hour_timestamp"),"records"].sum()),
        rejected_frozen_pm25_hours=sum(x["rejected_on_grid_frozen_pm25_hours_still_missing"] for x in details),
        source_parquet_samples=len(samples), source_parquet_sample_matches=sum(x["matches"] for x in samples)))
    assert not any(x["missing_source_files"] for x in details)
    assert len(samples)>=4 and all(x["matches"] for x in samples)


if __name__=="__main__":
    main()
