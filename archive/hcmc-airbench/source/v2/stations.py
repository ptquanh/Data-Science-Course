"""Discover public candidates, preserve source evidence and verify overlapping observations."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from io import BytesIO
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET

import pandas as pd
import requests

from cams_config import _read_settings
from sources import OPENAQ
from v2.common import CHEM_START, OUT, RAW, ROOT, START, STOP, atomic, cadence, csv, get, json_file

AG = "https://map-data.airgradient.com/map/api/v1"
EPA = "https://files.airnowtech.org/airnow"
AQ = "https://api.openaq.org/v3"
EXPLORER = "https://explore.openaq.org/locations"
DIRECT = RAW / "stations"
REF_POINT = (10.782773, 106.700035)
REF_PERIOD_START = datetime(2025, 2, 12, tzinfo=timezone.utc)
REF_PERIOD_STOP = datetime(2025, 3, 5, tzinfo=timezone.utc)
CHECKS = {
    "openaq_3276359": (EXPLORER+"/3276359", None),
    "openaq_7440": (EXPLORER+"/7440", None),
    "openaq_2446": (EXPLORER+"/2446", None),
    "pam_public": ("https://pamair.org/en/content-app/faqs/", None),
    "pam_map": ("https://pamair.org/", None),
    "vn_air": ("https://play.google.com/store/apps/details?id=vn.gov.cem.envisoft&hl=vi", None),
    "cem": ("https://quantracmoitruong.gov.vn/", None),
    "cem_public_map": ("https://envisoft.gov.vn/eip/default/index", None),
    "cem_info": ("https://enviinfo.cem.gov.vn/", None),
    "scem": ("https://scem.org.vn/", None),
    "epa_map": ("https://gispub.epa.gov/airnowembassy/", None),
    "ag_catalog": (AG+"/catalog/datasources", None),
    "ag_meta": (AG+"/locations/860", None),
    "ag_pm25_area": (AG+"/measurements/current/area",
                     dict(measure="pm25", xmin=106.35, ymin=10.55, xmax=107.05, ymax=11.15, zoom=11)),
    "ag_pm10_area": (AG+"/measurements/current/area",
                     dict(measure="pm10", xmin=106.35, ymin=10.55, xmax=107.05, ymax=11.15, zoom=11)),
    "ag_pm25_region": (AG+"/measurements/current/area",
                       dict(measure="pm25", xmin=106.25, ymin=10.25, xmax=107.8, ymax=11.8, zoom=10)),
}


def probe(label, url, params=None, headers=None):
    try:
        reply, info = get(url, params, headers=headers)
        body = reply.content
        retained = "html" not in reply.headers.get("Content-Type","").casefold()
        info.update(check=label, sha256=hashlib.sha256(body).hexdigest(), raw_body_retained=retained)
        if retained:
            atomic(DIRECT / (label+".body"), body)
        return reply, info
    except requests.RequestException as error:
        return None, dict(check=label, url=url, error_type=type(error).__name__)


def record_geometry(html):
    p = re.findall(r"coordinates:\$R\[\d+\]=\{latitude:([0-9.]+),longitude:([0-9.]+)\}", html)
    dates = re.findall(r'datetime(First|Last):\$R\[\d+\]=\{utc:"([^"]+)"', html)
    return {"coordinates": [list(map(float, xy)) for xy in p], "provider_dates": dict(dates),
            "sensor_ids": sorted({int(value) for value in re.findall(r'\{id:(\d+),name:"pm25 ', html)})}


def archive(location, year):
    prefix = f"records/csv.gz/locationid={location}/year={year}/"
    reply, info = probe(f"open_inventory_{location}_{year}", OPENAQ, {"list-type": 2, "prefix": prefix, "max-keys": 1000})
    if reply is None or not reply.ok:
        raise RuntimeError("OpenAQ archive inventory was not accessible")
    root = ET.fromstring(reply.content)
    assert root.findtext("{*}IsTruncated") == "false"
    return [(node.findtext("{*}Key"), int(node.findtext("{*}Size"))) for node in root.findall("{*}Contents")], info


def reference(key_size):
    key, size = key_size
    name = key.rsplit("/", 1)[-1].removesuffix(".csv.gz")
    reply, info = probe(name, OPENAQ+key)
    if reply is None or not reply.ok:
        return pd.DataFrame(), info
    assert len(reply.content) == size
    frame = pd.read_csv(BytesIO(reply.content), compression="gzip")
    frame["archive_key"] = key
    frame["object_sha256"] = info["sha256"]
    return frame, info


def history(identifier, measure, granularity, start, stop, name):
    reply, info = probe(name, f"{AG}/locations/{identifier}/measures/history",
                        dict(measure=measure, bucketSize=granularity, start=start.isoformat(), end=stop.isoformat()))
    rows = [] if reply is None or not reply.ok else reply.json().get("data", [])
    base = pd.DataFrame(dict(api_location_id=identifier, variable=measure, bucket=granularity,
                             timebucket_utc=[r["timebucket"] for r in rows], value=[r["value"] for r in rows],
                             object_sha256=info.get("sha256")))
    assert base.timebucket_utc.is_unique
    return base, info


def epa_samples():
    result, checks = [], []
    for time in [CHEM_START+timedelta(hours=h) for h in (0, 3, 6, 12)]:
        url = f"{EPA}/{time:%Y}/{time:%Y%m%d}/HourlyData_{time:%Y%m%d%H}.dat"
        reply, info = probe(f"epa_{time:%Y%m%d%H}", url)
        checks.append(info)
        if reply is None or not reply.ok:
            continue
        for line in reply.text.splitlines():
            fields = line.split("|")
            if len(fields) >= 9 and fields[2] == "HC1010001" and fields[5] == "PM2.5":
                date = datetime.strptime(" ".join(fields[:2]), "%m/%d/%y %H:%M").replace(tzinfo=timezone.utc)
                value = float(fields[7])
                assert date == time and fields[6] == "UG/M3"
                result.append(dict(station_id="us_consulate_hcmc", epa_id=fields[2], valid_time_utc=date.isoformat(),
                                   variable="pm25", units="ug/m3", value=value, epa_provider=fields[8],
                                   object_sha256=info["sha256"], url=url))
    return result, checks


def cmt8_check(ag):
    obs = pd.read_parquet(ROOT/"releases"/"v1.2"/"parquet"/"air_observations.parquet")
    obs = obs.loc[obs.station_id.eq("cmt8") & obs.variable.eq("pm25") & obs.usable, ["valid_time_utc", "value"]]
    obs = obs.loc[obs.valid_time_utc.ge(START) & obs.valid_time_utc.lt(STOP)]
    ag = ag.loc[ag.variable.eq("pm25") & ag.bucket.eq("1h")].copy()
    ag["time"] = pd.to_datetime(ag.timebucket_utc, utc=True).astype(obs.valid_time_utc.dtype)
    choices = []
    for shift in (0, 1, -1):
        group = ag.assign(valid_time_utc=ag.time+pd.Timedelta(hours=shift)).merge(
            obs, on="valid_time_utc", validate="one_to_one", suffixes=("_airgradient", "_openaq"))
        choices.append(dict(shift_h_added_to_ag_bucket=shift, matched=len(group),
                            exact_to_0_01=int(group.value_airgradient.sub(group.value_openaq).abs().le(.01).sum()),
                            mae=group.value_airgradient.sub(group.value_openaq).abs().mean() if len(group) else None,
                            correlation=group.value_airgradient.corr(group.value_openaq) if len(group)>1 else None))
    csv("cmt8_feed_bucket_comparison.csv", choices)
    return int(len(obs)), choices


def candidates(geometry, histories, ref, ag_area):
    coverage = histories.groupby(["variable","bucket"]).size().to_dict()
    clocks = geometry["openaq_7440"]["provider_dates"]
    overlaps = int(ref.usable.sum()) if not ref.empty else 0
    base = [
        dict(candidate_id="cmt8-openaq", station="CMT8", provider="OpenAQ/AirGradient", source_id="3276359/11357424",
             physical_group="cmt8", latitude=10.78533, longitude=106.67029, siting="airgradient O-1PS",
             variables="PM2.5;PM1;RH;T;PM0.3, see V1.2", sample_rows=histories.attrs["cmt8_openaq_rows"],
             verification_period_utc="2026-07", licence="OpenAQ metadata CC BY 4.0, verify earlier deployment separately",
             calibration="No independent site calibration available", movement="OpenAQ ID also carried One Verandah before CMT8",
             status="feasible", purpose="baseline/in-period observations",
             evidence="V1.2 parquet + OpenAQ Explorer; keep physical deployment separated"),
        dict(candidate_id="cmt8-ag", station="CMT8", provider="AirGradient Public Map", source_id="860", physical_group="cmt8",
             latitude=10.78533, longitude=106.67029, siting="small sensor; owner and location same as OpenAQ",
             variables="PM2.5;PM10 query tested;RH/T from source catalog", sample_rows=coverage.get(("pm25","1h"),0),
             verification_period_utc="2026-07", licence="CC BY-SA 4.0 with AirGradient / Thomas Versteeg",
             calibration="Same physical site, no independent field calibration", movement="Verify history separately before older extracts",
             status="feasible", purpose="independent delivery channel, same CMT8 sensor",
             evidence="area result, location detail, 1h/15m download and OpenAQ comparison"),
        dict(candidate_id="us-hcmc-7440", station="U.S. Consulate HCMC", provider="OpenAQ/AirNow", source_id="7440/21631",
             physical_group="us_consulate_hcmc", latitude=REF_POINT[0], longitude=REF_POINT[1],
             siting="Reference grade stationary; BAM-1020 in published 2016–2021 research",
             variables="PM2.5", sample_rows=overlaps, verification_period_utc="2025-02-12 to 2025-03-04",
             licence="OpenAQ location license null; upstream AirNow terms/flags need confirmation for release",
             calibration="Device model in paper; maintenance/QA logs not verified for overlap",
             movement=f"Provider dates {clocks}; no signed movement history", status="feasible" if overlaps else "not_feasible",
             purpose="reference co-period with CMT8; historical network remains useful separately",
             evidence="OpenAQ records and EPA HC1010001 corroboration"),
        dict(candidate_id="us-hcmc-2446", station="US Diplomatic Post earlier feed", provider="OpenAQ", source_id="2446",
             physical_group="us_consulate_hcmc_provisional_alias", siting="Reference grade; Government Monitor",
             variables="PM2.5", licence="Check upstream provenance and license before merging",
             calibration="Historical metadata only", movement="OpenAQ older feed; independent hardware unproven",
             status="needs_evidence", purpose="historical alias. Excluded from independent-station count",
             evidence="OpenAQ 2446 metadata"),
        dict(candidate_id="us-hcmc-epa", station="U.S. Consulate HCMC", provider="EPA AirNow", source_id="HC1010001",
             physical_group="us_consulate_hcmc", latitude=10.7828, longitude=106.7000,
             siting="Physical consulate monitor at 4 Le Duan", variables="PM2.5",
             calibration="Historical model identity from study; preliminary raw feed",
             licence="Verify AirNow Data Exchange Guidelines and preserve original quality designation",
             status="feasible", purpose="historic reference, same station as 7440",
             evidence="official hourly files and collocated OpenAQ metadata"),
        dict(candidate_id="pam-hcmc", station="PAM Air HCMC candidate network", provider="PAM Air", physical_group=None,
             siting="Operator sensors and third-party monitors", variables="PM2.5;RH;T;AQI derived",
             licence="No study-export license verified", calibration="General QA describes network; no HCMC certificate obtained",
             status="needs_evidence", purpose="obtain physical ID list and historical concentration export from operator",
             evidence="Official PAM Air FAQ; access terms for historic data not obtained"),
        dict(candidate_id="vn-air-cem", station="VN Air national feed", provider="CEM/EnviSoft mobile",
             variables="VN_AQI; underlying concentration feed to be confirmed", status="needs_evidence",
             licence="Study/reuse terms incomplete", purpose="possible relay of the same CEM / local station IDs",
             evidence="Official app and operation documentation, networks overlap by design"),
        dict(candidate_id="cem-envisoft-hcmc", station="HCMC official automatic monitoring network", provider="CEM/EnviSoft/SCEM",
             variables="station-dependent; candidate concentration PM2.5/PM10/gases", licence="Research/export authorization unverified",
             calibration="Request exact inlet, instrument, QA and calibration interval",
             status="needs_evidence", purpose="reference priority for an in-period dataset",
             evidence="Official public portal and SCEM; station-level series and coordinates unverified"),
        dict(candidate_id="healthyair-six", station="HealthyAir v1 six sites", provider="HealthyAir/Mendeley",
             physical_group="six_site_network_2021_2022", variables="PM2.5;gases;TSP;T;RH, station-dependent",
             licence="CC BY 4.0", calibration="See authors; devices Sensoronic PM SCAN in frozen release",
             status="feasible", purpose="historical; no verified overlap with CMT8", evidence="V1.2 baseline/HealthyAir v1"),
    ]
    known = {860}
    for row in ag_area:
        identifier = row.get("locationId")
        if identifier in known:
            continue
        known.add(identifier)
        base.append(dict(candidate_id=f"ag-discovery-{identifier}", station=row.get("locationName"), provider=row.get("dataSource"),
                         source_id=identifier, latitude=row.get("latitude"), longitude=row.get("longitude"),
                         siting=row.get("sensorType"), status="needs_evidence",
                         purpose="verify site history, physical equipment and license", evidence="public area result"))
    return base


def main():
    checks, metadata, geometry = [], {}, {}
    key = _read_settings(ROOT/".env", "=").get("OPENAQ_API_KEY")
    import os
    key = os.environ.get("OPENAQ_API_KEY") or key
    probes = {**CHECKS, "openaq_v3_area": (AQ+"/locations", dict(coordinates="10.78,106.69", radius=25000, limit=50))}
    with ThreadPoolExecutor(max_workers=8) as pool:
        tasks = {k: pool.submit(probe, k, *args, {"X-API-Key": key} if k=="openaq_v3_area" and key else None)
         for k, args in probes.items()}
        for label, job in tasks.items():
            reply, info = job.result()
            checks.append(info)
            if reply is not None and reply.ok:
                if label.startswith("ag_") or label == "openaq_v3_area":
                    metadata[label] = reply.json()
                if label.startswith("openaq_") and label != "openaq_v3_area":
                    geometry[label] = record_geometry(reply.text)
    assert "ag_meta" in metadata and "ag_pm25_area" in metadata and "openaq_7440" in geometry
    assets, published_range = {}, {}
    for year in (2021, 2025, 2026):
        entries, info = archive(7440, year)
        checks.append(info)
        days = [key[-15:-7] for key, _ in entries]
        published_range[str(year)] = dict(objects=len(entries), first=days[0] if days else None, last=days[-1] if days else None)
        assets[year] = entries
    target_days = {stamp.strftime("%Y%m%d") for stamp in cadence(REF_PERIOD_START, REF_PERIOD_STOP, 24)}
    target_days |= {CHEM_START.strftime("%Y%m%d"), (CHEM_START+timedelta(days=1)).strftime("%Y%m%d")}
    to_read = [(key, size) for year in (2021, 2025) for key, size in assets[year] if key[-15:-7] in target_days]
    with ThreadPoolExecutor(max_workers=7) as pool:
        frames = []
        for frame, info in pool.map(reference, to_read):
            checks.append(info)
            if not frame.empty:
                frames.append(frame)
    ref = pd.concat(frames, ignore_index=True)
    assert ref.location_id.eq(7440).all() and ref.parameter.eq("pm25").all()
    ref["valid_time_utc"] = pd.to_datetime(ref.datetime, utc=True)
    ref["usable"] = pd.to_numeric(ref.value, errors="coerce").ge(0) & ref.value.lt(1000)
    ref = ref[["location_id", "sensors_id", "valid_time_utc", "parameter", "units", "lat", "lon", "value",
               "usable", "archive_key", "object_sha256"]].sort_values("valid_time_utc")
    assert not ref.duplicated(["sensors_id", "valid_time_utc"]).any()
    csv("openaq_consulate_reference_sample.csv", ref)
    epa, events = epa_samples()
    checks.extend(events)
    csv("epa_reference_sample.csv", epa)
    historical = []
    for variable, step, start, stop in (
        ("pm25", "1h", START, STOP), ("pm10", "1h", START, STOP),
        ("pm25", "15m", START+timedelta(days=14), START+timedelta(days=17)),
    ):
        chunk, info = history(860, variable, step, start, stop, f"ag_history_{variable}_{step}")
        historical.append(chunk)
        checks.append(info)
    histories = pd.concat(historical, ignore_index=True)
    csv("airgradient_history_sample.csv", histories)
    obs_count, offsets = cmt8_check(histories)
    histories.attrs["cmt8_openaq_rows"] = obs_count
    refs_now = ref.loc[ref.valid_time_utc.ge(REF_PERIOD_START) & ref.valid_time_utc.lt(REF_PERIOD_STOP)]
    region = metadata.get("ag_pm25_region", {}).get("data", [])
    rows = candidates(geometry, histories, refs_now, metadata["ag_pm25_area"]["data"] + region)
    for row in rows:
        if row["candidate_id"] == "us-hcmc-epa":
            row["sample_rows"] = len(epa)
            row["verification_period_utc"] = CHEM_START.date().isoformat()
    csv("station_candidates.csv", rows)
    csv("station_source_probes.csv", checks)
    geo = metadata["ag_meta"]
    assert math.isclose(geo["latitude"], 10.78533) and math.isclose(geo["longitude"], 106.67029)
    json_file(OUT/"station_discovery_audit.json", dict(
        bbox=dict(lat_min=10.55, lat_max=11.15, lon_min=106.35, lon_max=107.05),
        airgradient_live_pm25_rows=len(metadata["ag_pm25_area"]["data"]),
        airgradient_live_pm10_rows=len(metadata.get("ag_pm10_area", {}).get("data", [])),
        airgradient_history_rows={f"{a}_{b}":len(part) for (a,b),part in histories.groupby(["variable","bucket"])},
        cmt8_openaq_hourly_july=obs_count, cmt8_timestamp_alignment=offsets, openaq_metadata=geometry,
        reference_archive=published_range, reference_overlap_sample=len(refs_now),
        reference_overlap_usable=int(refs_now.usable.sum()), epa_pilot_rows=len(epa),
        openaq_v3_http=next(entry.get("http_status") for entry in checks if entry["check"]=="openaq_v3_area"),
        current_area_monitor_ids=[x.get("locationId") for x in metadata["ag_pm25_area"]["data"]],
        regional_pm25_monitor_ids=[x.get("locationId") for x in region],
        active_additional_independent_sites_verified=0,
    ))
    print(f"Station pilot: AirGradient history {len(histories)}, OpenAQ US reference {len(ref)} files' rows, EPA {len(epa)} rows.", flush=True)


if __name__ == "__main__":
    main()
