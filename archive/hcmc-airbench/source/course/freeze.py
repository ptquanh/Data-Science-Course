"""Freeze a verified course release and export its compact internal review bundle."""
import argparse
import hashlib
import os
from shutil import disk_usage
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path, PurePosixPath
import re
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

from course import docs
from course.release import CORE, DB, RESULT, ROOT, WORK, digest
from v2 import checkpoint as cp

REVIEW = ROOT/"HCMC_AirBench_Course_Release_Review.zip"
CORE_REVIEW = ROOT/"HCMC_AirBench_Final_Project_Review.zip"
CORE_REVIEW_SHA = "8c4cb5a92232f3916a5f3da47a6f48d6b8a043b9e22fc93bed1afe391e99a10d"


def sha(body):
    return hashlib.sha256(body).hexdigest()


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def path_manifest(directory):
    manifest=directory/"provenance/COURSE_RELEASE_MANIFEST.json"
    return {path.relative_to(directory).as_posix():dict(sha256=digest(path),bytes=path.stat().st_size)
            for path in sorted(directory.rglob("*")) if path.is_file() and path!=manifest}


def secure_entries(entries):
    secrets=[]
    env=ROOT/".env"
    if env.is_file():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            key,sep,value=line.strip().partition("=")
            if sep and re.search(r"KEY|TOKEN|SECRET|PASSWORD",key,re.I):
                secrets.extend(val.strip().strip("'").strip('"').encode()
                               for val in value.split(",") if len(val.strip().strip("'").strip('"'))>10)
    for name,body in entries.items():
        components=PurePosixPath(name).parts
        if {"..",".git",".env"} & set(components) or any(secret in body for secret in secrets):
            raise cp.CheckpointError(f"Unexpected credential or path in {name}")


def verify_benchmarks(candidate):
    if digest(CORE_REVIEW)!=CORE_REVIEW_SHA:
        raise cp.CheckpointError("V1.2 review ZIP differs from its frozen checksum")
    matched={}
    with ZipFile(CORE_REVIEW) as contents:
        for path in sorted((candidate/"benchmark").glob("*.csv")):
            names=[member for member in contents.namelist() if PurePosixPath(member).name==path.name]
            sha_value=digest(path)
            if not any(sha(contents.read(member))==sha_value for member in names):
                raise cp.CheckpointError(f"Benchmark artifact differs from frozen V1.2 ZIP: {path.name}")
            matched[path.name]=sha_value
    return matched


