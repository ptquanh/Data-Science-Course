"""Acquire and verify contiguous CMT8 native-resolution forecast batches."""
import argparse
import calendar
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import hashlib
import math
from pathlib import Path
from time import perf_counter, sleep

import pandas as pd
import requests

import noaa as n
from v2 import cams_pilot as cams, checkpoint as cp, noaa_pilot as noaa
from v2.common import ROOT, now

WORK = ROOT / "data" / "course_work"
RAW = WORK / "raw"
EVIDENCE = WORK / "evidence"
CORE = ROOT / "releases" / "v1.2"
OLD = ROOT / "data" / "v2_work" / "raw"
JULY = datetime(2026, 7, 1, tzinfo=timezone.utc)
CYCLES = {"NOAA": (0, 6, 12, 18), "CAMS": (0, 12)}
LEADS = {"NOAA": tuple(range(12, 73, 3)), "CAMS": tuple(range(12, 73))}
POINT = {"cmt8": cams.POINTS["cmt8"]}


def zulu(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def expected(source, first, last, month=JULY):
    for day in range(first, last+1):
        for hour in CYCLES[source]:
            init = month.replace(day=day, hour=hour)
            for lead in LEADS[source]:
                yield init, lead


def normalized(row, *, asset_sha, asset_id, mode, collected_at):
    return dict(forecast_source=row["source"], station_id=row["station_id"], variable="pm25",
                init_time_utc=zulu(datetime.fromisoformat(row["init_time_utc"])),
                valid_time_utc=zulu(datetime.fromisoformat(row["valid_time_utc"])), lead_time_hours=row["lead_h"],
                pm25_forecast=row["value"], units="µg/m³", native_units=row["native_units"],
                grid_latitude=row["grid_lat"], grid_longitude=row["grid_lon"],
                message_sha256=row["message_sha256"], asset_sha256=asset_sha, asset_id=asset_id,
                message_byte_start=row.get("path_byte_start",row.get("byte_start")),
                message_byte_size=row["path_byte_size"] if "path_byte_size" in row else row["byte_end"]-row["byte_start"]+1,
                collected_at_utc=collected_at, origin=mode)


def baseline_noaa():
    columns = ["forecast_source", "station_id", "init_time_utc", "lead_time_hours",
               "pm25_forecast", "message_sha256", "grid_latitude", "grid_longitude"]
    df = pd.read_parquet(CORE/"parquet/air_forecasts.parquet", columns=columns)
    df = df.loc[df.forecast_source.eq("NOAA") & df.station_id.eq("cmt8")]
    return {(row.init_time_utc.to_pydatetime(), row.lead_time_hours): row
            for row in df.itertuples()}


def old_noaa(init, lead, baseline):
    key = f"{init:%Y%m%d%H}-{lead:03d}"
    case = OLD / "noaa" / "temporal" / key
    receipt = cp.load(case/"receipt.json")
    if receipt:
        raw = (case/"pm25.grib2").read_bytes()
        index_raw = (case/"inventory.idx").read_bytes()
        item = receipt["assets"]["pm25"]
        url = n.obj_url(init, lead)
        verified_index = noaa.parse_index(index_raw)
        noaa.verify_field(raw,item,url,noaa.span(verified_index,"pm25",init,lead),"pm25",None)
        rows, _ = noaa.decode(raw,init,lead,"pm25",POINT,item)
        return normalized(rows[0],asset_sha=item["message_sha256"],asset_id=url,
                          mode="legacy_raw_reverified",collected_at=item["received_at_utc"]), 0
    core = baseline.get((init,lead))
    cache_path = n.CACHE / f"{init:%Y%m}" / (key+".json")
    record = cp.load(cache_path) if core is not None else None
    if record:
        point = record["points"]["cmt8"]
        metadata = record["metadata"]
        if (record["url"] != n.obj_url(init,lead) or record["payload_sha256"] != core.message_sha256
                or record["units"] != "[10^-6g/m^3]" or record["payload_bytes"] != record["end_byte"]-record["start_byte"]+1
                or datetime.fromisoformat(record["init"]) != init
                or datetime.fromisoformat(record["valid"]) != init+timedelta(hours=lead)
                or int(metadata["GRIB_REF_TIME"].split()[0]) != int(init.timestamp())
                or int(metadata["GRIB_VALID_TIME"].split()[0]) != int((init+timedelta(hours=lead)).timestamp())
                or not math.isclose(point["nearest"],core.pm25_forecast,rel_tol=1e-6,abs_tol=5e-6)
                or not math.isclose(point["lat"],core.grid_latitude,abs_tol=1e-8)
                or not math.isclose(point["lon"],core.grid_longitude,abs_tol=1e-8)):
            raise cp.CheckpointError("Existing NOAA extraction fails baseline agreement")
        row = dict(source="NOAA", station_id="cmt8", init_time_utc=record["init"],valid_time_utc=record["valid"],
                   lead_h=lead,value=point["nearest"],grid_lat=point["lat"],grid_lon=point["lon"],
                   native_units=record["units"],message_sha256=record["payload_sha256"],
                   byte_start=record["start_byte"],byte_end=record["end_byte"])
        return normalized(row,asset_sha=record["payload_sha256"],asset_id=record["url"],
                          mode="core_decode_receipt_reused",collected_at=record.get("collected_at_utc")), 0
    return None


def noaa_field(init, lead, baseline):
    cached = old_noaa(init,lead,baseline)
    if cached:
        return cached
    bucket = "july2026" if (init.year,init.month)==(2026,7) else "native"
    dest = RAW/"noaa"/bucket/f"{init:%Y%m%d%H}-{lead:03d}"
    prior = cp.load(dest/"pm25.json") or {}
    for attempt in range(3):
        try:
            result = noaa.fetch_case(bucket,init+timedelta(hours=lead),["pm25"],POINT,
                                     lead=lead,root=RAW/"noaa")
            break
        except requests.RequestException as error:
            status = cp.failure(error)["http_status"]
            if status in (401, 403, 404, 412) or attempt == 2:
                raise
            sleep(1.5*(attempt+1))
    item = result["assets"]["pm25"]
    valid_local = prior.get("state") in {"complete","prepared"} and (
        prior.get("evidence",{}).get("received_at_utc") == item["received_at_utc"])
    return normalized(result["rows"][0],asset_sha=item["message_sha256"],asset_id=item["url"],
                      mode="native_checkpoint",collected_at=item["received_at_utc"]), (
        0 if valid_local else item["response_body_bytes"]+result["index"]["response_body_bytes"])


def labels():
    data = pd.read_parquet(CORE/"parquet/air_observations.parquet")
    data = data.loc[data.station_id.eq("cmt8") & data.variable.eq("pm25") & data.source.eq("OpenAQ") & data.usable]
    if data.duplicated(["station_id","valid_time_utc"]).any():
        raise cp.CheckpointError("Frozen reference labels are ambiguous")
    return {zulu(row.valid_time_utc): row.value for row in data.itertuples()}


def publish_batch(source, first, last, rows, errors, traffic, elapsed, month=JULY):
    period="" if month==JULY else f"{month:%Y%m}_"
    prefix = f"{period}{source.lower()}_{first:02}_{last:02}"
    refs = labels()
    canonical = {}
    for row in rows:
        key = row["init_time_utc"],row["lead_time_hours"]
        if key in canonical:
            raise cp.CheckpointError("Duplicate native forecast key")
        init = datetime.fromisoformat(key[0])
        if zulu(init+timedelta(hours=key[1])) != row["valid_time_utc"] or (
            row["units"] != "µg/m³" or not math.isfinite(row["pm25_forecast"]) or row["pm25_forecast"] < 0
        ) or len(row["message_sha256"]) != 64:
            raise cp.CheckpointError("Invalid native forecast record")
        canonical[key] = row
    expectation = {(zulu(t),lead) for t,lead in expected(source,first,last,month)}
    if set(canonical)-expectation:
        raise cp.CheckpointError("Out-of-scope native forecast key")
    audit = [dict(forecast_source=source,init_time_utc=stamp,lead_time_hours=lead,
                  valid_time_utc=zulu(datetime.fromisoformat(stamp)+timedelta(hours=lead)),
                  in_cache=(stamp,lead) in canonical, missing_reason=errors.get((stamp,lead), "")) for stamp,lead in sorted(expectation)]
    published = [canonical[key] for key in sorted(canonical)]
    cp.write(EVIDENCE/(prefix+"_keys.csv"),pd.DataFrame(audit).to_csv(index=False).encode())
    cp.write(EVIDENCE/(prefix+"_rows.csv"),pd.DataFrame(published).to_csv(index=False,float_format="%.17g").encode())
    record = dict(source=source,init_month=f"{month:%Y-%m}",first_day=first,last_day=last,expected=len(expectation),
                  actual=len(canonical),missing=len(expectation)-len(canonical),
                  latest_checked_at_utc=now().isoformat(),elapsed_wall_seconds=round(elapsed,3),
                  successful_new_body_bytes=traffic, label_pairs=sum(row["valid_time_utc"] in refs for row in published),
                  unique_labeled_hours=len({row["valid_time_utc"] for row in published if row["valid_time_utc"] in refs}),
                  row_sha256=hashlib.sha256((EVIDENCE/(prefix+"_rows.csv")).read_bytes()).hexdigest(),
                  key_sha256=hashlib.sha256((EVIDENCE/(prefix+"_keys.csv")).read_bytes()).hexdigest(),
                  origins=pd.Series([row["origin"] for row in published],dtype="str").value_counts().to_dict())
    cp.save(EVIDENCE/(prefix+"_batch.json"),record)
    print(record,flush=True)
    return record["missing"]


def collect_noaa(first,last,workers,month=JULY):
    start = perf_counter()
    baseline = baseline_noaa()
    keys = list(expected("NOAA",first,last,month))
    rows, errors, traffic = [],{},0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        work = {pool.submit(noaa_field,init,lead,baseline):(init,lead) for init,lead in keys}
        for i,task in enumerate(as_completed(work),1):
            init,lead = work[task]
            try:
                row,nbytes = task.result()
                rows.append(row)
                traffic += nbytes
            except Exception as error:
                status = cp.failure(error)["http_status"]
                errors[zulu(init),lead] = f"{type(error).__name__} HTTP {status}" if status else type(error).__name__
            if i % 84 == 0 or i == len(keys):
                print(f"NOAA {month:%Y-%m} {first:02}–{last:02} {i}/{len(keys)} done, {len(errors)} failed, {traffic} committed download bytes",flush=True)
    return publish_batch("NOAA",first,last,rows,errors,traffic,perf_counter()-start,month)


def old_cams(month, first, last):
    """Verify the exact original GRIB before reusing complete lead support."""
    if month == JULY:
        old, proof = cams.retrieve("temporal",cams.schedule_jobs()["temporal"][0],root=OLD/"cams")
        selected = [(old, proof["sha256"], proof["request_id"], proof["collected_at_utc"])]
    else:
        base=ROOT/"data/v11_work/cams"
        selected=[]
        for meta in sorted((base/"archive").glob("*.json"))+[base/"august_2026.json"]:
            saved=cp.load(meta) or {}
            if not saved.get("request") or not saved.get("sha256"):
                continue
            bounds=[datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
                    for day in saved["request"]["date"].split("/")]
            if bounds[0]>month.replace(day=last) or bounds[-1]<month.replace(day=first):
                continue
            path=meta.with_suffix(".grib")
            if not cp.matches(path,saved.get("size_bytes",path.stat().st_size),saved["sha256"]):
                raise cp.CheckpointError("Existing CAMS archive view failed checksum")
            proved=cams.proof(path,saved["request"])
            selected.append((path,proved["sha256"],saved["request_id"],saved.get("downloaded_at_utc")))
    observed={}
    for path,sha,asset_id,receipt in selected:
        for raw in cams.decode(path,POINT):
            init=datetime.fromisoformat(raw["init_time_utc"])
            if month.replace(day=first) <= init < month.replace(day=last)+timedelta(days=1):
                key=init,raw["lead_h"]
                row=normalized(raw,asset_sha=sha,asset_id=asset_id,mode="legacy_raw_reverified",collected_at=receipt)
                if key in observed and observed[key]["message_sha256"]!=row["message_sha256"]:
                    raise cp.CheckpointError("Older CAMS archives disagree on the same message")
                observed[key]=row
    return observed


def collect_cams(first,last,month=JULY):
    start=perf_counter()
    root=RAW/"cams"
    observed=old_cams(month,first,last)
    keys=list(expected("CAMS",first,last,month))
    leads=sorted({lead for t,lead in keys if (t,lead) not in observed})
    if month==JULY:
        name=f"july{first:02}_{last:02}_f024_072"
    else:
        name=f"native_{month:%Y%m}_{first:02}_{last:02}"
    traffic=0
    if leads:
        previous=cp.load(root/(name+".json")) or {}
        path,receipt=cams.retrieve(name,cams.request(month.replace(day=first),month.replace(day=last),
                                    leads,[cams.PM25]),root=root)
        previous_result=previous.get("sha256")==receipt["sha256"] and previous.get("state") in {"complete","prepared"}
        for raw in cams.decode(path,POINT):
            key=datetime.fromisoformat(raw["init_time_utc"]),raw["lead_h"]
            if key not in observed:
                observed[key]=normalized(raw,asset_sha=receipt["sha256"],asset_id=receipt["request_id"],
                                         mode="native_checkpoint",collected_at=receipt["collected_at_utc"])
        traffic=0 if previous_result or receipt.get("recovery_note") == "verified_existing_staging" else receipt["bytes"]
    return publish_batch("CAMS",first,last,list(observed.values()),{},traffic,perf_counter()-start,month)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",choices=["NOAA","CAMS"])
    parser.add_argument("first",type=int)
    parser.add_argument("last",type=int)
    parser.add_argument("--workers",type=int,default=10)
    parser.add_argument("--month",default="2026-07")
    args = parser.parse_args()
    month=datetime.strptime(args.month,"%Y-%m").replace(tzinfo=timezone.utc)
    if not 1 <= args.first <= args.last <= calendar.monthrange(month.year,month.month)[1]:
        parser.error("Expected an inclusive interval within the selected month")
    missing = (collect_noaa(args.first,args.last,args.workers,month) if args.source=="NOAA"
               else collect_cams(args.first,args.last,month))
    if missing:
        raise SystemExit(f"{missing} unresolved forecast keys")


if __name__ == "__main__":
    main()
