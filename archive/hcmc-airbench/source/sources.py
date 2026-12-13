"""Acquire observations and preserve source responses and download metadata."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
from threading import local
from time import perf_counter, sleep
from urllib.parse import quote
from xml.etree import ElementTree

import requests

from cams_config import ads_credentials

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
LOG = ROOT / "logs"
OPENAQ = "https://openaq-data-archive.s3.amazonaws.com/"
IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
MENDELEY = "https://data.mendeley.com/public-api/datasets/pk6tzrjks8/"
ADS_DATASET = "cams-global-atmospheric-composition-forecasts"
ADS_PROCESS = f"https://ads.atmosphere.copernicus.eu/api/retrieve/v1/processes/{ADS_DATASET}"
ADS_REQUEST = {
    "date": "2026-07-29/2026-08-31",
    "time": ["00:00", "12:00"],
    "leadtime_hour": ["12", "24", "36", "48", "72"],
    "type": ["forecast"],
    "variable": ["particulate_matter_2.5um"],
    "area": [11.2, 106.2, 10.4, 107.2],
    "data_format": "grib",
}
NS = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
STATE = local()


def received():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".partial")
    temp.write_bytes(body)
    temp.replace(path)


def record(path, content):
    write(path, json.dumps(content, ensure_ascii=False, indent=2).encode("utf-8"))


def get(url, params=None):
    if not hasattr(STATE, "session"):
        STATE.session = requests.Session()
    for attempt in range(3):
        try:
            response = STATE.session.get(url, params=params, timeout=(8, 45))
            response.raise_for_status()
            return response
        except requests.RequestException:
            if attempt == 2:
                raise
            sleep(1 + attempt)


def cached(path, url, params=None, seed=None, expected_hash=None):
    mode = "local_cache"
    complete_url = requests.Request("GET", url, params=params).prepare().url
    if not path.exists():
        if seed and seed.exists() and (not expected_hash or digest(seed.read_bytes()) == expected_hash):
            mode = "reused_previous_run"
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(seed, path)
        else:
            mode = "downloaded"
            response = get(url, params=params)
            if expected_hash and digest(response.content) != expected_hash:
                raise ValueError(f"Checksum mismatch at {url}")
            write(path, response.content)
    body = path.read_bytes()
    sha256 = digest(body)
    if expected_hash and sha256 != expected_hash:
        raise ValueError(f"Checksum mismatch for {path}")
    return dict(url=complete_url, path=str(path.relative_to(ROOT)).replace("\\", "/"),
                sha256=sha256, bytes=len(body), mode=mode)


def openaq(seed):
    base = "records/csv.gz/locationid=3276359/"
    inventory = []
    for year in (2024, 2025, 2026):
        params = {"list-type": "2", "prefix": f"{base}year={year}/"}
        response = get(OPENAQ, params)
        write(RAW / "openaq" / f"inventory-{year}.xml", response.content)
        xml = ElementTree.fromstring(response.content)
        if xml.findtext("s:IsTruncated", namespaces=NS) != "false":
            raise ValueError(f"Incomplete inventory for {year}")
        for node in xml.findall("s:Contents", NS):
            inventory.append(dict(
                key=node.findtext("s:Key", namespaces=NS),
                etag=node.findtext("s:ETag", namespaces=NS),
                last_modified=node.findtext("s:LastModified", namespaces=NS),
                bytes=int(node.findtext("s:Size", namespaces=NS)),
            ))
    old = RAW / "openaq" / "prior-20250901-20260901.csv"
    if seed and (seed / "openaq_cmt8_archive.csv").exists() and not old.exists():
        shutil.copyfile(seed / "openaq_cmt8_archive.csv", old)
    reuse = old.exists()
    if reuse:
        # Check that the previous concatenation has one complete batch for each
        # inventory date. Re-fetch a missing day if the legacy file lacks it.
        import pandas as pd
        frame = pd.read_csv(old, usecols=["datetime"])
        days_seen = set(frame.datetime.str[:10].str.replace("-", ""))
    else:
        days_seen = set()

    def acquire(item):
        key = item["key"]
        name = key.rsplit("/", 1)[-1]
        day = name.removesuffix(".csv.gz").rsplit("-", 1)[-1]
        url = OPENAQ + quote(key, safe="/=")
        if reuse and "20250901" <= day <= "20260901" and day in days_seen:
            return {**item, "url": url, "mode": "previous_daily_extract"}
        file = cached(RAW / "openaq" / "days" / name, url)
        if file["bytes"] != item["bytes"]:
            raise ValueError(f"Size mismatch for OpenAQ {key}")
        return {**item, **file}

    with ThreadPoolExecutor(max_workers=12) as pool:
        items = list(pool.map(acquire, inventory))
    legacy = cached(old, "https://docs.openaq.org/aws/about") if reuse else None
    return dict(objects=items, prior_extract=legacy, inventory_checked_at=received())


def healthyair(seed):
    results = {}
    for version in (1, 2):
        listing = get(MENDELEY + "files", {"version": version, "folder_id": "root"})
        snapshot = get(MENDELEY + "snapshot", {"version": version})
        write(RAW / "healthyair" / f"files-v{version}.json", listing.content)
        write(RAW / "healthyair" / f"snapshot-v{version}.json", snapshot.content)
        results[f"v{version}"] = dict(
            files_http=listing.status_code, snapshot_http=snapshot.status_code,
            snapshot_version=snapshot.json()["version"], files_response=listing.json(),
        )
        if version == 1:
            file = next(item for item in listing.json() if item["filename"].endswith(".csv"))
            content = file["content_details"]
            # A matching repository SHA-256 authenticates previously acquired bytes.
            # Also touch the public file URL without transferring the CSV again.
            try:
                direct = requests.head(content["download_url"], allow_redirects=True, timeout=(8, 15))
                results["direct_head_http"] = direct.status_code
            except requests.RequestException as error:
                results["direct_head_http"] = type(error).__name__
            results["file"] = cached(
                RAW / "healthyair" / file["filename"], content["download_url"],
                seed=seed / "healthyair-direct-mirror.body" if seed else None,
                expected_hash=content["sha256_hash"],
            )
    return results


def iem(seed):
    history = [
        ("2021-02-23", "2022-01-01", None),
        ("2022-01-01", "2022-06-22", "iem-vvts-2022.body"),
        ("2024-11-18", "2025-09-01", None),
        ("2025-09-01", "2026-09-01", "iem-vvts-202509_202609.csv"),
        ("2026-09-01", "2026-12-08", None),
    ]
    files = []
    for start, end, name in history:
        params = dict(station="VVTS", data=["tmpc", "relh", "sknt", "drct", "alti", "mslp",
                                            "dwpc", "gust", "vsby", "p01i"],
                      tz="Etc/UTC", format="onlycomma", latlon="yes", elev="yes",
                      missing="null", trace="T", report_type=[3, 4])
        target = RAW / "iem" / f"{start}.csv"
        previous = seed / name if seed and name else None
        reused = (previous is not None and previous.exists()) or (
            target.exists() and b",dwpc," not in target.read_bytes().splitlines()[0]
        )
        request_end = end
        if reused:
            params["data"] = params["data"][:6]
            if name == "iem-vvts-2022.body":
                request_end = "2023-01-01"
        for number, date in enumerate((start, request_end), 1):
            params.update(zip((f"year{number}", f"month{number}", f"day{number}"), date.split("-")))
        file = cached(target, IEM, params, previous)
        file.update(start=start, end_exclusive=end)
        files.append(file)
    return files


def cams():
    process = get(ADS_PROCESS)
    write(RAW / "cams" / "process.json", process.content)
    path = Path.home() / ".cdsapirc"
    response = requests.post(ADS_PROCESS + "/execution", json={"inputs": ADS_REQUEST}, timeout=(8, 30))
    attempt = dict(process_http=process.status_code, execution_http=response.status_code,
                   response=response.text[:700], credentials_file_exists=path.is_file(),
                   request=ADS_REQUEST, checked_at=received())
    record(RAW / "cams" / "august-request.json", ADS_REQUEST)
    return attempt


def main(seed):
    timer = perf_counter()
    results = {}
    failures = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {name: pool.submit(func, *args) for name, (func, args) in {
            "openaq": (openaq, (seed,)), "healthyair": (healthyair, (seed,)),
            "iem": (iem, (seed,)), "cams": (cams, ()),
        }.items()}
        for name, job in jobs.items():
            try:
                results[name] = job.result()
                print(name, "verified source response", flush=True)
            except Exception as error:
                failures[name] = str(error)
                print(name, "error", error, flush=True)
    record(LOG / "observation-sources.json",
           dict(results=results, failures=failures, elapsed_s=round(perf_counter()-timer, 2),
                checked_at=received()))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", type=Path, help="Directory containing earlier pilot downloads")
    parser.add_argument("--download-cams", action="store_true", help="Use the configured ADS token")
    args = parser.parse_args()
    if args.download_cams:
        import cdsapi

        credentials = ads_credentials()
        if not credentials:
            parser.error("No ADS token found. Set CDSAPI_KEY in the HCMC-AirBench .env file.")
        target = RAW / "cams" / "2026-08.grib"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file():
            temporary = target.with_suffix(".grib.partial")
            cdsapi.Client(**credentials).retrieve(ADS_DATASET, ADS_REQUEST, str(temporary))
            temporary.replace(target)
    else:
        main(args.reuse)
