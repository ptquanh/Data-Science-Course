"""Run a single manual V2 receipt poll; no task installation or forecasting."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
import hashlib
import json
import os
from tempfile import TemporaryDirectory
from pathlib import Path

import requests
from ecmwf.datastores import Client

from cams_config import _read_settings, ads_credentials
import noaa
from sources import ADS_DATASET, OPENAQ
from v11_collector import AG, IEM, OQ
from v2 import noaa_pilot, provenance
from v2.cams_pilot import PM25, decode, request
from v2.common import OUT, RAW, ROOT, csv, get, json_file, now
from v2.provenance import Check, stamp

LIVE = RAW / "live"
AG_CURRENT = AG+"/measures/current"
ADS = "https://ads.atmosphere.copernicus.eu/api/retrieve/v1"


def outcome(status):
    return ("unauthorized" if status in (401, 403) else "request_rejected" if status < 500 else "transport_error")


def event(source, endpoint, subject, result, info=None, reply=None, **values):
    info = info or {}
    when = stamp(now())
    return Check(source, endpoint, subject, result, info.get("started_at_utc", when),
                 info.get("received_at_utc", when), http_status=info.get("http_status"),
                 last_modified=info.get("last_modified"), etag=info.get("etag"),
                 response_sha256=hashlib.sha256(reply.content).hexdigest() if reply is not None else None, **values)


def valid_negative(reply):
    return reply.status_code == 404 and b"<Code>NoSuchKey</Code>" in reply.content


def noaa_case(init, lead=12):
    url = noaa.obj_url(init, lead)
    endpoint = noaa.BASE+"/GEFS-Aerosols/index-and-range"
    key = f"{init:%Y%m%d%H}-f{lead:03d}-pm25"
    valid = init+timedelta(hours=lead)
    meta = dict(model_init=init.isoformat(), valid_time=valid.isoformat(), receipt_scope="grib_message")
    reply, info = get(url+".idx")
    if valid_negative(reply):
        return event("NOAA", endpoint, key, "confirmed_unavailable", info, reply, **meta,
                     coverage_note="S3 NoSuchKey for exact expected GEFS index at poll time")
    if not reply.ok:
        return event("NOAA", endpoint, key, outcome(reply.status_code), info, reply, **meta)
    parsed = [line.split(":") for line in reply.text.splitlines() if line]
    try:
        body, field = noaa_pilot.download(url, init, lead, "pm25", parsed)
        noaa_pilot.verify_field(body, field, url, noaa_pilot.span(parsed, "pm25", init, lead), "pm25", None)
        noaa_pilot.decode(body, init, lead, "pm25", ["cmt8"], field)
    except requests.HTTPError as error:
        failed = error.response
        status = failed.status_code if failed is not None else 599
        return event("NOAA", endpoint, key, outcome(status), dict(info,http_status=status), failed, **meta)
    except (ValueError, AssertionError):
        return event("NOAA", endpoint, key, "invalid_response", info, reply, **meta)
    field["started_at_utc"] = info["started_at_utc"]
    return event("NOAA", endpoint, key, "received", field, **meta, payload=body,
                 coverage_note="GEFS-Aerosols object identity verified; exact upstream build unreported")


def openaq_daily(day):
    path = f"records/csv.gz/locationid=3276359/year={day:%Y}/month={day:%m}/location-3276359-{day:%Y%m%d}.csv.gz"
    reply, info = get(OPENAQ+path)
    meta = dict(receipt_scope="daily_archive_object",
                coverage_note="Day-file receipt; no observation availability assigned")
    if valid_negative(reply):
        return event("OpenAQ", OPENAQ, path, "confirmed_unavailable", info, reply, **meta)
    if not reply.ok:
        return event("OpenAQ", OPENAQ, path, outcome(reply.status_code), info, reply, **meta)
    if not reply.content.startswith(b"\x1f\x8b"):
        return event("OpenAQ", OPENAQ, path, "invalid_response", info, reply, **meta)
    return event("OpenAQ", OPENAQ, path, "received", info, reply, **meta, payload=reply.content)


def measurement(source):
    key = os.environ.get("OPENAQ_API_KEY") or _read_settings(ROOT/".env", "=").get("OPENAQ_API_KEY")
    url, params, headers, label = {
        "IEM": (IEM, {"station": "VVTS", "network": "VN__ASOS"}, None, "VVTS"),
        "OpenAQ": (OQ, {"limit": 8}, {"X-API-Key": key} if key else None, "11357424"),
        "AirGradient": (AG_CURRENT, None, None, "860"),
    }[source]
    reply, info = get(url, params, headers=headers)
    if not reply.ok:
        return event(source, url, label+":latest", outcome(reply.status_code), info, reply, receipt_scope="latest_query")
    try:
        root = reply.json()
        if source == "IEM":
            assert root["id"] == label
            row = root["last_ob"]
            instant = row["utc_valid"]
        elif source == "OpenAQ":
            row = max(root["results"], key=lambda item: stamp(item["period"]["datetimeTo"]["utc"]))
            instant = row["period"]["datetimeTo"]["utc"]
        else:
            row = root
            assert str(row["locationId"]) == label and row["pm25"] is not None
            instant = row["measuredAt"]
        instant = stamp(instant)
        assert instant <= stamp(info["received_at_utc"])
    except (ValueError, TypeError, AssertionError, KeyError):
        return event(source, url, label+":latest", "invalid_response", info, reply, receipt_scope="latest_query")
    payload = json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return event(source, url, label+":"+instant, "received", info, reply, valid_time=instant,
                 receipt_scope="provider_measurement", payload=payload,
                 coverage_note="Observed time from provider; publication time unknown")


def cams_current(init, refresh=False):
    lead = 24
    valid = init+timedelta(hours=lead)
    subject = f"{init:%Y%m%d%H}-f{lead:03d}-pm25"
    checkpoint = LIVE / f"cams-{subject}.json"
    recorded = json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint.is_file() else {}
    meta = dict(model_init=init.isoformat(), valid_time=valid.isoformat(), receipt_scope="ads_request_payload")
    creds = ads_credentials()
    if not creds:
        return event("CAMS", ADS, subject, "unauthorized", **meta)
    start = stamp(now())
    client = Client(**creds, cleanup=False, progress=False, timeout=20, maximum_tries=1)
    try:
        if recorded.get("downloaded") and not refresh:
            return event("CAMS", ADS, subject, "cached_without_poll", provider_job_id=recorded["request_id"], **meta)
        if recorded.get("request_id") and not recorded.get("downloaded") and not (recorded.get("terminal") and refresh):
            job = client.get_remote(recorded["request_id"])
        else:
            job = client.submit(ADS_DATASET, request(init, init, [lead], [PM25],
                                                     times=(init.strftime("%H:%M"),)))
            recorded = dict(request_id=job.request_id)
            json_file(checkpoint, recorded)
        provider = dict(provider_job_id=recorded["request_id"], **meta)
        state = job.json.get("status")
        if state != "successful":
            result = "request_rejected" if state in ("failed", "rejected", "dismissed", "deleted") else "pending"
            if result == "request_rejected":
                json_file(checkpoint, {**recorded, "terminal": True})
            return event("CAMS", ADS, subject, result,
                         dict(started_at_utc=start, received_at_utc=stamp(now()), http_status=200), **provider,
                         coverage_note=f"ADS job {state}; this does not establish absence of the forecast")
        with TemporaryDirectory(prefix="cams-live-", dir=LIVE) as tmp:
            file = Path(tmp) / "subset.grib"
            job.download(str(file))
            acquired = stamp(now())
            rows = decode(file, {"cmt8": noaa.POINTS["cmt8"]})
            assert len(rows)==1 and rows[0]["lead_h"]==lead and stamp(rows[0]["init_time_utc"])==stamp(init)
            body = file.read_bytes()
        # The caller checkpoints the completed job after the revision is committed.
        return event("CAMS", ADS, subject, "received",
                     dict(started_at_utc=start, received_at_utc=acquired, http_status=200),
                     **provider, payload=body, coverage_note="Verified ADS subset receipt; publication time unknown")
    except (ValueError, AssertionError, requests.RequestException, OSError) as error:
        response = getattr(error,"response",None)
        code = response.status_code if response is not None else None
        result = outcome(code) if code else "invalid_response" if isinstance(error,(ValueError,AssertionError)) else "transport_error"
        return event("CAMS", ADS, subject, result, dict(started_at_utc=start, http_status=code),
                     coverage_note=type(error).__name__, **meta)


def export(con):
    for table in ("availability_check","revision"):
        rows = [dict(item) for item in con.execute(f"SELECT * FROM {table} ORDER BY rowid")]
        csv(f"live_{table}.csv", rows)
    stats = [{"source":row[0], "receipt_scope":row[1], "outcome":row[2], "checks":row[3]}
             for row in con.execute("""SELECT source,receipt_scope,outcome,COUNT(*) FROM availability_check
                                       GROUP BY source,receipt_scope,outcome""")]
    json_file(OUT / "live_audit.json", dict(checked_at_utc=stamp(now()), source_outcomes=stats,
              revision_count=con.execute("SELECT COUNT(*) FROM revision").fetchone()[0],
              eligible_unsuccessful_bounds=con.execute("""SELECT COUNT(*) FROM revision
                          WHERE last_valid_unsuccessful_at_utc IS NOT NULL""").fetchone()[0],
              integrity_and_payloads=True, scheduler_modified=False))


def run(cams_init=None, only_cams=False, refresh_cams=False):
    from zoneinfo import ZoneInfo

    observed = now()
    synoptic = observed.replace(hour=observed.hour//6*6, minute=0, second=0,microsecond=0)
    day = observed.replace(hour=0, minute=0, second=0,microsecond=0)
    init = cams_init or (day+timedelta(hours=12) if observed.hour>=22 else day if observed.hour>=10 else day-timedelta(hours=12))
    assert init.hour in (0,12) and init.minute==0
    yesterday = observed.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date()-timedelta(days=1)
    probes = [("CAMS", ADS, cams_current, (init,refresh_cams))]
    if not only_cams:
        probes += [("NOAA", noaa.BASE, noaa_case, (time,)) for time in (synoptic, synoptic-timedelta(hours=6))]
        probes += [(source, url, measurement, (source,)) for source,url in (("IEM", IEM),("OpenAQ", OQ),("AirGradient", AG_CURRENT))]
        probes += [("OpenAQ", OPENAQ, openaq_daily, (yesterday-timedelta(days=lag),)) for lag in range(5)]
    with closing(provenance.connect(LIVE/"ledger.sqlite")) as con, ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = [(source,url,pool.submit(fn,*args)) for source,url,fn,args in probes]
        for source, url, future in outcomes:
            try:
                check = future.result()
            except requests.RequestException as error:
                check = event(source, url, "unresolved", "transport_error", coverage_note=type(error).__name__)
            provenance.record(con,LIVE,check)
            if check.source=="CAMS" and check.outcome=="received":
                json_file(LIVE/f"cams-{check.subject}.json", dict(request_id=check.provider_job_id, downloaded=True))
            print(f"{check.source} · {check.subject} · {check.outcome}", flush=True)
        provenance.verify(con,LIVE)
        export(con)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cams-init", type=datetime.fromisoformat)
    parser.add_argument("--only-cams", action="store_true")
    parser.add_argument("--refresh-cams", action="store_true")
    args = parser.parse_args()
    run(args.cams_init, args.only_cams, args.refresh_cams)
