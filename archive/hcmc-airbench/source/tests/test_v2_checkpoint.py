"""Run the production v2 paths against captured GRIB and process-level faults."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import mkdtemp
from time import perf_counter, sleep

import requests

from v2 import cams_pilot as cams, checkpoint as cp, noaa_pilot as noaa

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "v2_work" / "raw"
VALID = datetime.fromisoformat("2021-07-15T00:00:00+00:00")
VARIABLES = list(noaa.FIELDS)
POINTS = {"healthyair_1": cams.POINTS["healthyair_1"]}
CRITERIA = cams.schedule_jobs()["gas_fast"][0]
SITE = "healthyair_1"
CLEAN = 0
CAUGHT = 35
KILLED = 86


def event(directory, kind, asset="", nbytes=0):
    with (directory / "events.jsonl").open("ab", buffering=0) as stream:
        stream.write(cp.canonical(dict(kind=kind, asset=asset, bytes=nbytes))+b"\n")


def read_events(directory):
    path = directory / "events.jsonl"
    return [json.loads(line) for line in path.read_bytes().splitlines()] if path.exists() else []


def die():
    os._exit(KILLED)


def worker(source, directory, mode):
    directory.mkdir(parents=True, exist_ok=True)
    real_promote, real_save = cp.promote, cp.save

    def promote(stage, target):
        active = target.name == ("gas.grib" if source == "CAMS" else "pm10.grib2")
        if active and mode == "before_promote":
            die()
        real_promote(stage, target)
        if active and mode == "after_promote":
            die()

    def save(path, value):
        if mode == "after_submit" and path.name == "gas.json" and value.get("state") == "submitted":
            die()
        real_save(path, value)

    cp.promote, cp.save = promote, save
    if source == "CAMS":
        payload = (FIXTURE / "cams" / "gas_fast.grib").read_bytes()
        first = int.from_bytes(payload[8:16], "big")

        class Remote:
            request_id = "fixture-job-1"
            json = {"processID": cams.ADS_DATASET, "status": "successful",
                    "metadata": {"request": {"ids": CRITERIA}},
                    "created": (datetime.now(timezone.utc)+timedelta(seconds=1)).isoformat()}

            def download(self, target):
                body = payload
                if mode == "missing_message":
                    body = payload[:first]
                if mode == "duplicate_message":
                    body = payload + payload[:first]
                if mode == "wrong_variable":
                    body = (FIXTURE / "cams" / "gas_thermo.grib").read_bytes()
                if mode == "hard_stop":
                    body = payload[:first+17]
                if mode == "network_loss":
                    event(directory, "download", "forecast", 0)
                    raise requests.ConnectionError("fixture offline")
                if mode == "slow":
                    sleep(.4)
                with Path(target).open("wb") as stream:
                    stream.write(body)
                    stream.flush()
                    os.fsync(stream.fileno())
                event(directory, "download", "forecast", len(body))
                if mode in {"hard_stop", "full_stage_stop"}:
                    die()

        class Client:
            def get_remote(self, request_id):
                assert request_id == Remote.request_id
                event(directory, "known_job")
                return Remote()

            def submit(self, dataset, criteria):
                assert dataset == cams.ADS_DATASET and criteria == CRITERIA
                event(directory, "submit")
                return Remote()

        if mode == "reconcile":
            cams.reconcile("gas", CRITERIA, Remote.request_id, root=directory, client_factory=Client)
        path, proof = cams.retrieve("gas", CRITERIA, root=directory, client_factory=Client)
        rows = cams.decode(path, POINTS)
        fields = {path.name: proof["sha256"]}
    else:
        p = FIXTURE / "noaa" / "multiple" / "2021071412-012"
        recorded = cp.load(p / "receipt.json")
        by_range = {f"bytes={item['byte_start']}-{item['byte_end']}": key
                    for key, item in recorded["assets"].items()}

        def get(url, headers=None, session=None):
            del session
            reply = requests.Response()
            reply.url = url
            if url.endswith(".idx"):
                item = "index"
                body = (p / "inventory.idx").read_bytes()
                receipt = dict(recorded["index"])
            else:
                item = by_range[headers["Range"]]
                receipt = {k: v for k, v in recorded["assets"][item].items()
                           if k not in {"byte_start", "byte_end", "idx_field", "message_sha256", "decode_seconds"}}
                body = (p / (item+".grib2")).read_bytes()
                if mode == "network_loss" and item == "pm10":
                    event(directory, "download", item, 0)
                    raise requests.ConnectionError("fixture offline")
                if mode == "hard_stop" and item == "pm10":
                    event(directory, "download", item, 1000)
                    die()
                if headers.get("If-Match"):
                    assert headers["If-Match"] == receipt["etag"]
                if mode == "revision" and item == "pm10":
                    receipt.update(etag='"different-object"')
                if mode == "slow":
                    sleep(.12)
            receipt["received_at_utc"] = datetime.now(timezone.utc).isoformat()
            event(directory, "download", item, len(body))
            reply.status_code = receipt["http_status"]
            reply._content = body
            return reply, receipt

        noaa.get = get
        record = noaa.fetch_case("three", VALID, VARIABLES, [SITE], root=directory)
        rows = record["rows"]
        fields = {key: item["message_sha256"] for key, item in record["assets"].items()}
    logical = [{k: v for k, v in row.items() if k not in {"archive_received_at_utc", "grib_file"}}
               for row in rows]
    logical.sort(key=lambda row: (row["variable"], row["init_time_utc"], row["lead_h"], row["station_id"]))
    cp.save(directory / "result.json", dict(logical_sha256=cp.identity(logical),
                                           field_hashes=fields, payload_set_sha256=cp.identity(fields),
                                           rows=len(logical)))


def call(source, directory, mode):
    args = [sys.executable, "-m", "tests.test_v2_checkpoint", "--worker", source, str(directory), mode]
    return subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=90)


def target_file(directory, source):
    return directory / ("gas.grib" if source == "CAMS" else "three/2021071412-012/pm10.grib2")


def run(out, workspace):
    out.mkdir(parents=True, exist_ok=True)
    workspace.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(prefix="validation-", dir=workspace))
    rows, log = [], []
    modes = {
        "CAMS": ["hard_stop", "network_loss", "before_promote", "after_promote", "missing_message",
                 "duplicate_message", "wrong_variable", "missing_complete", "corrupt_complete",
                 "two_workers", "completed_rerun", "full_stage_stop", "after_submit"],
        "NOAA": ["hard_stop", "network_loss", "before_promote", "after_promote", "missing_complete",
                 "corrupt_complete", "two_workers", "completed_rerun", "revision"],
    }
    for source, scenarios in modes.items():
        baseline = work / source / "uninterrupted"
        raw = call(source, baseline, "clean")
        if raw.returncode != CLEAN:
            raise AssertionError(raw.stderr + raw.stdout)
        expected = cp.load(baseline / "result.json")
        baseline_events = [e for e in read_events(baseline) if e["kind"] == "download"]
        bytes_per_asset = {e["asset"]: e["bytes"] for e in baseline_events}
        for mode in scenarios:
            directory = work / source / mode
            errors = 0
            attempts_before = []
            started = perf_counter()
            if mode == "two_workers":
                with ThreadPoolExecutor(2) as pool:
                    outputs = list(pool.map(lambda _: call(source, directory, "slow"), range(2)))
                assert all(item.returncode == CLEAN for item in outputs), [item.stderr for item in outputs]
            else:
                original = mode
                if mode in {"missing_complete", "corrupt_complete", "completed_rerun"}:
                    original = "clean"
                first = call(source, directory, original)
                if mode in {"missing_complete", "corrupt_complete", "completed_rerun"}:
                    assert first.returncode == CLEAN, first.stderr
                    target = target_file(directory, source)
                    if mode == "missing_complete":
                        target.unlink()
                        errors = 1
                    if mode == "corrupt_complete":
                        broken = bytearray(target.read_bytes())
                        broken[35] ^= 128
                        target.write_bytes(broken)
                        errors = 1
                else:
                    code = KILLED if mode in {"hard_stop", "before_promote", "after_promote",
                                              "full_stage_stop", "after_submit"} else CAUGHT
                    assert first.returncode == code, (source, mode, first.stderr)
                    errors = 1
                    if source == "NOAA":
                        case_root = target_file(directory, source).parent
                        assert cp.load(case_root / "case.json")["state"] != "complete"
                        assert cp.load(case_root / "pm25.json")["state"] == "complete"
                        assert not (case_root / "receipt.json").exists()
                attempts_before = read_events(directory)
                started = perf_counter()
                if mode == "after_submit":
                    blocked = call(source, directory, "clean")
                    assert blocked.returncode == CAUGHT and "ambiguous" in blocked.stderr
                    assert read_events(directory) == attempts_before
                    errors += 1
                again = call(source, directory, "reconcile" if mode == "after_submit" else "clean")
                assert again.returncode == CLEAN, (source, mode, again.stderr)
            elapsed = perf_counter()-started
            observed = cp.load(directory / "result.json")
            assert observed == expected, (source, mode, observed, expected)
            all_events = read_events(directory)
            attempts = [e for e in all_events if e["kind"] == "download"]
            from_retry = [e for e in all_events[len(attempts_before):] if e["kind"] == "download"]
            repeat = len(attempts)-len(bytes_per_asset)
            if source == "CAMS":
                assert sum(e["kind"] == "submit" for e in all_events) == 1
            if mode in {"before_promote", "after_promote", "two_workers", "completed_rerun", "full_stage_stop", "after_submit"}:
                assert repeat == 0, (source, mode, attempts)
            if source == "NOAA" and mode != "two_workers":
                assert sum(e["asset"] == "pm25" for e in attempts) == 1, mode
            if mode in {"missing_complete", "corrupt_complete"}:
                assert len(from_retry) == 1, (source, mode, attempts)
            if mode in {"missing_message", "duplicate_message", "wrong_variable", "network_loss", "hard_stop",
                         "missing_complete", "corrupt_complete"}:
                assert repeat == 1, (source, mode, attempts)
            lengths = {asset: [e["bytes"] for e in attempts if e["asset"] == asset] for asset in bytes_per_asset}
            bytes_total = sum(e["bytes"] for e in attempts)
            duplicate_scope = sum(sum(values)-max(values) for values in lengths.values())
            # The wrong-variable fixture is wholly distinct from the requested GRIB.
            duplicate_payload = 0 if mode == "wrong_variable" else duplicate_scope
            rows.append(dict(source=source, scenario=mode, transport="simulated", result="pass",
                             errors_detected=errors, recovered_tasks=int(mode not in {"two_workers", "completed_rerun"}),
                             transfer_attempts=len(attempts), repeated_transfer_attempts=repeat,
                             response_body_bytes=bytes_total, repeated_payload_body_bytes=duplicate_payload,
                             extra_body_bytes_vs_baseline=bytes_total-sum(bytes_per_asset.values()),
                             baseline_response_body_bytes=sum(bytes_per_asset.values()),
                             recovery_or_rerun_wall_seconds=round(elapsed, 3), **{
                                 key: observed[key] for key in ("rows", "logical_sha256", "payload_set_sha256")
                             }))
            log.append(dict(source=source, scenario=mode, events=all_events, output=observed))
            print(f"{source} {mode}: pass", flush=True)
    with (out / "fault_injection_results.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    cp.save(out / "fault_injection_log.json", log)
    checksums = {}
    inputs = [FIXTURE / "cams" / "gas_fast.grib", FIXTURE / "cams" / "gas_thermo.grib",
              *sorted((FIXTURE / "noaa" / "multiple" / "2021071412-012").glob("*"))]
    for path in inputs:
        if path.suffix in {".grib", ".grib2", ".idx", ".json"}:
            checksums[path.relative_to(FIXTURE).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    cp.save(out / "fixture_checksums.json", checksums)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", nargs=3)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "v2_hardening" / "validation")
    parser.add_argument("--workspace", type=Path, default=ROOT / "data" / "v2_hardening" / "test_runs")
    options = parser.parse_args()
    if options.worker:
        source, directory, mode = options.worker
        try:
            worker(source, Path(directory), mode)
        except (cp.CheckpointError, requests.RequestException) as error:
            print(f"{type(error).__name__}: {error}", file=sys.stderr)
            raise SystemExit(CAUGHT) from None
    else:
        run(options.out, options.workspace)


if __name__ == "__main__":
    main()
