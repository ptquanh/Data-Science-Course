"""Assemble and check the internal Course Analysis review package."""
import hashlib
import json
from pathlib import PurePosixPath
import re
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

import nbformat

from analysis_course.common import OUT, ROOT, sha

ZIP = ROOT/"HCMC_AirBench_Course_Analysis_Review.zip"
REPORTS = ("EXECUTIVE_SUMMARY.md","EDA_REPORT.md","SCIENTIFIC_VALIDATION_REPORT.md",
           "ML_NATIVE_BENCHMARK_REPORT.md","FINAL_PROJECT_REPORT.md","SYSTEM_DEMONSTRATION_GUIDE.md")
ROOT_ARTIFACTS = ("dashboard.html","benchmark_native_results.csv","benchmark_native_predictions.csv")


def secret_candidates():
    settings=ROOT/".env"
    if not settings.is_file():
        return []
    values=[]
    for line in settings.read_text(encoding="utf-8-sig").splitlines():
        name,sep,raw=line.strip().partition("=")
        if sep and re.search("KEY|TOKEN|PASSWORD|SECRET",name,re.I):
            for part in raw.split(","):
                value=part.strip().strip('"').strip("'")
                if len(value)>=12:
                    values.append(value.encode())
    return values


def main():
    a=json.loads((OUT/"independent_validation.json").read_bytes())
    b=json.loads((OUT/"dashboard_smoke.json").read_bytes())
    assert b["blockedNetwork"] and not b["errors"]
    entries={name:OUT/name for name in REPORTS+ROOT_ARTIFACTS}
    entries["sql/COURSE_EXAMPLES.sql"]=OUT/"sql/COURSE_EXAMPLES.sql"
    sql=ROOT/"analysis_course/examples.sql"
    entries["sql/COURSE_EXAMPLES.sql"].parent.mkdir(parents=True,exist_ok=True)
    entries["sql/COURSE_EXAMPLES.sql"].write_bytes(sql.read_bytes())
    for path in sorted((OUT/"figures").glob("*.png")):
        entries["figures/"+path.name]=path
    figures=sum(name.startswith("figures/") for name in entries)
    assert figures==6
    for name in ("Course_EDA.ipynb","Native_Benchmark.ipynb"):
        path=OUT/"notebooks"/name
        document=nbformat.read(path,as_version=4)
        assert all(c.execution_count and not any(o.output_type=="error" for o in c.outputs)
                   for c in document.cells if c.cell_type=="code")
        entries["notebooks/"+name]=path
    for pattern in ("eda_*.csv","benchmark_native_*ci.csv","benchmark_native_support.csv","*_audit.json",
                    "independent_validation.json","checkpoint_evidence.csv","dashboard_smoke.json",
                    "dashboard_preview.png","*_execution.log"):
        for path in sorted(OUT.glob(pattern)):
            entries["evidence/"+path.name]=path
    for path in sorted((ROOT/"analysis_course").iterdir()):
        if path.suffix in (".py",".mjs",".html",".sql"):
            entries["source/analysis_course/"+path.name]=path
    for name in ("benchmark_protocol.json","requirements-v12.lock.txt","dashboard_v12.template.html"):
        entries["source/"+name]=ROOT/name
    revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    benchmark=a["benchmark"]
    docs=f"""# Review manifest

| Thành phần | Phạm vi |
| --- | --- |
| Dataset đầu vào | releases/course-2026 đọc-only |
| Commit release | {a['frozen']['source_commit']} |
| SHA-256 manifest đầu vào | {a['frozen']['release_manifest_sha256']} |
| Tệp đầu vào đã xác minh | {a['frozen']['frozen_files_verified']} |
| Commit lớp phân tích | {revision} |
| Prediction-level | {benchmark['prediction_rows']:,} dòng hồi cứu có fold và cutoff |
| Truy vấn SQL đã chạy | {a['sql']['statements_verified']} |
| Dashboard | Chrome headless cục bộ, HTTP/HTTPS bị chặn trên trang, đã thử lọc và truy vết |
| Notebook | Hai notebook có output chạy thật |
| Biểu đồ | {figures} hình từ dataset và kết quả đã kiểm chứng |
| Cấu hình | source/requirements-v12.lock.txt và source/benchmark_protocol.json |

Mỗi mục trong SHA256SUMS.txt có SHA-256 của một thành phần trong ZIP. Dataset đầy đủ giữ tại máy người dùng. V1.2 và Course Release giữ checksum gốc. Gói này có benchmark tóm tắt, prediction-level, biểu đồ, dashboard offline, notebook, SQL và mã. Việc kiểm chứng kiến trúc dùng bằng chứng regression lưu từ release. Gói phân tích không phát hành công khai.
"""
    manifest=OUT/"REVIEW_MANIFEST.md"
    manifest.write_text(docs,encoding="utf-8")
    entries[manifest.name]=manifest
    secrets=secret_candidates()
    sums=[]
    for name,path in sorted(entries.items()):
        assert path.is_file(),name
        assert not ({"..",".env",".git"} & set(PurePosixPath(name).parts)),name
        if secrets:
            data=path.read_bytes()
            if any(value in data for value in secrets):
                raise ValueError(f"Unexpected credential in archive member {name}")
        sums.append(f"{sha(path)}  {name}\n")
    staging=ZIP.with_suffix(".zip.partial")
    with ZipFile(staging,"w",ZIP_DEFLATED,compresslevel=6) as z:
        for name,path in sorted(entries.items()):
            z.write(path,name)
        z.writestr("SHA256SUMS.txt","".join(sums))
    with ZipFile(staging) as z:
        assert z.testzip() is None
        assert set(z.namelist())==set(entries)|{"SHA256SUMS.txt"}
        for line in z.read("SHA256SUMS.txt").decode().splitlines():
            checksum,path=line.split("  ",1)
            with z.open(path) as handle:
                assert hashlib.file_digest(handle,"sha256").hexdigest()==checksum,path
    staging.replace(ZIP)
    print(dict(review_files=len(entries)+1,bytes=ZIP.stat().st_size,sha256=sha(ZIP),path=str(ZIP)))


if __name__=="__main__":
    main()
