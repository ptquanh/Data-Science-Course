"""First receipt and append-only issuance for the V1.1 prospective protocol."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from functools import partial
import hashlib
import json
import math
import os
import sqlite3
from zoneinfo import ZoneInfo

import joblib
import pandas as pd
import requests

import noaa
from sources import OPENAQ
from v1_common import ROOT, json_file, sha256

WORK = ROOT / "data" / "v11_work"
FROZEN = WORK / "frozen"
LIVE = WORK / "collector"
PROTOCOL = ROOT / "v11_protocol.json"
P = json.loads(PROTOCOL.read_text(encoding="utf-8"))
IEM = "https://mesonet.agron.iastate.edu/json/current.py"
OQ = "https://api.openaq.org/v3/sensors/11357424/hours"
AG = "https://map-data.airgradient.com/map/api/v1/locations/860"


def utc():
    return datetime.now(timezone.utc)


def dt(value):
    return datetime.fromisoformat(value)


def as_json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False)


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=20)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS heartbeat (
      utc TEXT NOT NULL, event TEXT NOT NULL, detail TEXT NOT NULL, PRIMARY KEY(utc,event));
    CREATE TABLE IF NOT EXISTS receipts (
      id TEXT PRIMARY KEY, source TEXT NOT NULL, station TEXT NOT NULL,
      first_seen_at_utc TEXT NOT NULL, collected_at_utc TEXT NOT NULL,
      model_init_time_utc TEXT, valid_time_utc TEXT, nominal_lead_h INTEGER,
      sha256 TEXT NOT NULL, url TEXT NOT NULL, metadata TEXT NOT NULL,
      CHECK(julianday(first_seen_at_utc)<=julianday(collected_at_utc)));
    CREATE TABLE IF NOT EXISTS predictions (
      protocol TEXT NOT NULL, phase TEXT NOT NULL, field_id TEXT NOT NULL REFERENCES receipts(id),
      station TEXT NOT NULL, model TEXT NOT NULL, model_sha256 TEXT NOT NULL, manifest_sha256 TEXT NOT NULL,
      model_init_time_utc TEXT NOT NULL, receipt_first_seen_at_utc TEXT NOT NULL,
      receipt_collected_at_utc TEXT NOT NULL, decision_time_utc TEXT NOT NULL, valid_time_utc TEXT NOT NULL,
      nominal_lead_h INTEGER NOT NULL, effective_lead_h REAL NOT NULL CHECK(effective_lead_h>0),
      predicted_pm25 REAL NOT NULL CHECK(predicted_pm25>=0), features_json TEXT NOT NULL,
      PRIMARY KEY(protocol,field_id,model),
      CHECK(julianday(receipt_collected_at_utc)<=julianday(decision_time_utc)
        AND julianday(decision_time_utc)<julianday(valid_time_utc)));
    """)
    for tab in ("heartbeat", "receipts", "predictions"):
        for action in ("UPDATE", "DELETE"):
            con.execute(f"""CREATE TRIGGER IF NOT EXISTS {tab}_{action.lower()}_denied
                            BEFORE {action} ON {tab}
                            BEGIN SELECT RAISE(ABORT,'append-only ledger'); END""")
    return con


def normalized(r, source, station, key, stamp, payload, url):
    digest = hashlib.sha256(payload).hexdigest()
    return dict(id=f"{source}:{key}:{digest[:20]}", source=source, station=station,
                first_seen_at_utc=stamp.isoformat(), collected_at_utc=stamp.isoformat(),
                model_init_time_utc=None, valid_time_utc=r.get("valid_time_utc"),
                nominal_lead_h=None, sha256=digest, url=url, metadata=as_json(r))


def store(con, data):
    con.execute("""INSERT OR IGNORE INTO receipts VALUES
                   (:id, :source, :station, :first_seen_at_utc, :collected_at_utc,
                    :model_init_time_utc,:valid_time_utc,:nominal_lead_h,:sha256,:url,:metadata)""", data)
    con.commit()


def fresh_noaa(pair):
    init, lead = pair
    valid = init + timedelta(hours=lead)
    if valid <= utc():
        return "expired", None
    key = f"{init:%Y%m%d%H}-{lead:03d}"
    try:
        rec, _ = noaa.extract(valid, lead)
    except (requests.RequestException, ValueError, OSError, RuntimeError) as error:
        response = getattr(error, "response", None)
        return f"http_{response.status_code}" if response is not None else type(error).__name__, None
    timestamp = rec["collected_at_utc"]
    pm = rec["points"][P["station_id"]]["nearest"]
    if not math.isfinite(pm) or pm < 0:
        raise ValueError("NOAA grid value invalid")
    return "received", dict(
        id=f"noaa:{key}", source="NOAA", station=P["station_id"],
        first_seen_at_utc=timestamp, collected_at_utc=timestamp, model_init_time_utc=init.isoformat(),
        valid_time_utc=valid.isoformat(), nominal_lead_h=lead, sha256=rec["payload_sha256"],
        url=rec["url"], metadata=as_json(dict(pm25_forecast=pm, archive_etag=rec["etag"],
                                             archive_last_modified=rec["archive_last_modified"],
                                             grid=rec["points"][P["station_id"]], units=rec["units"])),
    )


