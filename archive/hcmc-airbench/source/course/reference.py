"""Recover bounded, private consulate measurements and pair existing gridded fields."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET

import pandas as pd

from sources import OPENAQ
from v2 import checkpoint as cp, construction_pilot as previous
from v2.common import ROOT
from course.native import CORE, WORK, zulu

OUT = WORK / "research_reference"
OLD = ROOT / "data" / "v2_work"


def cached(name, key, known):
    old = OLD/"raw/stations"/(name+".body")
    newer = previous.WORK/"station_inputs"/(name+".gz")
    if old.is_file():
        body = old.read_bytes()
        row = known[name]
        if previous.digest(body) != row.sha256:
            raise cp.CheckpointError("Reference snapshot hash mismatch")
        return body, dict(http_status=int(row.http_status),received_at_utc=row.received_at_utc,sha256=row.sha256,
                          response_body_bytes=len(body),url=OPENAQ+key,reuse="prior_feasibility")
    saved = cp.load(newer.with_suffix(".json"))
    if saved and cp.matches(newer,saved.get("response_body_bytes"),saved.get("sha256")):
        return newer.read_bytes(),dict(saved,reuse="prior_hardening")
    return previous.online_object(WORK/"raw/consulate"/(name+".gz"), OPENAQ+key)


def save(name, frame):
    cp.write(OUT/(name+".csv"),frame.to_csv(index=False,float_format="%.17g").encode())
    frame.to_parquet(OUT/(name+".parquet"),index=False)


def main():
    import sqlite3
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--healthyair-overlap",action="store_true")
    args=parser.parse_args()
    if args.healthyair_overlap:
        OUT=WORK/"research_reference_overlap"
        obs=pd.read_parquet(CORE/"parquet/air_observations.parquet",
                            columns=["station_id","valid_time_utc","usable","variable"])
        overlap=obs.loc[obs.station_id.str.startswith("healthyair_") & obs.variable.eq("pm25") & obs.usable,"valid_time_utc"]
        from_utc,until_utc=overlap.min(),overlap.max()
    else:
        from_utc=pd.Timestamp("2021-06-30T18:00:00Z")
        until_utc=pd.Timestamp("2021-07-31T17:00:00Z")
    local_start=from_utc.tz_convert("Asia/Ho_Chi_Minh").normalize()
    local_end=(until_utc-pd.Timedelta(microseconds=1)).tz_convert("Asia/Ho_Chi_Minh").normalize()
    checks = pd.read_csv(OLD/"evidence/station_source_probes.csv")
    known = {row.check: row for row in checks.itertuples()}
    xml = (OLD/"raw/stations/open_inventory_7440_2021.body").read_bytes()
    if previous.digest(xml) != known["open_inventory_7440_2021"].sha256:
        raise cp.CheckpointError("Consulate inventory checksum mismatch")
    documents=[xml]
    if local_end.year>2021:
        prefix=OPENAQ+"?list-type=2&prefix=records%2Fcsv.gz%2Flocationid%3D7440%2Fyear%3D2022%2F&max-keys=1000"
        body, event=previous.online_object(WORK/"raw/consulate/inventory-2022.xml",prefix)
        if event["http_status"]!=200:
            raise cp.CheckpointError("2022 reference inventory request failed")
        documents.append(body)
    sizes={}
    for document in documents:
        obj=ET.fromstring(document)
        if obj.findtext("{*}IsTruncated")!="false":
            raise cp.CheckpointError("Reference listing truncated")
        sizes.update({item.findtext("{*}Key"):int(item.findtext("{*}Size"))
                      for item in obj.findall("{*}Contents")})

    def get_day(day):
        key = previous.archive_key(7440,day)
        if key not in sizes:
            return dict(archive_key=key,day_local=day.strftime("%Y-%m-%d"),status="not_in_inventory"), None
        name=key.rsplit("/",1)[-1].removesuffix(".csv.gz")
        try:
            body,receipt = cached(name,key,known)
        except Exception as error:
            return dict(archive_key=key,day_local=day.strftime("%Y-%m-%d"),status="request_failed",**cp.failure(error)),None
        result = dict(archive_key=key,day_local=day.strftime("%Y-%m-%d"),
                      status="received" if receipt.get("http_status")==200 else "request_failed",**receipt)
        if result["status"] != "received":
            return result,None
        if len(body) != sizes[key]:
            raise cp.CheckpointError("Consulate object does not match existing verified inventory")
        raw = pd.read_csv(BytesIO(body),compression="gzip")
        obs = previous.observation_frame(body,7440,21631,10.782773,106.700035)
        if len(obs) != len(raw):
            raise cp.CheckpointError("Unexpected station or parameter in consulate archive object")
        times = obs.valid_time_utc
        local=times.dt.tz_convert("Asia/Ho_Chi_Minh")
        day_start=pd.Timestamp(day.strftime("%Y-%m-%d"),tz="Asia/Ho_Chi_Minh")
        if (local.le(day_start) | local.gt(day_start+pd.Timedelta(days=1))
                | local.dt.minute.ne(0) | local.dt.second.ne(0)).any():
            raise cp.CheckpointError("Timestamp outside consulate archive local day")
        obs["quality_flag"] = obs.value.map(lambda value: "reported_nonnegative_preliminary" if pd.notna(value) and
                    0<=value<float("inf") else ("provider_sentinel_minus999" if value==-999 else "invalid_or_missing"))
        obs["archive_key"]=key
        obs["archive_sha256"]=receipt["sha256"]
        obs["archive_collection_time_utc"]=receipt["received_at_utc"]
        obs["station_id"]="us_consulate_hcmc"
        obs["quality_qualification"]="archive_measurement_no_independent_provider_QA_flag"
        return result,obs

    days = list(pd.date_range(local_start,local_end,freq="D"))
    expected_hours=int((until_utc-from_utc)/pd.Timedelta(hours=1))+1
    with ThreadPoolExecutor(max_workers=7) as pool:
        result=list(pool.map(get_day,days))
    accesses=pd.DataFrame([pair[0] for pair in result])
    samples=pd.concat([pair[1] for pair in result if pair[1] is not None],ignore_index=True)
    samples=samples.loc[samples.valid_time_utc.ge(from_utc)&samples.valid_time_utc.le(until_utc)].copy()
    samples["valid_time_utc"] = samples.valid_time_utc.map(zulu)
    assert not samples.valid_time_utc.duplicated().any()
    labels=samples.set_index("valid_time_utc").value.where(samples.set_index("valid_time_utc").usable)
    core=pd.read_parquet(CORE/"parquet/air_forecasts.parquet")
    selected=[]
    for source,lat,lon in [("NOAA",10.75,106.75),("CAMS",10.8,106.8)]:
        picks=core.loc[core.forecast_source.eq(source) & core.grid_latitude.sub(lat).abs().lt(1e-6) &
                       core.grid_longitude.sub(lon).abs().lt(1e-6) &
                       core.valid_time_utc.ge(from_utc) & core.valid_time_utc.le(until_utc)]
        key=["forecast_source","init_time_utc","valid_time_utc","lead_time_hours"]
        if picks.groupby(key).pm25_forecast.agg(lambda x: x.max()-x.min()).gt(1e-6).any():
            raise cp.CheckpointError("Conflicting V1.2 values for the same reference grid cell")
        picks=picks.sort_values("station_id").drop_duplicates(key)[key+[
            "station_id","pm25_forecast","units","message_sha256","grid_latitude","grid_longitude"]].copy()
        for col in ["init_time_utc","valid_time_utc"]:
            picks[col]=picks[col].map(zulu)
        selected.append(picks)
    forecasts=pd.concat(selected,ignore_index=True)
    forecasts["reference_pm25_ug_m3"]=forecasts.valid_time_utc.map(labels)
    forecasts["reference_station_id"]="us_consulate_hcmc"
    weather=pd.read_parquet(CORE/"parquet/weather_observations.parquet")
    weather=weather.loc[weather.station_id.eq("vvts") & weather.valid_time_utc.ge(from_utc)
                        & weather.valid_time_utc.le(until_utc) & weather.usable].copy()
    weather["valid_time_utc"]=weather.valid_time_utc.map(zulu)
    weather=weather.loc[weather.valid_time_utc.isin(labels.dropna().index)]
    epa=pd.read_csv(OLD/"evidence/epa_reference_sample.csv")
    epa["valid_time_utc"]=pd.to_datetime(epa.valid_time_utc,utc=True).map(zulu)
    overlap=samples.loc[samples.usable,["valid_time_utc","value"]].merge(
        epa,on="valid_time_utc",validate="one_to_one",suffixes=("_openaq","_epa"))
    overlap["values_equal"]=overlap.value_openaq.eq(overlap.value_epa)
    tables={"reference_observations":samples,"reference_archive_coverage":accesses,
            "reference_forecast_pairs":forecasts,"reference_weather_context":weather,
            "reference_epa_alias_overlap":overlap}
    OUT.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(OUT/"reference_research.sqlite") as db:
        for name, frame in tables.items():
            save(name,frame)
            frame.to_sql(name,db,if_exists="replace",index=False)
    stats=dict(period_utc=[from_utc.isoformat(),until_utc.isoformat()],
               expected_days=len(days),expected_nominal_hours=expected_hours,archive_objects=int(accesses.status.eq("received").sum()),
               total_rows=len(samples),usable_hours=int(samples.usable.sum()),sentinel_rows=int(samples.value.eq(-999).sum()),
               missing_nominal_hours=expected_hours-len(samples),
               epa_pairs=len(overlap),epa_equal=int(overlap.values_equal.sum()),
               forecast_pairs=forecasts.groupby("forecast_source").reference_pm25_ug_m3.agg(["size","count"]).to_dict("index"),
               weather_unique_labeled_hours=int(weather.valid_time_utc.nunique()),
               license_status="private_research_only_upstream_distribution_and_quality_flags_unresolved")
    cp.save(OUT/"reference_summary.json",stats)
    print(stats,flush=True)


if __name__ == "__main__":
    main()
