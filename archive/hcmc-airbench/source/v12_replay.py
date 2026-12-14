"""Export the source bundle and replay V1.2 against immutable local input artifacts."""

from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

import nbformat
import numpy as np
import pandas as pd

from v1_common import json_file, sha256
from v11_experiments import TRAIN_ARCHIVES
from v12_release import RELEASE, ROOT, V10, V10_REVIEW, V11, WORK, inputs, read_csv

BUNDLE = WORK / "hcmc_airbench_v12_source.bundle"
SCRIPTS = ("v12_release.py", "v12_benchmark.py", "v12_dashboard.py", "v12_notebook.py")


def git(cwd, *args):
    return subprocess.check_output(["git", "-C", str(cwd), *args], text=True).strip()


def source_bundle():
    allow = [*ROOT.glob("*.py"), *ROOT.glob("*.ps1"), *ROOT.glob("*.mjs"),
             *ROOT.glob("*.template.html"), *ROOT.glob("requirements*.txt")]
    allow.extend(ROOT / name for name in (".gitignore", "README.md", "CHANGELOG.md", "benchmark_protocol.json",
                                          "prospective_protocol.json", "v11_protocol.json"))
    for path, pattern in (("docs", "*.md"), ("paper", "*.md"), ("reports", "assemble_v11*.py"), ("sql", "*.sql")):
        allow.extend((ROOT / path).rglob(pattern))
    WORK.mkdir(parents=True, exist_ok=True)
    staging_parent = ROOT / ".deps"
    staging_parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="v12-source-", dir=staging_parent) as directory:
        staging = Path(directory)
        git(staging, "init", "-q", "-b", "main")
        git(staging, "config", "core.autocrlf", "false")
        checksums = {}
        for file in sorted(set(allow)):
            rel = file.relative_to(ROOT)
            dest = staging / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, dest)
            checksums[rel.as_posix()] = sha256(dest)
        git(staging, "add", "--all")
        git(staging, "-c", "user.name=HCMC-AirBench Release", "-c", "user.email=release@airbench.invalid",
            "-c", "commit.gpgSign=false", "commit", "-qm", "HCMC-AirBench V1.2 release source")
        commit = git(staging, "rev-parse", "HEAD")
        assert set(git(staging, "ls-files").splitlines()) == set(checksums)
        git(staging, "bundle", "create", str(BUNDLE), "--all")
        git(staging, "bundle", "verify", str(BUNDLE))
    checkout = staging_parent / f"v12-replay-{commit[:12]}"
    git(staging_parent, "-c", "core.autocrlf=false", "clone", "-q", str(BUNDLE), str(checkout))
    assert git(checkout, "rev-parse", "HEAD") == commit
    assert all(sha256(checkout / name) == value for name, value in checksums.items())
    assert not (checkout / ".env").exists()
    json_file(WORK / "source_revision.json", dict(source_commit=commit, files=checksums,
              bundle_sha256=sha256(BUNDLE), dependencies_sha256=sha256(ROOT / "requirements-v12.lock.txt")))
    return checkout, commit


def local_inputs(checkout):
    frozen = ROOT / "releases" / "v0.1" / "data"
    sources = [V10_REVIEW, V11, V10 / "release_manifest.json"]
    sources.extend(V10 / name for name in inputs()["v1.0"])
    sources.extend(frozen / f"{name}.csv" for name in TRAIN_ARCHIVES)
    for file in sources:
        target = checkout / file.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        os.link(file, target)
    return len(sources)


def benchmark_compare(clean):
    artifacts = ("benchmark_predictions.csv", "benchmark_results.csv",
                 "benchmark_paired_ci.csv", "rf_time_only_splits.csv")
    for name in artifacts:
        base, replay = (read_csv(directory / name) for directory in (WORK, clean))
        pd.testing.assert_frame_equal(base, replay, check_exact=False, rtol=2e-9, atol=2e-9)
    return list(artifacts)


