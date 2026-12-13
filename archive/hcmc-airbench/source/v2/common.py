"""Shared output locations and evidence utilities for the bounded V2 pilots."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter

import pandas as pd
import requests

from v1_common import ROOT, json_file, sha256

WORK = ROOT / "data" / "v2_work"
RAW = WORK / "raw"
OUT = WORK / "evidence"
START = datetime(2026, 7, 1, tzinfo=timezone.utc)
STOP = datetime(2026, 8, 1, tzinfo=timezone.utc)
CHEM_START = datetime(2021, 7, 15, tzinfo=timezone.utc)
CHEM_STOP = datetime(2021, 7, 18, tzinfo=timezone.utc)


def now():
    return datetime.now(timezone.utc)


def cadence(start, stop, every):
    return [start+timedelta(hours=offset) for offset in range(0, int((stop-start).total_seconds()//3600), every)]


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = path.with_suffix(path.suffix+".partial")
    staged.write_bytes(data)
    staged.replace(path)


def csv(name, records):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = records if isinstance(records, pd.DataFrame) else pd.DataFrame(records)
    stage = path.with_suffix(".partial")
    frame.to_csv(stage, index=False, float_format="%.12g", date_format="%Y-%m-%dT%H:%M:%SZ")
    stage.replace(path)
    return frame


def get(url, params=None, *, headers=None, timeout=30, method="GET", session=None):
    start = now()
    timer = perf_counter()
    response = (session or requests).request(method, url, params=params, headers=headers, timeout=(10, timeout))
    evidence = {
        "url": response.url, "started_at_utc": start.isoformat(), "received_at_utc": now().isoformat(),
        "http_status": response.status_code, "seconds": round(perf_counter()-timer, 4),
        "response_body_bytes": len(response.content), "etag": response.headers.get("ETag"),
        "last_modified": response.headers.get("Last-Modified"), "content_range": response.headers.get("Content-Range"),
    }
    return response, evidence
