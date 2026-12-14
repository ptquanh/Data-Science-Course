"""Retrieve explicit bounded ADS jobs and verify the original CAMS GRIB fields."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from time import perf_counter

import eccodes as ec
from ecmwf.datastores import Client

from cams_config import ads_credentials
from noaa import POINTS
from sources import ADS_DATASET, ADS_REQUEST
from v2 import checkpoint as cp
from v2.common import CHEM_START, CHEM_STOP, OUT, RAW, START, STOP, cadence, csv, json_file, now, sha256

PM25 = "particulate_matter_2.5um"
SURFACE = [PM25, "particulate_matter_10um", "total_aerosol_optical_depth_550nm",
           "2m_temperature", "surface_pressure"]
GASES = ["ozone", "nitrogen_dioxide", "sulphur_dioxide", "carbon_monoxide", "temperature", "specific_humidity"]
CAMS = RAW / "cams"
PARAMS = {
    210073: ("pm25", "ug/m3"), 210074: ("pm10", "ug/m3"), 210207: ("aod550", "1"),
    167: ("temperature_2m", "degC"), 134: ("surface_pressure", "Pa"),
    203: ("o3", "kg/kg"), 210203: ("o3", "kg/kg"), 210121: ("no2", "kg/kg"),
    210122: ("so2", "kg/kg"), 210123: ("co", "kg/kg"), 130: ("temperature_137", "K"),
    133: ("specific_humidity_137", "kg/kg"),
}


def request(start, stop, leads, variables, model_level=None, times=("00:00", "12:00")):
    value = dict(ADS_REQUEST, date=f"{start:%Y-%m-%d}/{stop:%Y-%m-%d}",
                 time=list(times), leadtime_hour=list(map(str, leads)), variable=list(variables))
    if model_level is not None:
        value["model_level"] = [str(model_level)]
    return value


VARIABLES = dict(zip(SURFACE + GASES, (
    "pm25", "pm10", "aod550", "temperature_2m", "surface_pressure",
    "o3", "no2", "so2", "co", "temperature_137", "specific_humidity_137",
)))
NATIVE_UNITS = dict(zip(VARIABLES.values(), (
    "kg m**-3", "kg m**-3", "~", "K", "Pa", "kg kg**-1", "kg kg**-1",
    "kg kg**-1", "kg kg**-1", "K", "kg kg**-1",
)))


def expected_keys(criteria):
    if criteria["type"] != ["forecast"] or criteria["data_format"] != "grib":
        raise cp.CheckpointError("Only native CAMS GRIB forecasts are supported")
    dates = [datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc)
             for day in criteria["date"].split("/")]
    start, stop = dates
    variables = [VARIABLES[name] for name in criteria["variable"]]
    if not variables or len(set(variables)) != len(variables):
        raise cp.CheckpointError("CAMS variables must be unique")
    times = [datetime.strptime(value, "%H:%M") for value in criteria["time"]]
    leads = list(map(int, criteria["leadtime_hour"]))
    levels = {137 if var in list(VARIABLES.values())[5:] else 0 for var in variables}
    if (not times or len(set(times)) != len(times) or not leads or len(set(leads)) != len(leads)
            or stop < start or min(leads) < 0 or len(levels) != 1
            or int(criteria.get("model_level", [0])[0]) != next(iter(levels))):
        raise cp.CheckpointError("Invalid CAMS key scope")
    return {(start + timedelta(days=date, hours=clock.hour, minutes=clock.minute), lead, var)
            for date in range((stop-start).days+1) for clock in times for lead in leads for var in variables}


def proof(path, criteria):
    with cp.ECCODES_LOCK:
        return prove_messages(path, criteria)


def prove_messages(path, criteria):
    expected = expected_keys(criteria)
    north, west, south, east = criteria["area"]
    seen = set()
    records = []
    position = 0
    digest = hashlib.sha256()
    with path.open("rb") as feed:
        while handle := ec.codes_grib_new_from_file(feed):
            try:
                def g(key):
                    return ec.codes_get(handle, key)

                start = ec.codes_get_message_offset(handle)
                raw = ec.codes_get_message(handle)
                size = ec.codes_get_message_size(handle)
                edition = g("edition")
                length_bytes = raw[4:7] if edition == 1 else raw[8:16]
                if (start != position or len(raw) != size or raw[:4] != b"GRIB" or raw[-4:] != b"7777"
                        or int.from_bytes(length_bytes, "big") != size or edition not in (1, 2)):
                    raise cp.CheckpointError("Invalid CAMS GRIB byte layout")
                init = datetime.strptime(f'{g("dataDate"):08d}{g("dataTime"):04d}', "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
                valid = datetime.strptime(f'{g("validityDate"):08d}{g("validityTime"):04d}', "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
                lead = int(g("endStep"))
                param = int(g("paramId"))
                variable = PARAMS.get(param, (None,))[0]
                key = (init, lead, variable)
                if key not in expected:
                    raise cp.CheckpointError("Unexpected CAMS init, lead or variable")
                if key in seen:
                    raise cp.CheckpointError("Duplicate CAMS message key")
                vertical, level, units = g("typeOfLevel"), int(g("level")), g("units")
                allowed_vertical = {"hybrid"} if level == 137 else {"surface", "heightAboveGround"}
                latitude_first = g("latitudeOfFirstGridPointInDegrees")
                latitude_last = g("latitudeOfLastGridPointInDegrees")
                longitude_first = g("longitudeOfFirstGridPointInDegrees")
                longitude_last = g("longitudeOfLastGridPointInDegrees")
                ni, nj = g("Ni"), g("Nj")
                tolerance = 1e-5
                if (g("centre") != "ecmf" or g("gridType") != "regular_ll"
                        or not (-tolerance <= north-latitude_first < .4+tolerance
                                and -tolerance <= latitude_last-south < .4+tolerance
                                and -tolerance <= longitude_first-west < .4+tolerance
                                and -tolerance <= east-longitude_last < .4+tolerance)
                        or abs((ni-1)*.4-(longitude_last-longitude_first)) > tolerance
                        or abs((nj-1)*.4-(latitude_first-latitude_last)) > tolerance
                        or not math.isclose(g("iDirectionIncrementInDegrees"), .4)
                        or not math.isclose(g("jDirectionIncrementInDegrees"), .4)
                        or g("stepUnits") != 1 or g("stepType") != "instant"
                        or valid != init+timedelta(hours=lead)
                        or vertical not in allowed_vertical
                        or level != int(criteria.get("model_level", [0])[0])
                        or units != NATIVE_UNITS[variable]
                        or (level == 137 and g("NV") != 276)):
                    raise cp.CheckpointError("CAMS GRIB metadata does not match request")
                seen.add(key)
                digest.update(raw)
                position += size
                records.append(dict(init_time_utc=init.isoformat(), valid_time_utc=valid.isoformat(),
                                    lead_h=lead, variable=variable, param_id=param, level=level,
                                    vertical_type=vertical, units=units, grid=[ni, nj, latitude_first,
                                    longitude_first, latitude_last, longitude_last], offset=start,
                                    bytes=size, sha256=hashlib.sha256(raw).hexdigest()))
            finally:
                ec.codes_release(handle)
    if seen != expected or position != path.stat().st_size:
        raise cp.CheckpointError(f"Incomplete CAMS GRIB coverage ({len(seen)}/{len(expected)}) or extra bytes")
    whole_sha = digest.hexdigest()
    if sha256(path) != whole_sha:
        raise cp.CheckpointError("CAMS decoded message bytes differ from the payload")
    return dict(bytes=position, sha256=whole_sha, message_count=len(records), messages=records)


def ads_client():
    credentials = ads_credentials()
    if credentials is None:
        raise cp.CheckpointError("ADS authorization required")
    return Client(**credentials, cleanup=False, progress=False, sleep_max=20, maximum_tries=1)


def check_remote_scope(metadata, criteria):
    request_data = metadata.get("metadata", {}).get("request", {}).get("ids")
    if metadata.get("processID") != ADS_DATASET or request_data != criteria:
        raise cp.CheckpointError("ADS job metadata does not match this exact request")


def reconcile(name, criteria, request_id, *, root=None, client_factory=None):
    """Attach an explicitly identified provider job to an ambiguous submission."""
    root = CAMS if root is None else root
    cp.safe_name(name)
    manifest = root / (name+".json")
    with cp.exclusive(root / (name+".lock")):
        record = cp.load(manifest) or {}
        if record.get("state") != "submitting" or record.get("request_id") or record.get("request") != criteria:
            raise cp.CheckpointError("No matching ambiguous CAMS submission")
        remote = (ads_client if client_factory is None else client_factory)().get_remote(request_id)
        metadata = remote.json
        if request_id != remote.request_id:
            raise cp.CheckpointError("ADS returned a different request ID")
        check_remote_scope(metadata, criteria)
        started = datetime.fromisoformat(record["submission_started_at_utc"])
        created = datetime.fromisoformat(metadata["created"])
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if created < started-timedelta(seconds=2):
            raise cp.CheckpointError("ADS job predates the ambiguous submission")
        cp.archive(root / name, "reconciled_submission", record)
        record.update(state="submitted", request_id=request_id, reconciled_at_utc=now().isoformat(),
                      provider_created_at=metadata["created"])
        cp.save(manifest, record)


def retrieve(name, criteria, retry_failed=False, *, root=None, client_factory=None):
    root = CAMS if root is None else root
    cp.safe_name(name)
    expected_keys(criteria)
    manifest, grib, stage = (root / (name+ext) for ext in (".json", ".grib", ".grib.partial"))
    scope = dict(source="CAMS", dataset=ADS_DATASET, request=criteria)
    scope_hash = cp.identity(scope)
    with cp.exclusive(root / (name+".lock")):
        record = cp.load(manifest) or {}
        if record and (record.get("request") != criteria or record.get("scope_sha256", scope_hash) != scope_hash
                       or record.get("source", "CAMS") != "CAMS" or record.get("dataset", ADS_DATASET) != ADS_DATASET):
            raise cp.CheckpointError("CAMS batch name belongs to a different request scope")
        record.update(scope, scope_sha256=scope_hash, checkpoint_version=2)
        history = root / name
        state = record.get("state")
        if state in {"complete", "prepared"}:
            if not record.get("request_id"):
                raise cp.CheckpointError("CAMS payload has no ADS request ID")
            for path in ((grib,) if state == "complete" else (grib, stage)):
                if cp.matches(path, record.get("bytes"), record.get("sha256")):
                    verified = proof(path, criteria)
                    if record.get("messages", verified["messages"]) != verified["messages"]:
                        raise cp.CheckpointError("CAMS message manifest mismatch")
                    # A verified legacy receipt can be used even without an ADS credential.
                    if state == "complete":
                        return grib, dict(record, **verified)
                    if path == stage:
                        if grib.exists():
                            cp.archive(history, "invalid_target", record, grib)
                        cp.promote(stage, grib)
                    record.update(state="complete", committed_at_utc=now().isoformat())
                    cp.save(manifest, record)
                    return grib, record
            cp.archive(history, "invalid_payload", record, grib, stage)
            record["state"] = "submitted" if record.get("request_id") else "submitting"
            cp.save(manifest, record)
        elif grib.exists():
            cp.archive(history, "unverified_target", record, grib)
        if record.get("state") == "submitting" and not record.get("request_id"):
            raise cp.CheckpointError("CAMS submission outcome ambiguous; reconcile the ADS job before restarting")
        completed_transfer = state == "submitted" or (
            state == "failed" and record.get("failure_phase") == "verification")
        if stage.exists() and completed_transfer and record.get("request_id"):
            try:
                verified = proof(stage, criteria)
            except (ValueError, OSError, ec.GribInternalError):
                pass
            else:
                record.update(verified, state="prepared", collected_at_utc=record.get("download_finished_at_utc"),
                              recovery_note="verified_existing_staging", local_stage_verified_at_utc=now().isoformat())
                cp.save(manifest, record)
                cp.promote(stage, grib)
                record.update(state="complete", committed_at_utc=now().isoformat())
                cp.save(manifest, record)
                return grib, record
        if stage.exists():
            cp.archive(history, "interrupted_download", record, stage)
        make_client = ads_client if client_factory is None else client_factory
        client = make_client()
        phase = "submission"
        remote = None
        try:
            if record.get("request_id"):
                remote = client.get_remote(record["request_id"])
                if remote.request_id != record["request_id"]:
                    raise cp.CheckpointError("ADS returned a different request ID")
                if retry_failed and record.get("state") == "failed" and record.get("remote_terminal"):
                    cp.archive(history, "terminal_remote_failure", record)
                    record = dict(scope, scope_sha256=scope_hash, checkpoint_version=2)
            if not record.get("request_id"):
                record.update(state="submitting", submission_started_at_utc=now().isoformat())
                cp.save(manifest, record)
                remote = client.submit(ADS_DATASET, criteria)
                record.update(request_id=remote.request_id, submitted_at_utc=now().isoformat())
                if not record["request_id"]:
                    raise cp.CheckpointError("ADS returned no request ID")
            phase = "download"
            record.update(state="submitted", remote_terminal=False, failure=None, download_finished_at_utc=None)
            cp.save(manifest, record)
            metadata = remote.json
            check_remote_scope(metadata, criteria)
            timer = perf_counter()
            remote.download(str(stage))
            acquired = now()
            phase = "verification"
            record["download_finished_at_utc"] = acquired.isoformat()
            cp.save(manifest, record)
            cp.sync(stage)
            verified = proof(stage, criteria)
            record.update(verified, state="prepared", failure=None, collected_at_utc=acquired.isoformat(),
                          server_started=metadata.get("started"), server_updated=metadata.get("updated"),
                          elapsed_this_call_seconds=round(perf_counter()-timer, 3))
            phase = "prepare"
            cp.save(manifest, record)
        except Exception as error:
            if phase == "submission" and not record.get("request_id"):
                # A lost POST response cannot tell us whether the service accepted the job.
                record.update(state="submitting", failure=cp.failure(error))
            elif phase != "prepare":
                terminal = False
                if phase == "download" and record.get("request_id"):
                    try:
                        terminal = remote.json.get("status") in {"failed", "dismissed", "rejected", "deleted"}
                    except Exception:
                        pass
                record.update(state="failed", failure=cp.failure(error), failure_phase=phase,
                              remote_terminal=terminal, checked_at_utc=now().isoformat())
            if phase != "prepare":
                cp.save(manifest, record)
            raise
        cp.promote(stage, grib)
        record.update(state="complete", committed_at_utc=now().isoformat())
        cp.save(manifest, record)
        return grib, record


def decode(path, stations):
    """Decode station values and carry original message identity, units and vertical level."""
    with cp.ECCODES_LOCK:
        return decode_messages(path, stations)


def decode_messages(path, stations):
    rows = []
    with path.open("rb") as feed:
        while handle := ec.codes_grib_new_from_file(feed):
            try:
                def g(key):
                    return ec.codes_get(handle, key)

                code, name, units = int(g("paramId")), g("shortName"), g("units")
                init = datetime.strptime(f'{g("dataDate"):08d}{g("dataTime"):04d}', "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
                valid = datetime.strptime(f'{g("validityDate"):08d}{g("validityTime"):04d}', "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
                lead = int(g("endStep"))
                assert valid == init+timedelta(hours=lead) and g("stepType") == "instant" and init.hour in (0, 12)
                vertical, level = g("typeOfLevel"), int(g("level"))
                variable, unit = PARAMS.get(code, (name, units))
                if variable in ("pm25", "pm10"):
                    assert units.replace(" ", "").replace("**", "") == "kgm-3"
                    assert vertical == "surface" or (vertical == "heightAboveGround" and level == 0)
                if variable in ("o3", "no2", "so2", "co", "specific_humidity_137", "temperature_137"):
                    assert vertical == "hybrid" and level == 137
                pv = list(ec.codes_get_array(handle, "pv")) if g("NV") else []
                lineage = dict(variable=variable, native_name=name, native_units=units, units=unit,
                               source="CAMS", model_version_reported=None, vertical_type=vertical, vertical_level=level,
                               init_time_utc=init.isoformat(), valid_time_utc=valid.isoformat(), lead_h=lead,
                               grib_file=path.name, ec_param_id=code, path_byte_start=ec.codes_get_message_offset(handle),
                               path_byte_size=ec.codes_get_message_size(handle),
                               message_sha256=hashlib.sha256(ec.codes_get_message(handle)).hexdigest(),
                               pv_count=len(pv), hybrid_a_low=pv[136] if len(pv)==276 else None,
                               hybrid_a_high=pv[137] if len(pv)==276 else None,
                               hybrid_b_low=pv[274] if len(pv)==276 else None,
                               hybrid_b_high=pv[275] if len(pv)==276 else None)
                for station, (lat, lon) in stations.items():
                    point = ec.codes_grib_find_nearest(handle, lat, lon)[0]
                    native = float(point.value)
                    assert math.isfinite(native) and point.distance < 75
                    value = native * 1e9 if variable in ("pm25", "pm10") else native-273.15 if variable == "temperature_2m" else native
                    rows.append(dict(station_id=station, grid_lat=point.lat, grid_lon=point.lon,
                                     grid_distance_km=point.distance, native_value=native, value=value, **lineage))
            finally:
                ec.codes_release(handle)
    assert rows
    return rows


def schedule_jobs():
    return {
        "temporal": (request(START-timedelta(days=1), STOP-timedelta(days=1), range(12, 24), [PM25]),
                     {"cmt8": POINTS["cmt8"]}),
        "surface": (request(CHEM_START-timedelta(days=1), CHEM_STOP-timedelta(days=1), range(12, 24, 3), SURFACE),
                    {key: value for key, value in POINTS.items() if key.startswith("healthyair_")}),
        "gases": (request(CHEM_START-timedelta(days=1), CHEM_STOP-timedelta(days=1), range(12, 24, 3), GASES, 137),
                  {key: value for key, value in POINTS.items() if key.startswith("healthyair_")}),
        "gas_fast": (request(CHEM_START-timedelta(days=1), CHEM_START-timedelta(days=1), range(12, 24, 3),
                             GASES[:4], 137, times=("12:00",)),
                     {key: value for key, value in POINTS.items() if key.startswith("healthyair_")}),
        "gas_thermo": (request(CHEM_START-timedelta(days=1), CHEM_START-timedelta(days=1), range(12, 24, 3),
                               GASES[4:], 137, times=("12:00",)),
                       {key: value for key, value in POINTS.items() if key.startswith("healthyair_")}),
        "modern_pm10": (request(START+timedelta(days=13), START+timedelta(days=16), range(12, 24, 3),
                                 ["particulate_matter_10um"]), {"cmt8": POINTS["cmt8"]}),
    }


def run(name, criteria, points, retry):
    with cp.exclusive(CAMS / (name+".publish.lock")):
        return publish(name, criteria, points, retry)


def publish(name, criteria, points, retry):
    path, manifest = retrieve(name, criteria, retry)
    timer = perf_counter()
    rows = decode(path, points)
    data = csv(f"cams_{name}_fields.csv", rows)
    unique = data.drop_duplicates("path_byte_start")
    assert not data.duplicated(["station_id", "init_time_utc", "lead_h", "ec_param_id"]).any()
    assert len(data) == len(unique)*len(points) and unique.path_byte_size.sum() == path.stat().st_size
    evidence = dict(**manifest, decoded_messages=len(unique), station_rows=len(data),
                    variables=data.groupby("variable").size().to_dict(), decode_seconds=round(perf_counter()-timer, 3))
    json_file(OUT / f"cams_{name}_acquisition.json", evidence)


def statuses(names):
    credentials=ads_credentials()
    if credentials is None:
        raise SystemExit("ADS authorization required")
    client=Client(**credentials,progress=False,timeout=15,maximum_tries=1)
    rows=[]
    for name in names:
        file=CAMS/(name+".json")
        if file.is_file():
            saved=json.loads(file.read_text(encoding="utf-8"))
            if saved.get("request_id"):
                job=client.get_remote(saved["request_id"]).json
                row={key:job.get(key) for key in ("status","created","started","updated")}
                rows.append(dict(batch=name,request_id=saved["request_id"],checked_at_utc=now().isoformat(),**row))
    json_file(OUT/"ads_gas_job_status.json" if set(names)<={"gases","gas_fast","gas_thermo"} else OUT/"ads_job_status.json",rows)
    print(json.dumps(rows,indent=2),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jobs", nargs="*", choices=list(schedule_jobs()))
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--reconcile", metavar="REQUEST_ID", help="Bind an ADS job to one ambiguous submission")
    parser.add_argument("--status",action="store_true",help="Read saved ADS job states without submitting or downloading")
    parsed = parser.parse_args()
    jobs = schedule_jobs()
    if parsed.reconcile:
        if len(parsed.jobs) != 1 or parsed.status:
            parser.error("--reconcile requires exactly one named job")
        name = parsed.jobs[0]
        reconcile(name, jobs[name][0], parsed.reconcile)
        raise SystemExit(0)
    if parsed.status:
        statuses(parsed.jobs or list(jobs))
        raise SystemExit(0)
    errors = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        default = [name for name in jobs if name not in ("gas_fast","gas_thermo")]
        pending = {name: pool.submit(run, name, *jobs[name], parsed.retry_failed) for name in (parsed.jobs or default)}
        for name, future in pending.items():
            try:
                future.result()
            except Exception as error:
                errors.append(name)
                print(f"{name}: {type(error).__name__}", flush=True)
    if errors:
        raise SystemExit("CAMS jobs incomplete: " + ", ".join(errors))