def observe(source):
    try:
        if source == "IEM":
            r = requests.get(IEM, params={"station": "VVTS", "network": "VN__ASOS"}, timeout=(7, 15))
            r.raise_for_status()
            now, data = utc(), r.json()
            last = data["last_ob"]
            valid = dt(last["utc_valid"])
            assert data["id"] == "VVTS" and valid <= now
            metadata = dict(last, valid_time_utc=valid.isoformat())
            asset = as_json(last).encode()
            return f"received_age_h={(now-valid).total_seconds()/3600:.2f}", [
                normalized(metadata, source, "vvts", valid.isoformat(), now, asset, r.url)
            ]
        if source == "OpenAQ_hourly":
            headers = {"X-API-Key": os.environ["OPENAQ_API_KEY"]} if os.environ.get("OPENAQ_API_KEY") else {}
            r = requests.get(OQ, params={"limit": 8}, headers=headers, timeout=(7, 15))
            r.raise_for_status()
            now = utc()
            snapshot = []
            for record in r.json().get("results", []):
                valid = dt(record["period"]["datetimeTo"]["utc"])
                assert valid <= now
                snapshot.append(normalized(dict(record, valid_time_utc=valid.isoformat()),
                                           source, "cmt8", valid.isoformat(), now, as_json(record).encode(), r.url))
            return ("received" if snapshot else "no_records"), snapshot
        if source == "AirGradient":
            r = requests.get(AG + "/measures/current", timeout=(7, 15))
            r.raise_for_status()
            now, data = utc(), r.json()
            valid = dt(data["measuredAt"])
            assert data["locationId"] == 860 and valid <= now and data["pm25"] is not None
            return f"received_age_h={(now-valid).total_seconds()/3600:.2f}", [
                normalized(dict(data=data, valid_time_utc=valid.isoformat(), licence="CC BY-SA 4.0",
                                attribution="AirGradient / Thomas Versteeg, CMT8 map ID 860"),
                           source, "cmt8", valid.isoformat(), now, r.content, r.url)
            ]
        # S3 daily archive: file receipt, independent of per-measurement arrival.
        today = utc().astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date()
        for lag in range(1, 6):
            day = today-timedelta(days=lag)
            url = (f"{OPENAQ}records/csv.gz/locationid=3276359/year={day:%Y}/month={day:%m}/"
                   f"location-3276359-{day:%Y%m%d}.csv.gz")
            r = requests.get(url, timeout=(7, 14))
            if r.status_code == 404:
                continue
            r.raise_for_status()
            now = utc()
            digest = hashlib.sha256(r.content).hexdigest()
            SNAP_DIR = LIVE / "openaq_daily"
            SNAP_DIR.mkdir(parents=True, exist_ok=True)
            cache = SNAP_DIR / f"{day:%Y%m%d}-{digest[:16]}.csv.gz"
            if not cache.exists():
                tmp = cache.with_suffix(".partial")
                tmp.write_bytes(r.content)
                tmp.replace(cache)
            meta = dict(local_archive_date=day.isoformat(), file=cache.name,
                        archive_last_modified=r.headers.get("Last-Modified"))
            return "received_daily_object", [normalized(meta, source, "cmt8", day.isoformat(), now, r.content, r.url)]
        return "no_recent_daily_objects", []
    except (requests.RequestException, OSError, ValueError, KeyError, AssertionError) as error:
        response = getattr(error, "response", None)
        return f"http_{response.status_code}" if response is not None else type(error).__name__, []


def issuing_features(r, pm):
    local = dt(r["valid_time_utc"]).astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
    hour = local.hour * 2 * math.pi / 24
    year = (local.timetuple().tm_yday-1) * 2 * math.pi / 365.25
    return dict(pm25_forecast=pm, lead_time_hours=r["nominal_lead_h"], hour_sin=math.sin(hour),
                hour_cos=math.cos(hour), year_sin=math.sin(year), year_cos=math.cos(year))


