"""Verify NOAA native schedules and acquire bounded, indexed GEFS-Aerosols messages."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import hashlib
import math
import re
from time import perf_counter
import xml.etree.ElementTree as ET

import eccodes as ec
import requests
from rasterio.io import MemoryFile

import noaa
from v2 import checkpoint as cp
from v2.common import CHEM_START, CHEM_STOP, OUT, RAW, START, STOP, cadence, csv, get, json_file, now

TOTAL = "aerosol=total aerosol"
FIELDS = {
    "pm25": ("PMTF", "surface", "aerosol_size <2.5e-06"),
    "pm10": ("PMTC", "surface", "aerosol_size <1e-05"),
    "aod550": ("AOTK", "entire atmosphere", "aerosol_wavelength >=5.45e-07,<=5.65e-07"),
}


def session():
    if not hasattr(noaa.STATE, "session"):
        noaa.STATE.session = requests.Session()
    return noaa.STATE.session


def index(url):
    reply, event = get(url + ".idx", session=session())
    reply.raise_for_status()
    return parse_index(reply.content), reply.content, event


def parse_index(body):
    rows = [line.split(":") for line in body.decode("ascii").splitlines() if line]
    if len(rows) < 2 or not all(int(a[1]) < int(b[1]) for a, b in zip(rows, rows[1:])):
        raise ValueError("NOAA index is incomplete")
    return rows


def span(index_rows, variable, init, lead):
    code, level, descriptor = FIELDS[variable]
    positions = [i for i, parts in enumerate(index_rows)
                 if len(parts) > 7 and parts[3:5] == [code, level] and parts[6].lower() == TOTAL
                 and descriptor in parts[7:]]
    if len(positions) != 1 or positions[0]+1 >= len(index_rows):
        raise ValueError(f"Expected one {variable} field with verifiable byte bounds")
    i = positions[0]
    field = index_rows[i]
    if field[2] != f"d={init:%Y%m%d%H}" or field[5] != f"{lead} hour fcst":
        raise cp.CheckpointError("NOAA index initialization or lead does not match request")
    return int(field[1]), int(index_rows[i+1][1])-1, ":".join(field)


def download(url, init, lead, variable, index_rows, object_etag=None):
    first, last, field = span(index_rows, variable, init, lead)
    headers = {"Range": f"bytes={first}-{last}"}
    if object_etag:
        headers["If-Match"] = object_etag
    reply, evidence = get(url, headers=headers, session=session())
    reply.raise_for_status()
    body = reply.content
    return body, dict(**evidence, byte_start=first, byte_end=last, idx_field=field,
                      message_sha256=hashlib.sha256(body).hexdigest())


GRIB_FIELD = {"pm25": (13, 193, "sfc", 2.5e-06), "pm10": (13, 192, "sfc", 1e-05),
              "aod550": (20, 102, "10", 2e-05)}


def verify_field(body, event, url, expected, variable, object_etag):
    first, last, _ = expected
    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", event.get("content_range") or "")
    etag = event.get("etag")
    if (event.get("url") != url or event.get("http_status") != 206
            or (event.get("byte_start"), event.get("byte_end"), event.get("idx_field")) != expected
            or not match or tuple(map(int, match.groups()[:2])) != (first, last)
            or int(match[3]) <= last or not etag or etag.startswith("W/")
            or event.get("response_body_bytes") != len(body) or len(body) != last-first+1
            or hashlib.sha256(body).hexdigest() != event.get("message_sha256")
            or body[:4] != b"GRIB" or body[-4:] != b"7777" or body[7] != 2
            or int.from_bytes(body[8:16], "big") != len(body)):
        raise cp.CheckpointError("NOAA source, byte range or cached checksum mismatch")
    if object_etag and etag != object_etag:
        raise cp.CheckpointError("NOAA object revision conflict")
    with cp.ECCODES_LOCK:
        verify_grib_metadata(body, variable)


def verify_grib_metadata(body, variable):
    handle = ec.codes_new_from_message(body)
    try:
        def g(key):
            return ec.codes_get(handle, key)

        category, number, surface, size = GRIB_FIELD[variable]
        if (g("centre") != "kwbc" or g("discipline") != 0 or g("aerosolType") != 62000
                or g("gridType") != "regular_ll" or g("stepType") != "instant"
                or g("typeOfSizeInterval") != 0 or not math.isclose(g("firstSize"), size)
                or (g("parameterCategory"), g("parameterNumber"), g("typeOfFirstFixedSurface"))
                != (category, number, surface)):
            raise cp.CheckpointError("NOAA GRIB field does not match the indexed variable")
        if variable == "aod550" and (g("typeOfWavelengthInterval") != 7
                                    or not math.isclose(g("firstWavelength"), 5.45e-07)
                                    or not math.isclose(g("secondWavelength"), 5.65e-07)):
            raise cp.CheckpointError("Incorrect NOAA AOD wavelength")
    finally:
        ec.codes_release(handle)


def decode(body, init, lead, variable, requested, evidence):
    valid = init+timedelta(hours=lead)
    timer = perf_counter()
    with MemoryFile(body) as file, file.open() as grid:
        tags = grid.tags(1)
        points = noaa.samples(grid)
    if (int(tags["GRIB_REF_TIME"].split()[0]) != int(init.timestamp())
            or int(tags["GRIB_VALID_TIME"].split()[0]) != int(valid.timestamp())):
        raise cp.CheckpointError("NOAA GRIB timestamps do not match the indexed forecast")
    raw_unit = tags["GRIB_UNIT"]
    if variable in ("pm25", "pm10"):
        if raw_unit != "[10^-6g/m^3]":
            raise cp.CheckpointError("Unexpected NOAA PM unit")
    units = "ug/m3" if variable in ("pm25", "pm10") else "1"
    rows = []
    for station in requested:
        sample = points[station]
        value = sample["nearest"]
        if not math.isfinite(value) or value < 0:
            raise cp.CheckpointError("Invalid NOAA sample")
        rows.append(dict(source="NOAA", variable=variable, station_id=station, init_time_utc=init.isoformat(),
                         valid_time_utc=valid.isoformat(), lead_h=lead, value=value, units=units, native_units=raw_unit,
                         grid_lat=sample["lat"], grid_lon=sample["lon"], message_sha256=evidence["message_sha256"],
                         byte_start=evidence["byte_start"], byte_end=evidence["byte_end"], url=evidence["url"],
                         archive_received_at_utc=evidence["received_at_utc"]))
    return rows, round(perf_counter()-timer, 5)


def inventory(day):
    rows, events = [], []
    for cycle in (0, 6, 12, 18):
        init = day.replace(hour=cycle)
        prefix = f"gefs.{init:%Y%m%d}/{init:%H}/chem/pgrb2ap25/"
        answer, info = get(noaa.BASE, {"list-type": "2", "prefix": prefix}, session=session())
        answer.raise_for_status()
        data = ET.fromstring(answer.content)
        assert data.findtext("{*}IsTruncated") == "false"
        files = [entry.findtext("{*}Key") for entry in data.findall("{*}Contents")]
        indices = {int(found[1]) for key in files if (found := re.search(r"\.f(\d+)\.grib2\.idx$", key or ""))}
        for key in files:
            if found := re.search(r"\.f(\d+)\.grib2$", key or ""):
                lead = int(found[1])
                rows.append(dict(init_time_utc=init.isoformat(), lead_h=lead, paired_idx=lead in indices, object_key=key))
        events.append(info)
    return rows, events


def cached_index(dest, url, legacy):
    path = dest / "inventory.idx"
    manifest = dest / "inventory.json"
    saved = cp.load(manifest)
    event = saved["evidence"] if saved else legacy.get("index")
    if event and event.get("url") != url+".idx":
        raise cp.CheckpointError("NOAA index checkpoint belongs to a different object")
    if event and path.is_file():
        body = path.read_bytes()
        digest = hashlib.sha256(body).hexdigest()
        if (len(body) == event.get("response_body_bytes") and event.get("http_status") == 200
                and (not saved or saved.get("sha256") == digest)):
            rows = parse_index(body)
            if not saved:
                cp.save(manifest, dict(evidence=event, sha256=digest))
            return rows, event, digest

    rows, body, current = index(url)
    digest = hashlib.sha256(body).hexdigest()
    if current.get("url") != url+".idx":
        raise cp.CheckpointError("NOAA redirected index identity")
    if saved and digest != saved["sha256"]:
        raise cp.CheckpointError("NOAA index changed; use an isolated revision cache")
    if event and event.get("etag") and event["etag"] != current.get("etag"):
        raise cp.CheckpointError("NOAA index revision conflict")
    if path.exists():
        cp.archive(dest / "inventory", "invalid_index", saved, path)
    cp.write(path, body)
    cp.save(manifest, dict(evidence=event or current, sha256=digest))
    return rows, event or current, digest


def cached_field(dest, scope, init, valid, variable, stations, idx, idx_sha, object_etag, legacy):
    url = scope["url"]
    selected = span(idx, variable, init, scope["lead_h"])
    expected = dict(scope, variable=variable, index_sha256=idx_sha, byte_range=list(selected[:2]),
                    valid_time_utc=valid.isoformat())
    field = dest / (variable+".grib2")
    stage = dest / (variable+".grib2.partial")
    manifest = dest / (variable+".json")
    history = dest / variable
    record = cp.load(manifest)
    if record and record.get("scope") != expected:
        raise cp.CheckpointError("NOAA field checkpoint scope mismatch")
    if not record and legacy:
        record = dict(scope=expected, state="complete", evidence=legacy)
    if record and record.get("state") in {"prepared", "complete"}:
        event = record["evidence"]
        for path in ((field,) if record["state"] == "complete" else (field, stage)):
            if not cp.matches(path, event.get("response_body_bytes"), event.get("message_sha256")):
                continue
            body = path.read_bytes()
            verify_field(body, event, url, selected, variable, object_etag)
            rows, seconds = decode(body, init, scope["lead_h"], variable, stations, event)
            if path == stage:
                if field.exists():
                    cp.archive(history, "invalid_target", record, field)
                cp.promote(stage, field)
            if record["state"] == "prepared" or not manifest.exists():
                record.update(state="complete", verified_at_utc=now().isoformat())
                cp.save(manifest, record)
            return rows, dict(event, decode_seconds=seconds)
        cp.archive(history, "invalid_payload", record, field, stage)
    elif field.exists() or stage.exists():
        cp.archive(history, "unverified_payload", record, field, stage)

    current = dict(scope=expected, state="fetching")
    cp.save(manifest, current)
    try:
        body, event = download(url, init, scope["lead_h"], variable, idx, object_etag)
        verify_field(body, event, url, selected, variable, object_etag)
        rows, seconds = decode(body, init, scope["lead_h"], variable, stations, event)
    except Exception as error:
        current.update(state="failed", failure=cp.failure(error), checked_at_utc=now().isoformat())
        cp.save(manifest, current)
        raise
    current.update(state="prepared", evidence=event)
    cp.save(manifest, current)
    cp.write(stage, body)
    cp.promote(stage, field)
    current.update(state="complete", verified_at_utc=now().isoformat())
    cp.save(manifest, current)
    return rows, dict(event, decode_seconds=seconds)


def fetch_case(label, valid, variables, stations, *, lead=None, root=None):
    lead = (valid.hour % 12) + 12 if lead is None else lead
    if not isinstance(lead, int) or lead < 0:
        raise cp.CheckpointError("Invalid NOAA forecast lead")
    init = valid-timedelta(hours=lead)
    if (valid.utcoffset() != timedelta(0) or valid.minute or valid.second or valid.microsecond
            or init.hour not in {0, 6, 12, 18}):
        raise cp.CheckpointError("Invalid NOAA forecast case")
    variables = list(variables)
    if not variables or len(set(variables)) != len(variables) or set(variables).difference(FIELDS):
        raise cp.CheckpointError("NOAA forecast case requires distinct supported variables")
    cp.safe_name(label)
    root = RAW / "noaa" if root is None else root
    dest = root / label / f"{init:%Y%m%d%H}-{lead:03d}"
    record_path = dest / "receipt.json"
    state_path = dest / "case.json"
    url = noaa.obj_url(init, lead)
    scope = dict(source="NOAA", url=url, init_time_utc=init.isoformat(), lead_h=lead)
    with cp.exclusive(dest / "case.lock"):
        previous = cp.load(record_path) or {}
        if previous and previous.get("scope", scope) != scope:
            raise cp.CheckpointError("NOAA case receipt scope mismatch")
        case = cp.load(state_path) or {}
        if case and case.get("scope") != scope:
            raise cp.CheckpointError("NOAA case checkpoint scope mismatch")
        assets = previous.get("assets", {})
        states = [cp.load(dest / (variable+".json")) for variable in FIELDS]
        etags = {state["evidence"]["etag"] for state in states if state and "evidence" in state}
        etags.update(event["etag"] for event in assets.values())
        if case.get("pinned_object_etag"):
            etags.add(case["pinned_object_etag"])
        if len(etags) > 1 or (etags and None in etags):
            raise cp.CheckpointError("Cached NOAA fields are from different source object identities")
        object_etag = next(iter(etags), None)
        case = dict(scope=scope, required_variables=variables, state="verifying",
                    pinned_object_etag=object_etag)
        cp.save(state_path, case)
        try:
            idx, idx_event, digest = cached_index(dest, url, previous)
            rows, verified = [], {}
            for variable in variables:
                decoded, event = cached_field(dest, scope, init, valid, variable, stations, idx, digest,
                                              object_etag, assets.get(variable))
                object_etag = event["etag"]
                case["pinned_object_etag"] = object_etag
                verified[variable] = event
                rows.extend(decoded)
        except Exception as error:
            case.update(state="incomplete", failure=cp.failure(error))
            cp.save(state_path, case)
            raise
        record = dict(scope=scope, index=idx_event, index_sha256=digest, assets=verified, rows=rows)
        if (not previous or set(previous["assets"]) != set(verified)
                or any(previous["assets"][key]["message_sha256"] != event["message_sha256"]
                       or previous["assets"][key]["received_at_utc"] != event["received_at_utc"]
                       for key, event in verified.items())
                or {(row["variable"], row["station_id"]) for row in previous["rows"]}
                != {(row["variable"], row["station_id"]) for row in rows}):
            if previous:
                cp.archive(dest, "previous_case_receipt", previous)
            cp.save(record_path, record)
        cp.save(state_path, dict(case, state="complete", verified_count=len(verified),
                                 verified_at_utc=now().isoformat()))
        return record


def run(label, start, stop, variables, stations, workers):
    timer = perf_counter()
    valid = cadence(start, stop, 3)
    records, failures = {}, []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = {stamp: pool.submit(fetch_case, label, stamp, variables, stations) for stamp in valid}
        for n, (stamp, job) in enumerate(jobs.items(), 1):
            try:
                records[stamp] = job.result()
            except (ValueError, AssertionError, requests.RequestException, OSError) as error:
                response = getattr(error, "response", None)
                failures.append(dict(valid_time_utc=stamp.isoformat(), error=type(error).__name__,
                                     detail=str(error)[:220], http_status=response.status_code if response is not None else None))
            if n % 50 == 0 or n == len(jobs):
                print(f"NOAA {label}: {n}/{len(jobs)}, {len(failures)} incomplete", flush=True)
    rows = csv(f"noaa_{label}_fields.csv", [row for item in records.values() for row in item["rows"]])
    assert not rows.empty and not rows.duplicated(["station_id", "variable", "valid_time_utc"]).any()
    index_bytes = sum(item["index"]["response_body_bytes"] for item in records.values())
    assets = [event for item in records.values() for event in item["assets"].values()]
    csv(f"noaa_{label}_receipts.csv", assets)
    stats = dict(expected_times=len(valid), fetched_times=len(records), fields=len(assets), point_rows=len(rows),
                 index_body_bytes=index_bytes, grib_body_bytes=sum(x["response_body_bytes"] for x in assets),
                 decode_cpu_wall_seconds_sum=round(sum(x["decode_seconds"] for x in assets), 3),
                 elapsed_wall_seconds=round(perf_counter()-timer, 3), workers=workers, failures=failures,
                 measured_field_transfer_seconds_sum=round(sum(x["seconds"] for x in assets), 3))
    json_file(OUT / f"noaa_{label}_acquisition.json", stats)
    if failures:
        raise RuntimeError(f"{len(failures)} NOAA times incomplete; rerun to use verified receipts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("temporal", "multiple", "modern_pm10", "inventory"))
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    if args.stage == "inventory":
        points, events = [], []
        for day in (CHEM_START, START+timedelta(days=14)):
            a, b = inventory(day)
            points.extend(a)
            events.extend(b)
        csv("noaa_cycle_inventory.csv", points)
        csv("noaa_inventory_receipts.csv", events)
    elif args.stage == "multiple":
        run("multiple", CHEM_START, CHEM_STOP, list(FIELDS), [s for s in noaa.POINTS if s.startswith("healthyair_")], args.workers)
    elif args.stage == "modern_pm10":
        run("modern_pm10", START+timedelta(days=14), START+timedelta(days=17), ["pm10"], ["cmt8"], args.workers)
    else:
        run("temporal", START, STOP, ["pm25"], ["cmt8"], args.workers)
