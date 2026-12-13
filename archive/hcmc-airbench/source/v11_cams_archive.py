"""Download the CAMS archive on the NOAA overlap and preserve ADS job checkpoints."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path

from cams_config import ads_credentials
from sources import ADS_DATASET, ADS_REQUEST
from v1_common import ROOT, json_file, sha256

OUTPUT = ROOT / "data" / "v11_work" / "cams"
ARCHIVE = OUTPUT / "archive"
PILOT = ("2026-07-29", "2026-08-31")
REQUESTS = (
    ("2025-08-29", "2026-02-28"),
    ("2026-03-01", "2026-07-28"),
    ("2026-09-01", "2026-12-04"),
    ("2025-02-09", "2025-08-28"),
    ("2021-02-20", "2021-12-31"),
    ("2022-01-01", "2022-06-21"),
)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def path_for(start, stop):
    if (start, stop) == PILOT:
        return OUTPUT / "august_2026.grib"
    return ARCHIVE / f"{start}_{stop}.grib"


def download(start, stop, credentials, retry_failed):
    from ecmwf.datastores import Client

    path = path_for(start, stop)
    manifest = path.with_suffix(".json")
    request = dict(ADS_REQUEST, date=f"{start}/{stop}")
    job = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {"request": request}
    assert job["request"] == request, manifest.name
    if path.exists():
        if "sha256" in job:
            assert job["sha256"] == sha256(path), path.name
        else:
            job.update(sha256=sha256(path), size_bytes=path.stat().st_size, local_status="complete")
            json_file(manifest, job)
        return job
    if job.get("remote_status") in {"failed", "rejected", "dismissed", "deleted"}:
        if not retry_failed:
            raise RuntimeError(f"{path.name} has a terminal ADS job. Inspect {manifest.name}.")
        previous = job.get("previous_requests", []) + [job["request_id"]]
        job = {"request": request, "previous_requests": previous}
    client = Client(**credentials, cleanup=False, progress=False, sleep_max=30, maximum_tries=8)
    if job.get("request_id"):
        remote = client.get_remote(job["request_id"])
        print(f"Resuming {start} to {stop}: {job['request_id']}", flush=True)
    else:
        remote = client.submit(ADS_DATASET, request)
        job.update(request_id=remote.request_id, submitted_at_utc=now(), local_status="submitted")
        json_file(manifest, job)
        print(f"Submitted {start} to {stop}: {remote.request_id}", flush=True)
    partial = path.with_suffix(".grib.partial")
    try:
        remote.download(str(partial))
        with partial.open("rb") as stream:
            assert stream.read(4) == b"GRIB"
            stream.seek(-4, 2)
            assert stream.read() == b"7777"
        partial.replace(path)
    except Exception:
        try:
            job.update(remote_status=remote.status, local_status="incomplete", last_checked_at_utc=now())
            json_file(manifest, job)
        except Exception:
            pass  # Preserve the original failure and the locally saved request ID.
        raise
    job.update(remote_status="successful", local_status="complete", downloaded_at_utc=now(),
               size_bytes=path.stat().st_size, sha256=sha256(path))
    json_file(manifest, job)
    print(f"Downloaded {start} to {stop}: {job['size_bytes']:,} bytes", flush=True)
    return job


def days(start, stop):
    current, end = date.fromisoformat(start), date.fromisoformat(stop)
    while current <= end:
        yield current
        current += timedelta(days=1)


def fetch(workers, retry_failed):
    credentials = ads_credentials()
    if credentials is None:
        raise SystemExit("Set the ADS token in the project's ignored .env first.")
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        windows = (PILOT, *REQUESTS)
        futures = [pool.submit(download, *window, credentials, retry_failed) for window in windows]
        failures = []
        for window, future in zip(windows, futures):
            try:
                future.result()
            except Exception as error:
                failures.append(window)
                print(f"ADS chunk {window}: {type(error).__name__}: {error}", flush=True)
    if failures:
        raise SystemExit(f"{len(failures)} ADS chunks are incomplete. Check their saved jobs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    parser.add_argument("--retry-failed", action="store_true",
                        help="Resubmit an explicitly failed or rejected ADS job")
    args = parser.parse_args()
    fetch(args.workers, args.retry_failed)
