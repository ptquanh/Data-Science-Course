"""Bundle the complete, verified Course Release and sanitized provenance."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from globalairbench.live import openaq_key
from globalairbench.release import check_release, sha256

SENSITIVE = {"apikey","xapikey","authorization","cookie","password","accesstoken","secret"}
LOG_FIELDS = {"time","provider","url","params","weight","attempt","status","bytes","outcome","remaining"}
INVENTORY_FIELDS = {"source","station_id","key","sha256","etag","size","source_modified","fetched_at"}


def normalized(name):
    return "".join(ch for ch in name.lower() if ch.isalnum())


def check_log(snapshot):
    key = openaq_key()
    lines = 0
    with gzip.open(snapshot/"collection_requests.jsonl.gz","rt",encoding="utf8") as stream:
        for line in stream:
            row=json.loads(line)
            url=urlsplit(row["url"])
            fields={normalized(name) for name in (row["params"] or {})} | {
                normalized(name) for name,_ in parse_qsl(url.query)
            }
            if set(row)-LOG_FIELDS or fields&SENSITIVE or url.username or url.password or (key and key in line):
                raise ValueError("Request log contains unexpected or sensitive data")
            lines+=1
    inventory=0
    with gzip.open(snapshot/"source_inventory.jsonl.gz","rt",encoding="utf8") as stream:
        for line in stream:
            if set(json.loads(line))-INVENTORY_FIELDS or (key and key in line):
                raise ValueError("Source inventory contains unexpected or sensitive data")
            inventory+=1
    return lines,inventory


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("verification",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    result=check_release(args.snapshot)
    lines,inventory=check_log(args.snapshot)
    paths=[p for p in args.snapshot.rglob("*") if p.is_file()]
    evidence=("feature_verification.json","edition_comparison.json","s3_parquet_samples.csv",
              "s3_api_conflicts.csv","s3_api_overlap_by_station.csv","invalid_records_summary.csv",
              "invalid_records_by_station_sensor_month.csv","rolling_verification.json")
    entries = {f"dataset/{p.relative_to(args.snapshot).as_posix()}":p for p in sorted(paths)}
    entries.update({f"verification/{p}":args.verification/p for p in evidence})
    entries.update({f"dataset/{p}":Path("docs")/p for p in
                    ("DATA_DICTIONARY.md","ATTRIBUTION.md","KNOWN_LIMITATIONS.md")})
    instructions = """# Verify the complete course snapshot

Enter the dataset directory. SHA256SUMS covers every snapshot file. The package
checksum index covers dataset files, this guide and the extra validation evidence.

Run global_air_quality_hourly.sql from that directory in DuckDB. Check
COUNT(*), COUNT(DISTINCT (station_id, datetime_utc)), COUNT(pm25), and
COUNT(*) FILTER (WHERE pm25_valid IS DISTINCT FROM (pm25 IS NOT NULL)).
Use splits.json for half-open UTC boundaries and station_eligibility_by_horizon.csv
for station-specific origin–target counts. See DATA_DICTIONARY.md for feature timing.

Use verification/s3_parquet_samples.csv to look up sampled station-hour values.
source_inventory.jsonl.gz contains original object keys/checksums and sensor cache
references. collection_requests.jsonl.gz contains sanitized HTTP request records.
"""
    with ZipFile(args.output,"w",compression=ZIP_DEFLATED,compresslevel=6) as archive:
        for name,path in entries.items():
            mode=ZIP_STORED if path.suffix in {".parquet",".gz"} else ZIP_DEFLATED
            archive.write(path,name,compress_type=mode)
        archive.writestr("START_HERE.md",instructions)
        checksums={name:sha256(path) for name,path in entries.items()}
        checksums["START_HERE.md"]=hashlib.sha256(instructions.encode()).hexdigest()
        archive.writestr("PACKAGE_SHA256SUMS","".join(f"{sha}  {name}\n" for name,sha in checksums.items()))
    with ZipFile(args.output) as archive:
        assert archive.testzip() is None
        sums=archive.read("dataset/SHA256SUMS").decode("utf8").splitlines()
        for line in sums:
            expected,name=line.split("  ",1)
            assert checksums[f"dataset/{name}"]==expected,name
        for name,expected in checksums.items():
            with archive.open(name) as stream:
                assert hashlib.file_digest(stream,"sha256").hexdigest()==expected,name
        count=len(archive.namelist())
    print(json.dumps(dict(**result,verified_inside_zip=len(sums),verified_package_members=len(checksums),
                          entries=count,sanitized_request_rows=lines,sanitized_source_records=inventory,
                          bytes=args.output.stat().st_size,sha256=sha256(args.output))),flush=True)


if __name__=="__main__":
    main()