def make_review(candidate,document_names,manifest,data):
    items={}
    for name in document_names:
        items[name]=(candidate/"docs"/name).read_bytes()
    for path in sorted((candidate/"preview").glob("*.csv")):
        items["preview/"+path.name]=path.read_bytes()
    for name in ["native_expected_actual_coverage","native_daily_coverage","native_source_manifest",
                 "source_manifest","source_registry","station_registry"]:
        items[name+".csv"]=(candidate/"csv"/(name+".csv")).read_bytes()
    for path in sorted((candidate/"provenance").glob("*")):
        items["provenance/"+path.name]=path.read_bytes()
    for path in sorted(WORK.glob("*.log")):
        content=path.read_text(encoding="utf-8-sig",errors="replace")
        content=re.sub(r"(https?://[^\s\"']+)\?[^\s\"']+",r"\1?[query-redacted]",content)
        items["logs/"+path.name]=content.encode()
    for folder in ["research_reference","research_reference_overlap"]:
        path=WORK/folder/"reference_summary.json"
        if path.is_file():
            items["provenance/"+folder+"_summary.json"]=path.read_bytes()
    evidence=WORK/"checkpoint_tests"/"fault_injection_results.csv"
    if evidence.is_file():
        items["provenance/checkpoint_regression_results.csv"]=evidence.read_bytes()
    with ZipFile(BytesIO(git("archive","--format=zip",manifest["source_commit"]))) as source:
        for name in source.namelist():
            if not name.endswith("/"):
                items["source/"+name]=source.read(name)
    preview_count=sum(name.startswith("preview/") for name in items)
    native_dates=data["native_init_dates"]
    approx=manifest["dataset_payload_bytes"]/1_000_000
    items["REVIEW_MANIFEST.md"]=f"""# Review manifest

| Thành phần | Vị trí hoặc định danh |
| --- | --- |
| Bộ đầy đủ cục bộ | releases/course-2026 |
| SQLite | {DB} |
| Phạm vi init native | {native_dates[0]} đến {native_dates[1]} UTC |
| Kích thước payload trước manifest cuối | {approx:.2f} MB (hệ thập phân) |
| CSV dự kiến và thực có | native_expected_actual_coverage.csv, native_daily_coverage.csv |
| Preview | {preview_count} file gồm preview mọi bảng và hiện vật benchmark |
| Release checksum | provenance/COURSE_RELEASE_MANIFEST.json |
| Source commit | {manifest['source_commit']} |
| Dependency lock | source/requirements-v12.lock.txt |
| V1.2 benchmark | provenance/benchmark_core_sha256.json |
| Quyết định và giới hạn | EXECUTIVE_SUMMARY.md, QUALITY_VALIDATION_REPORT.md, OBSERVATION_LIMITATIONS.md, ROADMAP_AFTER_EXAM.md |

Phạm vi release chỉ gồm ngày đã xác minh trọn lịch NOAA và CAMS liền kề mốc tháng 7. Đọc provenance/release_validation.json để thấy tổng field, số nhãn độc lập và khác biệt do chồng lấp. Gói review có mã, log, preview và checksum. Dataset đầy đủ và raw checkpoint giữ ở máy người dùng. Gói không chứa token ADS hay dữ liệu GRIB bulk. Chưa phát hành công khai.
""".encode()
    secure_entries(items)
    items["SHA256SUMS.txt"]="".join(f"{sha(body)}  {name}\n" for name,body in sorted(items.items())).encode()
    staging=REVIEW.with_suffix(".zip.partial")
    with ZipFile(staging,"w",compression=ZIP_DEFLATED,compresslevel=6) as z:
        for name,body in sorted(items.items()):
            z.writestr(name,body)
    with ZipFile(staging) as z:
        if z.testzip() is not None or len(z.namelist())!=len(items):
            raise cp.CheckpointError("Review ZIP integrity check failed")
        for line in z.read("SHA256SUMS.txt").decode().splitlines():
            checksum,name=line.split("  ",1)
            if sha(z.read(name))!=checksum:
                raise cp.CheckpointError(f"Review member checksum mismatch: {name}")
    return staging


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate",type=Path)
    options=parser.parse_args()
    candidate=options.candidate.resolve()
    if RESULT.exists() or REVIEW.exists():
        raise cp.CheckpointError("The course release or review bundle is already frozen")
    if not candidate.is_relative_to(WORK.resolve()):
        raise cp.CheckpointError("Staging candidate must be within data/course_work")
    data=cp.load(candidate/"provenance/release_validation.json")
    if not data or data["sqlite_integrity"]!="ok":
        raise cp.CheckpointError("Candidate is missing validation")
    git("diff","--quiet","HEAD","--","course","v2/cams_pilot.py")
    source=git("rev-parse","HEAD").decode().strip()
    benchmarks=verify_benchmarks(candidate)
    cp.save(candidate/"provenance"/"benchmark_core_sha256.json",benchmarks)
    resource_path=candidate/"provenance"/"acquisition_resources.json"
    if not resource_path.is_file():
        raw=WORK/"raw"
        inventory={}
        for provider in ("noaa","cams","consulate"):
            total={"files":0,"bytes":0,"grib_files":0,"grib_bytes":0}
            for path in (raw/provider).rglob("*"):
                if path.is_file():
                    amount=path.stat().st_size
                    total["files"]+=1
                    total["bytes"]+=amount
                    if path.suffix in (".grib",".grib2"):
                        total["grib_files"]+=1
                        total["grib_bytes"]+=amount
            inventory[provider]=total
        cp.save(resource_path,dict(local_raw_snapshot=inventory,available_disk_bytes=disk_usage(ROOT).free,
                 logical_cpus=os.cpu_count(),observed_at_utc=datetime.now(timezone.utc).isoformat(),
                 acquisition_logs="Detail by independent monthly process in review logs"))
    scheduler=cp.load(WORK/"scheduler_status.json")
    if scheduler:
        cp.save(candidate/"provenance"/"scheduler_status.json",scheduler)
    document_names=docs.make(candidate)
    files=path_manifest(candidate)
    manifest=dict(version=data["version"],frozen_at_utc=datetime.now(timezone.utc).isoformat(),source_commit=source,core_manifest_sha256=data["source_core_manifest_sha256"],
                  core_review_sha256=CORE_REVIEW_SHA,native_init_dates=data["native_init_dates"],
                  benchmark_file_sha256=benchmarks,dataset_payload_bytes=sum(entry["bytes"] for entry in files.values()),
                  files=files,public_distribution=False)
    cp.save(candidate/"provenance"/"COURSE_RELEASE_MANIFEST.json",manifest)
    staging=make_review(candidate,document_names,manifest,data)
    for name,entry in files.items():
        if digest(candidate/name)!=entry["sha256"]:
            raise cp.CheckpointError(f"Staged dataset checksum changed: {name}")
    candidate.rename(RESULT)
    cp.promote(staging,REVIEW)
    print(dict(path=str(RESULT),size_bytes=sum(item.stat().st_size for item in RESULT.rglob("*") if item.is_file()),
               review=str(REVIEW),review_bytes=REVIEW.stat().st_size,review_sha256=digest(REVIEW),source_commit=source),flush=True)


if __name__=="__main__":
    main()