def issuer(con, model_dir=FROZEN):
    manifest_path = model_dir / "model_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    conf = json.loads((model_dir / "training_config.json").read_text(encoding="utf-8"))
    assert manifest["protocol_sha256"] == sha256(PROTOCOL)
    assert sha256(model_dir / "training_config.json") == manifest["sha256"]["training_config.json"]
    assert sha256(model_dir / "rf_time_noaa.joblib") == manifest["sha256"]["rf_time_noaa.joblib"]
    model = joblib.load(model_dir / "rf_time_noaa.joblib")
    manifest_digest = sha256(manifest_path)
    con.row_factory = sqlite3.Row
    rows = con.execute("""SELECT r.* FROM receipts r LEFT JOIN predictions p
      ON p.field_id=r.id AND p.protocol=? WHERE r.source='NOAA' AND p.field_id IS NULL""", (P["version"],))
    written = 0
    for r in rows.fetchall():
        valid, collected = dt(r["valid_time_utc"]), dt(r["collected_at_utc"])
        if valid <= utc():
            continue
        pm = json.loads(r["metadata"])["pm25_forecast"]
        f = issuing_features(r, pm)
        columns = conf["models"]["RF_TIME_NOAA"]["features"]
        assert set(f) == set(columns)
        row = pd.DataFrame([f], columns=columns)
        options = dict(B0=pm, B3=pm-conf["fixed_bias_by_lead"][str(r["nominal_lead_h"])],
                       RF_TIME_NOAA=pm+model.predict(row)[0])
        decision = utc()
        if not dt(manifest["frozen_at_utc"]) <= decision or not collected <= decision < valid:
            continue
        candidate = (
            dt(P["target_start_utc"]) <= valid < dt(P["target_end_exclusive_utc"])
            and dt(r["model_init_time_utc"]) >= dt(P["warmup_start_utc"])
        )
        phase = "prospective_candidate" if candidate else "shadow"
        with con:
            for name in P["active_models"]:
                digest = manifest["sha256"][
                    "rf_time_noaa.joblib" if name == "RF_TIME_NOAA" else "training_config.json"
                ]
                con.execute("""INSERT OR IGNORE INTO predictions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (P["version"], phase, r["id"], P["station_id"], name, digest, manifest_digest,
                             r["model_init_time_utc"], r["first_seen_at_utc"], r["collected_at_utc"],
                             decision.isoformat(), valid.isoformat(), r["nominal_lead_h"],
                             (valid-decision).total_seconds()/3600, float(max(0, options[name])),
                             as_json(dict(f, source_sha256=r["sha256"]))))
                written += con.execute("SELECT changes()").fetchone()[0]
    con.row_factory = None
    return written


def heartbeat(con, event, detail):
    with con:
        con.execute("INSERT INTO heartbeat VALUES (?,?,?)", (utc().isoformat(), event, as_json(detail)))


def warmup_status(con, now):
    start, stop = dt(P["warmup_start_utc"]), dt(P["target_start_utc"])
    if now < start:
        return dict(state="pending_start", completed_polls=0, qualified=False)
    cutoff = min(stop, now)
    ticks = [dt(r[0]) for r in con.execute("SELECT utc FROM heartbeat WHERE event='finish' ORDER BY utc")]
    ticks = [t for t in ticks if start <= t <= cutoff]
    ordered = [start, *ticks, cutoff]
    max_gap = max((b-a).total_seconds()/60 for a, b in zip(ordered, ordered[1:]))
    qualified = now >= stop and bool(ticks) and max_gap <= P["warmup_max_heartbeat_gap_minutes"]
    return dict(state=("complete" if now >= stop else "in_progress"), completed_polls=len(ticks),
                max_gap_minutes=round(max_gap, 3), qualified=qualified)


def main(skip_issuance=False):
    begin = utc()
    noaa.CACHE = LIVE / "noaa_extractions"
    with closing(connect(LIVE / "ledger.sqlite")) as con:
        heartbeat(con, "start", {"utc_host": begin.isoformat()})
        current = begin.replace(hour=begin.hour//6*6, minute=0, second=0, microsecond=0)
        existing = {row[0] for row in con.execute("SELECT id FROM receipts WHERE source='NOAA'")}
        candidates = [(current - timedelta(hours=h), lead) for h in range(0, 25, 6) for lead in P["lead_hours"]]
        tasks = [(i, l) for i, l in candidates if i+timedelta(hours=l)>begin
                 and f"noaa:{i:%Y%m%d%H}-{l:03d}" not in existing]
        statuses = {}
        with ThreadPoolExecutor(max_workers=8) as pool:
            probes = {s: pool.submit(observe, s) for s in ("IEM", "OpenAQ_hourly", "AirGradient", "OpenAQ_daily")}
            for (initialization, lead), (status, receipt) in zip(tasks, pool.map(fresh_noaa, tasks)):
                if receipt:
                    store(con, receipt)
                statuses[f"{initialization:%Y%m%d%H}-{lead:03d}"] = status
            for source, future in probes.items():
                statuses[source], receipts = future.result()
                for receipt in receipts:
                    store(con, receipt)
        inserted = 0 if skip_issuance else issuer(con)
        heartbeat(con, "finish", dict(probes=statuses, predictions_appended=inserted, seconds=(utc()-begin).total_seconds()))
        counts = dict(con.execute("SELECT source,count(*) FROM receipts GROUP BY source"))
        issued = dict(con.execute("SELECT phase,count(*) FROM predictions GROUP BY phase"))
        result = dict(last_heartbeat_utc=utc().isoformat(), receipts_by_source=counts,
                      predictions_by_phase=issued, statuses=statuses, issued_this_run=inserted,
                      protocol_target_start=P["target_start_utc"], warmup=warmup_status(con, utc()))
        json_file(LIVE / "status.json", result)
        print(as_json(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect-only", action="store_true")
    try:
        main(parser.parse_args().collect_only)
    except Exception as error:
        with closing(connect(LIVE/"ledger.sqlite")) as db:
            heartbeat(db, "failed", {"exception": type(error).__name__})
        raise