def check_sql(root):
    folder = root / RELEASE.relative_to(ROOT)
    db = folder / "hcmc_airbench_v1_2.sqlite"
    queries = (root / "sql" / "v12_examples.sql").read_text(encoding="utf-8").split(";")
    report = read_csv(root / WORK.relative_to(ROOT) / "cams_noaa_metrics.csv")
    sensitivity = read_csv(root / WORK.relative_to(ROOT) / "healthyair_sensitivity.csv")
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
        executed = [conn.execute(sql).fetchall() for sql in queries if sql.strip()]
        assert len(executed) == 6 and all(executed)
        for cohort, lead, n, noaa, cams in executed[1]:
            for source, value in (("NOAA", noaa), ("CAMS", cams)):
                result = report.loc[report.cohort.eq(cohort.lower() + ("_all" if cohort == "CMT8" else ""))
                                    & report.dimension.eq("lead") & report.group.eq(str(lead)) & report.source.eq(source)]
                assert len(result) == 1 and int(result.iloc[0].paired_rows) == n
                np.testing.assert_allclose(result.iloc[0].mae, value, rtol=1e-9)
        threshold = next(row for row in executed[2] if row[0] == "both <=500")
        for source, index in (("NOAA", 2), ("CAMS", 3)):
            result = sensitivity[(sensitivity.source == source) & (sensitivity.criterion == "both_at_most_500")].iloc[0]
            assert result.n == threshold[1]
            np.testing.assert_allclose(result.mae, threshold[index], rtol=1e-9)
        wide = pd.read_sql_query("SELECT * FROM paired_model_comparison", conn)
        long = pd.read_sql_query("SELECT * FROM forecast_verification", conn)
    for name, frame in (("paired_model_comparison", wide), ("forecast_verification", long)):
        parquet = pd.read_parquet(folder / "parquet" / f"{name}.parquet")
        assert len(frame) == len(parquet)
        for col in frame:
            series = parquet[col]
            assert frame[col].isna().tolist() == series.isna().tolist(), (name, col)
            existing = series.notna()
            values = series.loc[existing]
            if isinstance(values.dtype, pd.DatetimeTZDtype):
                values = values.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            np.testing.assert_array_equal(frame.loc[existing, col].to_numpy(), values.to_numpy())
    return len(executed)


def main():
    checkout, commit = source_bundle()
    linked = local_inputs(checkout)
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True, cwd=checkout)
    for script in SCRIPTS:
        subprocess.run([sys.executable, "-B", str(checkout / script)], check=True, cwd=checkout)
    clean_release = checkout / RELEASE.relative_to(ROOT)
    clean_work = checkout / WORK.relative_to(ROOT)
    manifest = json.loads((clean_release / "release_manifest.json").read_text(encoding="utf-8"))
    expected = json.loads((RELEASE / "release_manifest.json").read_text(encoding="utf-8"))
    assert manifest["inputs"] == expected["inputs"] and manifest["rows"] == expected["rows"]
    for name, digest in manifest["file_sha256"].items():
        assert sha256(RELEASE / name) == sha256(clean_release / name) == digest, name
    measured = benchmark_compare(clean_work)
    independent = check_sql(checkout)
    notebook = nbformat.read(clean_release / "SCIENTIFIC_VALIDATION_V1_2.ipynb", as_version=4)
    ran = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert all(cell.execution_count and not any(out.output_type == "error" for out in cell.outputs) for cell in ran)
    report = dict(source_commit=commit, python=f"Python {sys.version.split()[0]}", steps=list(SCRIPTS),
                  input_artifact_hardlinks=linked, exact_release_artifacts=len(manifest["file_sha256"]),
                  equivalent_benchmark_csvs=measured, benchmark_numeric_tolerance=2e-9, notebook_code_cells=len(ran),
                  independent_sql_queries=independent, sqlite_long_wide_numeric_and_timestamp_roundtrip=True,
                  sqlite_integrity_and_foreign_keys=True, network_collection_required=False)
    json_file(WORK / "clean_replay.json", report)
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
