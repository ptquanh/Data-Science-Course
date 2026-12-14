"""Compare the completed CAMS artifacts with a clean source checkout replay."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess

import pandas as pd

from v1_common import ROOT, json_file, sha256
from v11_cams_archive import OUTPUT, PILOT, REQUESTS, path_for
from v11_cams_verify import RESULTS

EXACT_CSVS = (
    "cams_noaa_verification.csv", "cams_noaa_metrics.csv", "cams_noaa_paired_ci.csv",
    "healthyair_sensitivity.csv", "cams_source_manifest.csv", "cams_benchmark_splits.csv",
)
NUMERIC_CSVS = ("cams_benchmark_predictions.csv", "cams_benchmark_results.csv", "cams_benchmark_paired_ci.csv")
PARQUETS = ("cams_forecasts.parquet", "cams_noaa_verification.parquet")


def read_json(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def verify_sqlite(file, forecast_rows, audit):
    with closing(sqlite3.connect(file)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert conn.execute("SELECT COUNT(*), COUNT(cams_available_at_utc) FROM air_forecasts_cams").fetchone() == (
            forecast_rows, 0,
        )
        totals = conn.execute(
            "SELECT COUNT(*), SUM(paired_label), COUNT(cams_available_at_utc), "
            "COUNT(cams_pm25_ug_m3), COUNT(pm25_observed) FROM forecast_verification_cams_noaa"
        ).fetchone()
        assert totals == (audit["noaa_compatible_rows"], audit["paired_rows"], 0,
                          audit["noaa_compatible_rows"], audit["paired_rows"])


def main():
    revision = read_json(RESULTS / "source_revision.json")
    clean = Path(revision["clean_checkout"])
    source_commit = revision["source_commit"]
    actual_commit = subprocess.check_output(["git", "-C", str(clean), "rev-parse", "HEAD"], text=True).strip()
    assert actual_commit == source_commit
    assert not (clean / ".env").exists()
    assert all(sha256(clean / name) == digest for name, digest in revision["source_files"].items())
    clean_output = clean / OUTPUT.relative_to(ROOT)
    clean_results = clean / RESULTS.relative_to(ROOT)
    archive_manifest = pd.read_csv(RESULTS / "cams_source_manifest.csv").set_index("file")
    for start, stop in (*REQUESTS, PILOT):
        file = path_for(start, stop)
        manifest = read_json(file.with_suffix(".json"))
        assert sha256(file) == sha256(clean_output / file.relative_to(OUTPUT)) == archive_manifest.loc[file.name, "sha256"]
        assert archive_manifest.loc[file.name, "sha256"] == manifest["sha256"]

    audit = read_json(RESULTS / "verification_audit.json")
    assert read_json(clean_results / "verification_audit.json") == audit
    assert audit["chunks_verified"] == audit["chunks_planned"] == len(archive_manifest)
    assert audit["cams_messages"] == audit["expected_messages"]
    assert all(sha256(RESULTS / name) == sha256(clean_results / name) for name in EXACT_CSVS)
    for name in NUMERIC_CSVS:
        pd.testing.assert_frame_equal(
            pd.read_csv(RESULTS / name, float_precision="round_trip"),
            pd.read_csv(clean_results / name, float_precision="round_trip"),
            check_exact=False, rtol=1e-9, atol=1e-9,
        )
    for name in PARQUETS:
        pd.testing.assert_frame_equal(pd.read_parquet(RESULTS / name), pd.read_parquet(clean_results / name),
                                      check_exact=True)
    count = int(archive_manifest.station_rows.sum())
    for result in (RESULTS, clean_results):
        verify_sqlite(result / "cams_verification.sqlite", count, audit)
    ml = [read_json(result / "cams_benchmark_audit.json") for result in (RESULTS, clean_results)]
    for report in ml:
        report.pop("elapsed_s")
    assert ml[0] == ml[1]
    report = dict(source_commit=source_commit, verified_grib_files=len(archive_manifest),
                  verified_source_files=len(revision["source_files"]), exact_csvs=list(EXACT_CSVS),
                  replayed_numeric_csvs=list(NUMERIC_CSVS), numeric_atol_rtol=1e-9,
                  replayed_parquet=list(PARQUETS), forecast_verification_sqlite_integrity="ok",
                  unavailable_at_fields_verified_null=True, verification_audit=audit, independent_benchmark=ml[1])
    json_file(RESULTS / "cams_clean_replay.json", report)
    print(f"Verified checkout {source_commit}, {len(archive_manifest)} GRIB and {len(EXACT_CSVS + NUMERIC_CSVS)} CSV.")


if __name__ == "__main__":
    main()
