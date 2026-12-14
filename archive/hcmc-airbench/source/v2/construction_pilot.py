"""Run bounded V2 station, provenance and native PM2.5 construction pilots."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter
import xml.etree.ElementTree as ET

import pandas as pd
import requests

from sources import OPENAQ
from v2 import cams_pilot as cams, checkpoint as cp, noaa_pilot as noaa
from v2.common import ROOT, get, now

ORIGINAL = ROOT / "data" / "v2_work"
WORK = ROOT / "data" / "v2_hardening"
OUT = WORK / "construction"
INIT = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
CAM_LEADS = list(range(12, 73))
NOAA_LEADS = list(range(12, 73, 3))
SITE = "cmt8"
CANDIDATES = {
    "city_aqi_portal": "https://thongtinquantrac.moitruonghcm.vn/en/environment/AQIAuto",
    "vea_week36": "https://vea.mae.gov.vn/quan-trac-moi-truong-dinh-ky/13235/ket-qua-quan-trac-chat-luong-moi-truong-khong-khi-tai-khu-vuc-mien-nam-tuan-36-nam-2026",
    "city_monitoring_program": "https://thuvienphapluat.vn/van-ban/Tai-nguyen-Moi-truong/Quyet-dinh-921-QD-UBND-2026-phe-duyet-Chuong-trinh-quan-trac-tai-nguyen-va-moi-truong-Ho-Chi-Minh-694855.aspx",
}


def digest(body):
    return hashlib.sha256(body).hexdigest()


def write_csv(name, rows):
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    cp.write(OUT / name, frame.to_csv(index=False, float_format="%.12g").encode("utf-8"))
    return frame


def archive_key(location, day):
    return f"records/csv.gz/locationid={location}/year={day:%Y}/month={day:%m}/location-{location}-{day:%Y%m%d}.csv.gz"


def observation_frame(body, location, sensor, lat, lon):
    frame = pd.read_csv(BytesIO(body), compression="gzip")
    frame = frame.loc[frame.location_id.eq(location) & frame.sensors_id.eq(sensor)
                      & frame.parameter.eq("pm25") & frame.lat.sub(lat).abs().lt(.001)
                      & frame.lon.sub(lon).abs().lt(.001) & frame.units.str.contains("g/m", regex=False)].copy()
    frame["valid_time_utc"] = pd.to_datetime(frame.datetime, utc=True)
    frame["usable"] = frame.value.ge(0) & frame.value.lt(float("inf"))
    return frame


def online_object(path, url):
    record_path = path.with_suffix(".json")
    saved = cp.load(record_path)
    if saved and cp.matches(path, saved.get("response_body_bytes"), saved.get("sha256")):
        return path.read_bytes(), dict(saved, reuse="verified_current_cache")
    answer, event = get(url, timeout=20)
    body = answer.content
    event.update(sha256=digest(body), response_type=answer.headers.get("Content-Type"), reuse="new_request")
    if answer.ok:
        cp.write(path, body)
        cp.save(record_path, event)
    return body, event


def native_labels():
    checks = pd.read_csv(ORIGINAL / "evidence" / "live_availability_check.csv")
    observations, receipts = [], []
    for day in (6, 7, 8):
        date = INIT.replace(day=day)
        key = archive_key(3276359, date)
        known = checks.loc[checks.subject.eq(key) & checks.outcome.eq("received")]
        if not known.empty:
            row = known.iloc[-1]
            body = (ORIGINAL / "raw" / "live" / row.blob_path).read_bytes()
            if digest(body) != row.content_sha256:
                raise cp.CheckpointError("Previously received OpenAQ archive failed checksum")
            event = dict(url=OPENAQ+key, received_at_utc=row.completed_at_utc, http_status=int(row.http_status),
                         response_body_bytes=len(body), sha256=row.content_sha256, reuse="verified_prior_ledger")
        else:
            body, event = online_object(WORK / "native" / "openaq" / f"202612{day:02}.gz", OPENAQ+key)
        receipts.append(dict(archive_key=key, **event))
        if event["http_status"] != 200:
            continue
        frame = observation_frame(body, 3276359, 11357424, *cams.POINTS[SITE])
        frame = frame.loc[frame.usable, ["valid_time_utc", "value"]].rename(columns={"value": "observation_pm25_ug_m3"})
        frame["observation_object_sha256"] = event["sha256"]
        frame["observation_archive_collected_at_utc"] = event["received_at_utc"]
        observations.append(frame)
    labels = pd.concat(observations, ignore_index=True) if observations else pd.DataFrame({
        "valid_time_utc": pd.Series(dtype="datetime64[ns, UTC]"), "observation_pm25_ug_m3": [],
        "observation_object_sha256": [], "observation_archive_collected_at_utc": []})
    if labels.valid_time_utc.duplicated().any():
        raise cp.CheckpointError("Multiple OpenAQ archive entries for one CMT8 hour")
    labels["valid_time_utc"] = labels.valid_time_utc.astype("datetime64[ns, UTC]")
    return labels, receipts


def acquire_noaa(lead):
    return noaa.fetch_case("pm25", INIT+timedelta(hours=lead), ["pm25"], [SITE],
                           lead=lead, root=WORK / "native" / "noaa")


def acquire_cams():
    criteria = cams.request(INIT, INIT, CAM_LEADS, [cams.PM25], times=("12:00",))
    return cams.retrieve("pm25_dec05_12", criteria, root=WORK / "native" / "cams")


def native_pilot():
    with ThreadPoolExecutor(max_workers=7) as pool:
        pending = {("NOAA", lead): pool.submit(acquire_noaa, lead) for lead in NOAA_LEADS}
        pending["CAMS", None] = pool.submit(acquire_cams)
        pending["OpenAQ", None] = pool.submit(native_labels)
        results, errors = {}, []
        for key, task in pending.items():
            try:
                results[key] = task.result()
            except Exception as error:
                errors.append(dict(source=key[0], lead_h=key[1], **cp.failure(error)))
    cp.save(OUT / "native_api_errors.json", errors)
    rows, receipts, data_provenance = [], [], []
    object_hashes = {"NOAA": {}, "CAMS": {}}
    for lead in NOAA_LEADS:
        record = results.get(("NOAA", lead))
        if not record:
            continue
        event = record["assets"]["pm25"]
        rows.extend(record["rows"])
        object_hashes["NOAA"][str(lead)] = event["message_sha256"]
        receipts.append(dict(source="NOAA", lead_h=lead, index_sha256=record["index_sha256"],
                             index_body_bytes=record["index"]["response_body_bytes"], **event))
        data_provenance.append(dict(source="NOAA", lead_h=lead, model_init_time_utc=INIT.isoformat(),
                                    valid_time_utc=record["rows"][0]["valid_time_utc"],
                                    object_sha256=event["message_sha256"], revision_number=1,
                                    collection_time_utc=event["received_at_utc"],
                                    first_observed_receipt_time_utc=event["received_at_utc"],
                                    archive_last_modified=event["last_modified"], source_model_version=None,
                                    last_valid_unsuccessful_at_utc=None, processing_pipeline_version="v2-checkpoint-2"))
    if ("CAMS", None) in results:
        path, record = results["CAMS", None]
        object_hashes["CAMS"][path.name] = record["sha256"]
        cam_rows = cams.decode(path, {SITE: cams.POINTS[SITE]})
        rows.extend(cam_rows)
        for row in cam_rows:
            data_provenance.append(dict(source="CAMS", lead_h=row["lead_h"], model_init_time_utc=INIT.isoformat(),
                                        valid_time_utc=row["valid_time_utc"], object_sha256=record["sha256"],
                                        revision_number=1, provider_job_id=record["request_id"],
                                        collection_time_utc=record["collected_at_utc"],
                                        first_observed_receipt_time_utc=record["collected_at_utc"],
                                        archive_last_modified=None, source_model_version=None,
                                        last_valid_unsuccessful_at_utc=None, processing_pipeline_version="v2-checkpoint-2"))
        cp.save(OUT / "native_cams_receipt.json", record)
    write_csv("native_noaa_receipts.csv", receipts)
    labels, label_receipts = results.get(("OpenAQ", None), (None, []))
    write_csv("native_openaq_archive_receipts.csv", label_receipts)
    write_csv("native_temporal_provenance.csv", data_provenance)
    if not rows:
        raise cp.CheckpointError("No forecast fields were acquired")
    frame = pd.DataFrame(rows)
    frame["valid_time_utc"] = pd.to_datetime(frame.valid_time_utc, utc=True).astype("datetime64[ns, UTC]")
    if labels is not None:
        frame = frame.merge(labels, on="valid_time_utc", how="left", validate="many_to_one")
    if "observation_pm25_ug_m3" not in frame:
        frame["observation_pm25_ug_m3"] = float("nan")
    frame["observation_first_observed_receipt_time_utc"] = None
    support = frame.groupby("source").agg(native_forecasts=("lead_h", "size"),
                                          observation_pairs=("observation_pm25_ug_m3", "count")).reset_index()
    pair = frame.pivot(index="valid_time_utc", columns="source", values="value")
    common = pair.dropna(subset=["NOAA", "CAMS"]) if {"NOAA", "CAMS"} <= set(pair) else pair.iloc[0:0]
    match_count = int(common.index.isin(labels.valid_time_utc).sum()) if labels is not None else 0
    frame = frame.sort_values(["source", "lead_h"])
    write_csv("native_pm25_forecasts.csv", frame)
    logical_hash = cp.identity(frame[["source", "lead_h", "value", "grid_lat", "grid_lon"]].to_dict("records"))
    stats = dict(init_time_utc=INIT.isoformat(), expected=dict(NOAA=len(NOAA_LEADS), CAMS=len(CAM_LEADS)),
                 support=support.to_dict("records"), shared_forecast_hours=len(common),
                 shared_hours_with_observation=match_count,
                 hourly_observation_count=int(frame.loc[frame.observation_pm25_ug_m3.notna(), "valid_time_utc"].nunique()),
                 noaa_index_body_bytes=sum(x["index_body_bytes"] for x in receipts),
                 noaa_grib_body_bytes=sum(x["response_body_bytes"] for x in receipts),
                 cams_grib_body_bytes=results["CAMS", None][1]["bytes"] if ("CAMS", None) in results else None,
                 logical_sha256=logical_hash, payload_set_sha256=cp.identity(object_hashes),
                 payload_hashes=object_hashes, errors=errors)
    cp.save(OUT / "native_summary.json", stats)
    print(f"Native pilot: {support.to_dict('records')}, {len(errors)} request errors", flush=True)
    if errors:
        raise cp.CheckpointError("Some native pilot requests remain incomplete")


def cmt8_comparison():
    p = ORIGINAL / "raw" / "stations"
    baseline = ROOT / "releases" / "v1.2" / "parquet" / "air_observations.parquet"
    obs = pd.read_parquet(baseline, columns=["station_id", "variable", "usable", "valid_time_utc", "value"])
    obs = obs.loc[obs.station_id.eq(SITE) & obs.variable.eq("pm25") & obs.usable, ["valid_time_utc", "value"]]
    obs["valid_time_utc"] = pd.to_datetime(obs.valid_time_utc, utc=True)
    obs = obs.loc[obs.valid_time_utc.ge("2026-07-01") & obs.valid_time_utc.lt("2026-08-01")]
    ag = {}
    with baseline.open("rb") as stream:
        file_hashes = {baseline.relative_to(ROOT).as_posix(): hashlib.file_digest(stream, "sha256").hexdigest()}
    for period in ("1h", "15m"):
        file = p / f"ag_history_pm25_{period}.body"
        body = file.read_bytes()
        file_hashes[file.name] = digest(body)
        ag[period] = pd.DataFrame(json.loads(body)["data"]).rename(columns={"value": "airgradient"})
        ag[period]["bucket"] = pd.to_datetime(ag[period].timebucket, utc=True)
    hour = ag["1h"][["bucket", "airgradient"]]
    reports = []
    exact = []
    for shift in [-1, 0, 1]:
        merged = hour.assign(valid_time_utc=hour.bucket+pd.Timedelta(hours=shift)).merge(
            obs, on="valid_time_utc", validate="one_to_one")
        merged["difference_openaq_minus_airgradient"] = merged.value-merged.airgradient
        diff = merged.difference_openaq_minus_airgradient
        ratio = merged.loc[merged.airgradient.gt(0), "value"] / merged.loc[merged.airgradient.gt(0), "airgradient"]
        reports.append(dict(comparison="OpenAQ_minus_AirGradient_1h", shift_h_added_to_bucket=shift,
                            matched=len(merged), mean_difference=diff.mean(), median_difference=diff.median(),
                            mean_absolute_difference=diff.abs().mean(), median_ratio=ratio.median(),
                            mean_ratio=ratio.mean(), q05_difference=diff.quantile(.05),
                            q95_difference=diff.quantile(.95), exact_0_01=int(diff.abs().le(.01).sum()),
                            correlation=merged.value.corr(merged.airgradient)))
        if shift == 1:
            exact = merged
    quarter = ag["15m"]
    resample = quarter.groupby(quarter.bucket.dt.floor("h")).airgradient.agg(["mean", "count"])
    quarters = hour.join(resample.loc[resample["count"].eq(4)], on="bucket", how="inner")
    diffs = quarters.airgradient-quarters["mean"]
    reports.append(dict(comparison="AirGradient_1h_minus_mean_4x15m", shift_h_added_to_bucket=0,
                        matched=len(quarters), mean_difference=diffs.mean(), median_difference=diffs.median(),
                        mean_absolute_difference=diffs.abs().mean(), exact_0_01=int(diffs.abs().le(.01).sum()),
                        correlation=quarters.airgradient.corr(quarters["mean"])))
    write_csv("cmt8_alignment_sensitivity.csv", reports)
    write_csv("cmt8_alignment_pairs_plus1h.csv", exact)
    cp.save(OUT / "cmt8_input_checksums.json", file_hashes)


def consulate():
    base = ORIGINAL / "raw" / "stations"
    original = pd.read_csv(ORIGINAL / "evidence" / "station_source_probes.csv")
    saved_hashes = {row.check: row for row in original.itertuples()}
    receipts, samples = [], []
    inventory_body = (base / "open_inventory_7440_2021.body").read_bytes()
    inventory = ET.fromstring(inventory_body)
    sizes = {x.findtext("{*}Key"): int(x.findtext("{*}Size")) for x in inventory.findall("{*}Contents")}
    for day in range(12, 19):
        date = datetime(2021, 7, day, tzinfo=timezone.utc)
        key = archive_key(7440, date)
        name = f"location-7440-202107{day:02}"
        if key not in sizes:
            receipts.append(dict(archive_key=key, reuse="no_object_in_saved_2021_inventory"))
            continue
        if (base / (name+".body")).is_file():
            body = (base / (name+".body")).read_bytes()
            row = saved_hashes[name]
            if digest(body) != row.sha256:
                raise cp.CheckpointError("OpenAQ historical cache no longer matches its original receipt")
            receipt = dict(http_status=int(row.http_status), received_at_utc=row.received_at_utc, sha256=row.sha256,
                           response_body_bytes=len(body), url=OPENAQ+key, reuse="verified_prior_snapshot")
        else:
            body, receipt = online_object(WORK / "station_inputs" / (name+".gz"), OPENAQ+key)
        receipts.append(dict(archive_key=key, **receipt))
        if receipt["http_status"] != 200:
            continue
        if len(body) != sizes[key]:
            raise cp.CheckpointError("OpenAQ historical body size differs from archived listing")
        frame = observation_frame(body, 7440, 21631, 10.782773, 106.700035)
        frame["archive_key"] = key
        frame["archive_sha256"] = receipt["sha256"]
        frame["archive_collection_time_utc"] = receipt["received_at_utc"]
        frame["observation_first_seen_at_utc"] = None
        samples.append(frame)
    sample = pd.concat(samples, ignore_index=True)
    write_csv("us_consulate_20210712_18.csv", sample)
    write_csv("us_consulate_archive_receipts.csv", receipts)
    epa = pd.read_csv(ORIGINAL / "evidence" / "epa_reference_sample.csv")
    epa["valid_time_utc"] = pd.to_datetime(epa.valid_time_utc, utc=True).astype("datetime64[ns, UTC]")
    sample["valid_time_utc"] = sample.valid_time_utc.astype("datetime64[ns, UTC]")
    if sample.valid_time_utc.duplicated().any():
        raise cp.CheckpointError("Consulate pilot contains duplicate valid hours")
    joined = sample.loc[sample.usable, ["valid_time_utc", "value"]].merge(
        epa[["valid_time_utc", "value", "epa_id", "object_sha256"]],
        on="valid_time_utc", validate="one_to_one", suffixes=("_openaq", "_epa"))
    write_csv("us_consulate_epa_overlap.csv", joined)
    details = dict(expected_day_objects=7, downloaded_or_reused=sum(x.get("http_status") == 200 for x in receipts),
                   historical_rows=int(len(sample)), usable_rows=int(sample.usable.sum()),
                   unique_hourly_labels=int(sample.valid_time_utc.nunique()), epa_pairs=len(joined),
                   epa_equal_pairs=int(joined.value_openaq.eq(joined.value_epa).sum()),
                   usable_per_day={key.rsplit("/", 1)[-1]: int(value) for key, value in sample.groupby(
                       "archive_key").usable.sum().items()}, original_inventory_sha256=digest(inventory_body))
    cp.save(OUT / "us_consulate_summary.json", details)
    print(f"Consulate pilot: {details['usable_rows']} usable historical hours", flush=True)


def registry():
    previous = pd.read_csv(ORIGINAL / "evidence" / "station_candidates.csv", keep_default_na=False)
    frozen = pd.read_csv(ROOT / "releases" / "v1.2" / "csv" / "stations.csv")
    units = {row.station_id: row for row in frozen.itertuples()}
    rows = []
    for row in previous.to_dict("records"):
        group = row["physical_group"]
        rows.append(dict(deployment_id=group if group in {"cmt8", "us_consulate_hcmc"} else None,
                         provider_alias=row["source_id"], provider=row["provider"], display_name=row["station"],
                         latitude=row["latitude"], longitude=row["longitude"], instrument_or_siting=row["siting"],
                         tested_interval=row["verification_period_utc"], calibration_evidence=row["calibration"],
                         license_evidence=row["licence"], alias_confidence="supported" if group in {
                             "cmt8", "us_consulate_hcmc"} else "unconfirmed", disposition=row["status"],
                         source_evidence=row["evidence"]))
    for station, row in units.items():
        if station != "cmt8":
            rows.append(dict(deployment_id=station, provider_alias=None, provider="V1.2",
                             display_name=row.name, latitude=row.latitude, longitude=row.longitude,
                             instrument_or_siting=row.instrument, tested_interval="V1.2",
                             alias_confidence="frozen deployment", disposition="baseline",
                             source_evidence=row.metadata_url))
    rows.append(dict(deployment_id=None, provider_alias=None, provider="TP.HCM Sở NN&MT / Cục Môi trường",
                     display_name="Mạng quan trắc tự động TP.HCM", alias_confidence="unconfirmed",
                     disposition="needs_evidence", tested_interval="2026, bằng chứng ở cấp mạng",
                     source_evidence=" | ".join(CANDIDATES.values())))
    for code, name, deployment in [
        ("HCM_KK_QT", "Quang Trung", "Nền đô thị, ghi là tự động liên tục trong chương trình"),
        ("HCM_KK_DOST", "DOSTE", "Giao thông, chương trình ghi tạm quan trắc định kỳ"),
    ]:
        rows.append(dict(deployment_id=None, provider_alias=code, provider="TP.HCM Sở NN&MT",
                         display_name=name, instrument_or_siting=deployment, tested_interval="2026, hồ sơ chương trình",
                         alias_confidence="program record only", disposition="needs_evidence",
                         source_evidence=CANDIDATES["city_monitoring_program"]))
    write_csv("station_registry.csv", rows)
    if (OUT / "independent_station_probes.csv").is_file():
        return
    probes = []
    for name, url in CANDIDATES.items():
        try:
            response, event = get(url, timeout=12)
            body = response.text.casefold()
            probes.append(dict(scope=name, sha256=digest(response.content),
                               response_type=response.headers.get("Content-Type"),
                               mentions_pm25=any(x in body for x in ["pm2.5", "pm<sub>2.5", "pm₂.₅"]),
                               **event))
        except requests.RequestException as error:
            probes.append(dict(scope=name, url=url, **cp.failure(error)))
    write_csv("independent_station_probes.csv", probes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", choices=("native", "stations", "cmt8"))
    args = parser.parse_args()
    if args.scope == "native":
        timer = perf_counter()
        try:
            native_pilot()
        finally:
            print(f"Native wall seconds: {perf_counter()-timer:.3f}", flush=True)
    elif args.scope == "stations":
        consulate()
        registry()
    else:
        cmt8_comparison()


if __name__ == "__main__":
    main()
