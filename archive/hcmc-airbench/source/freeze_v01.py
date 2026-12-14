"""Preserve the original build and verify its byte checksums on every replay."""

import json
import shutil
from datetime import datetime, timezone
from time import perf_counter

import pandas as pd

from v1_common import ROOT, SNAPSHOT, json_file, sha256


def main():
    start = perf_counter()
    manifest = SNAPSHOT / "snapshot.json"
    original = ROOT / "data" / "processed"
    if manifest.exists():
        snapshot = json.loads(manifest.read_text(encoding="utf-8"))
        for name, digest in snapshot["files"].items():
            assert sha256(SNAPSHOT / name) == digest, name
        print(f"v0.1 verified in {perf_counter()-start:.1f}s")
        return
    files = {}
    schema = {}
    folders = {"data": list(original.glob("*")), "logs": list((ROOT / "logs").glob("*.json")),
               "pipeline": [ROOT / name for name in (
                   "sources.py", "noaa.py", "build.py", "validate.py", "render_dashboard.py",
                   "dashboard.template.html", "dashboard.html", "requirements.txt", "README.md",
               )]}
    for folder, paths in folders.items():
        for source in sorted(paths):
            if not source.is_file():
                continue
            destination = SNAPSHOT / folder / source.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            files[destination.relative_to(SNAPSHOT).as_posix()] = sha256(destination)
            assert sha256(source) == files[destination.relative_to(SNAPSHOT).as_posix()]
            if folder == "data" and source.suffix == ".csv":
                frame = pd.read_csv(destination, low_memory=False)
                schema[source.stem] = {"rows": len(frame), "fields": [
                    {"name": name, "csv_inferred_dtype": str(frame[name].dtype)} for name in frame
                ]}
    json_file(SNAPSHOT / "schema.json", schema)
    files["schema.json"] = sha256(SNAPSHOT / "schema.json")
    json_file(manifest, dict(version="v0.1", created_utc=datetime.now(timezone.utc).isoformat(),
                             original_raw="../..//data/raw", original_noaa_cache="../../data/cache/noaa-v1",
                             pilot="../../logs/noaa-august.json", files=files,
                             elapsed_s=round(perf_counter()-start, 2)))
    print(f"Frozen v0.1 with {len(files)} verified files in {perf_counter()-start:.1f}s")


if __name__ == "__main__":
    main()
