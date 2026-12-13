"""Publish the V1.1 review with the retrospective CAMS evaluation."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import sys
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from v1_common import json_file, sha256
from v11_cams_archive import PILOT, path_for
from v11_cams_verify import RESULTS

BASE = ROOT / "reports" / "review_v1_1"
BASE_MANIFEST_SHA = "d07cd7cd58c21557693276d479897f449c8b4612dec609c7ced50b7d5f9ad48d"
FOLDER = ROOT / "reports" / "review_v1_1_cams"
ARCHIVE = ROOT / "HCMC_AirBench_Review_V1_1.zip"


def read_json(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def write(name, text):
    (FOLDER / name).write_text(text.strip()+"\n", encoding="utf-8")


def append(name, heading, text):
    original = (FOLDER / name).read_text(encoding="utf-8").rstrip()
    write(name, f"{original}\n\n## {heading}\n\n{text.strip()}")


def copy_base():
    manifest = BASE / "REVIEW_MANIFEST.md"
    assert sha256(manifest) == BASE_MANIFEST_SHA
    entries = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.startswith("- "):
            continue
        digest, name = line[2:].split("  ", maxsplit=1)
        path = PurePosixPath(name)
        assert path.parts and not path.is_absolute() and ".." not in path.parts and "\\" not in name
        assert sha256(BASE.joinpath(*path.parts)) == digest
        entries.append(path)
    FOLDER.mkdir(parents=True, exist_ok=True)
    for path in entries:
        target = FOLDER.joinpath(*path.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BASE.joinpath(*path.parts), target)


def summaries(raw, ci, ml, ml_ci):
    lines = ["| Kỳ | Cặp có nhãn | Giờ UTC | MAE NOAA | MAE CAMS | CI 95% chênh CAMS − NOAA |",
             "|---|---:|---:|---:|---:|---:|"]
    labels = {"august_pilot": "Pilot 08/2026", "cmt8_core": "CMT8 năm chính",
              "cmt8_all": "CMT8 toàn kỳ", "healthyair": "HealthyAir"}
    for cohort, label in labels.items():
        row = raw[(raw.cohort == cohort) & raw.dimension.eq("all")].set_index("source")
        control, test = row.loc["NOAA"], row.loc["CAMS"]
        delta = ci[(ci.cohort == cohort) & ci.lead.eq("all") & ci.block_days.eq(7)].iloc[0]
        lines.append(f"| {label} | {int(test.paired_rows):,} | {int(test.target_hours):,} | "
                     f"{control.mae:.3f} | {test.mae:.3f} | [{delta.ci_low:.3f}; {delta.ci_high:.3f}] |")
    table = "\n".join(lines)
    scores = ml.loc[ml.lead_time_hours.eq("all") & ml.assumed_delay_h.eq(3)]
    fixed = scores.loc[scores.fold.eq("retrospective_test")].set_index("model")
    rolling = scores.loc[scores.fold.eq("pooled")].set_index("model")
    effects = ml_ci[(ml_ci.assumed_delay_h == 3) & ml_ci.lead_time_hours.eq("all")
                    & ml_ci.block_days.eq(7) & ml_ci.fold.eq("retrospective_test")]
    lines = ["| Phương pháp | MAE fixed test | MAE rolling-origin |", "|---|---:|---:|"]
    for name in ("B0", "B2", "B_CAMS", "M2_pair", "M4", "E4_pair", "E5"):
        lines.append(f"| {name} | {fixed.loc[name,'mae']:.3f} | {rolling.loc[name,'mae']:.3f} |")
    breakdown = "\n".join(lines)
    rf = effects[effects.candidate.eq("M4") & effects.reference.eq("M2_pair")].iloc[0]
    ridge = effects[effects.candidate.eq("E5") & effects.reference.eq("E4_pair")].iloc[0]
    return table, breakdown, fixed, rf, ridge


def write_reports():
    audit = read_json(RESULTS / "verification_audit.json")
    benchmark = read_json(RESULTS / "cams_benchmark_audit.json")
    replay = read_json(RESULTS / "cams_clean_replay.json")
    scheduler = read_json(RESULTS / "scheduler_status.json")
    manifest = pd.read_csv(RESULTS / "cams_source_manifest.csv").set_index("file")
    pilot_fields = manifest.loc[path_for(*PILOT).name, "decoded_messages"]
    raw, ci, ml, ml_ci = (pd.read_csv(RESULTS / name) for name in (
        "cams_noaa_metrics.csv", "cams_noaa_paired_ci.csv", "cams_benchmark_results.csv", "cams_benchmark_paired_ci.csv"))
    table, models, fixed, rf, ridge = summaries(raw, ci, ml, ml_ci)
    assert audit["chunks_verified"] == audit["chunks_planned"]
    write("EXECUTIVE_SUMMARY.md", f"""
# HCMC-AirBench V1.1 · Bổ sung CAMS

Đã tải {audit['chunks_verified']}/{audit['chunks_planned']} lô và giải mã {audit['cams_messages']:,}/{audit['expected_messages']:,} bản tin dự kiến. Có {audit['paired_rows']:,} dòng ghép được cả CAMS, NOAA và nhãn.

{table}

Trên {int(fixed.loc['M4','target_hours'])} giờ đích chung của fixed test 3 giờ, M4 thêm CAMS vào Random Forest có MAE **{fixed.loc['M4','mae']:.3f}** µg/m³. M2_pair dùng cùng hàng huấn luyện và có MAE **{fixed.loc['M2_pair','mae']:.3f}**. Chênh MAE M4 − M2_pair là {rf.effect:+.3f}, CI 95% [{rf.ci_low:.3f}, {rf.ci_high:.3f}]. E5 thêm CAMS vào Ridge, chênh MAE {ridge.effect:+.3f}, CI [{ridge.ci_low:.3f}, {ridge.ci_high:.3f}].

Benchmark V1.1 gốc có 363 giờ đích chung ở độ trễ giả định 3 giờ. MAE của full RF, Seasonal Naive và RF chỉ dùng thời gian cùng lịch sử lần lượt là 8.22, 9.55 và 7.45 µg/m³. Tập ghép cho ablation CAMS ở trên có hỗ trợ riêng. Audit phần CAMS kiểm tra thêm {benchmark['prediction_rows']:,} dòng dự báo.

Scheduler tiến cứu ở trạng thái **{scheduler['state']}** theo yêu cầu tạm ngưng. Đề cương dành 72 giờ warm-up từ 13/12/2026 00:00 UTC, với giờ đích đầu tiên ngày 16/12/2026 00:00 UTC nếu có đủ bằng chứng triển khai. Các chỉ số CAMS thuộc đánh giá hồi cứu. [CAMS](CAMS_STATUS.md) · [ML](ML_ADDITIONAL_EXPERIMENTS.md) · [Tiến cứu](PROSPECTIVE_READINESS_REPORT.md) · [Audit](REPRODUCIBILITY_AUDIT.md) · [Bản thảo](DATA_DESCRIPTOR_DRAFT.md)
""")
    write("CAMS_STATUS.md", f"""
# CAMS ADS · Hoàn tất tải và kiểm chứng hồi cứu

ADS xác thực token và hoàn tất pilot 08/2026 với {pilot_fields} trường PM₂.₅. Archive mở rộng dùng hai init 00/12 UTC và năm hạn 12, 24, 36, 48, 72 giờ. Init của CMT8 nằm trong 09/02/2025–04/12/2026 và HealthyAir trong 20/02/2021–21/06/2022. Các mốc truy xuất được lùi đủ để bao phủ hạn 72 giờ. [Tài liệu CAMS](https://confluence.ecmwf.int/pages/viewpage.action?pageId=216491537)

ecCodes xác minh PM₂.₅ bề mặt, paramId 210073, đơn vị, giờ khởi tạo và giờ đích. Mỗi bản tin có hash, offset và kích thước. Ghép theo trạm, init, valid, lead với ràng buộc một-một. Dòng thiếu nhãn vẫn có trong bảng ghép. Thời điểm mô hình phát hành vẫn chưa được xác minh từ archive.

{table}

MAE và CI theo µg/m³. CI dùng bootstrap ghép cặp theo khối 7 ngày. Pilot là tập con CMT8 năm chính. Phân tích độ nhạy ngoại lệ HealthyAir dùng tiêu chí cả hai dự báo ≤500 µg/m³. [Dữ liệu ghép](evidence/cams_noaa_verification.csv) · [Chỉ số](evidence/cams_noaa_metrics.csv) · [Manifest](evidence/cams_source_manifest.csv) · [Độ nhạy](evidence/healthyair_sensitivity.csv)
""")
    append("ML_ADDITIONAL_EXPERIMENTS.md", "Ablation CAMS trên tập ghép cặp", f"""
Giữ split, embargo, preprocessing và hyperparameter V1. M2_pair và E4_pair fit lại trên đúng hàng huấn luyện chung có CAMS mà M4 và E5 dùng. M4 thêm CAMS vào Random Forest học residual và E5 thêm CAMS vào Ridge học residual. B_CAMS là dự báo CAMS gốc. Chấm trên giờ đích có đủ năm lead với tất cả phương pháp.

{models}

Ở fixed test 3 giờ, chênh M4 − M2_pair là {rf.effect:+.3f} µg/m³ với CI 95% [{rf.ci_low:.3f}, {rf.ci_high:.3f}]. Chênh E5 − E4_pair là {ridge.effect:+.3f} µg/m³ với CI [{ridge.ci_low:.3f}, {ridge.ci_high:.3f}]. Khoảng tin cậy dùng bootstrap ghép cặp, không hiệu chỉnh nhiều phép thử. Đây là kiểm thử hồi cứu với init làm mốc quyết định giả định.

[Dự báo cấp dòng](evidence/cams_benchmark_predictions.csv) · [Chỉ số theo lead và độ trễ](evidence/cams_benchmark_results.csv) · [CI](evidence/cams_benchmark_paired_ci.csv)
""")
    append("REPRODUCIBILITY_AUDIT.md", "Kiểm tra bổ sung CAMS", f"""
Checkout sạch dùng Git commit **{replay['source_commit']}**. Đối chiếu {replay['verified_grib_files']} GRIB với SHA-256, giải mã lại và tái tạo CSV kiểm chứng. Audit đọc dự báo cấp dòng và tính độc lập {benchmark['reproduced_metric_rows']} dòng metric cùng {benchmark['reproduced_bootstrap_rows']} CI.

Chạy lần lượt python v11_cams_archive.py, python v11_cams_verify.py và python v11_cams_experiments.py. Đặt ADS token vào .env được Git bỏ qua. Script tải tiếp theo ADS request ID được lưu. Audit checkout sạch sử dụng các GRIB đã tải và python v11_cams_replay_audit.py để đối chiếu đầu ra. Bản đầy đủ CSV, Parquet và SQLite lưu ngoài ZIP review cùng GRIB.

[Checkout sạch](evidence/cams_clean_replay.json) · [Bundle mã nguồn](hcmc_airbench_v11_cams_source.bundle) · [Audit benchmark](evidence/cams_benchmark_audit.json)
""")
    append("V1_1_CHANGELOG.md", "CAMS hoàn tất", f"""
Đã tải và kiểm tra {audit['chunks_verified']} lô. Thêm bảng ghép CAMS–NOAA và ablation M4/E5, với baseline fit trên cùng tập huấn luyện. Bảo toàn ZIP V1.1 đã phát hành trước đó.
""")
    append("PROSPECTIVE_READINESS_REPORT.md", "Sau bổ sung CAMS", f"""
Các heartbeat ở trên là bằng chứng đã ghi trước khi tạm ngưng. Windows hiện ghi trạng thái **{scheduler['state']}**. CAMS archive chỉ tham gia hồi cứu. Thời điểm nhận thực tế và khả năng phục vụ khi phát dự báo tiến cứu vẫn cần xác minh. [Trạng thái Windows](evidence/cams_scheduler_status.json)
""")
    write("BLOCKERS_AND_DECISIONS.md", f"""
# Trạng thái và quyết định còn lại

- CAMS hồi cứu đã qua xác thực, tải và xác minh {audit['chunks_verified']} lô.
- Scheduler tiến cứu ở trạng thái {scheduler['state']}. Cần đủ bằng chứng nhận dữ liệu và warm-up trước khi chấm tiến cứu.
- Tính tương đương giữa AirGradient tức thời và OpenAQ hourly dùng khi huấn luyện chưa được xác minh.
- Public deposit, DOI và kế hoạch đối chứng cảm biến vẫn chờ hoàn thiện.
""")
    paper = (FOLDER / "DATA_DESCRIPTOR_DRAFT.md").read_text(encoding="utf-8")
    old = "CAMS ADS has not supplied fields to this release."
    assert old in paper
    paper = paper.replace(old, "The retrospective CAMS supplement contains "
                          f"{audit['paired_rows']:,} observation-matched NOAA–CAMS forecast pairs. "
                          "Original publication times and prospective CAMS receipts remain unverified.")
    write("DATA_DESCRIPTOR_DRAFT.md", paper)
    append("RELATED_WORK_COMPARISON.md", "CAMS Global archive", """
Bản bổ sung dùng forecast CAMS Global tại các khóa trạm, init, valid và lead giao với NOAA. Phần rà soát CAMS European ở trên giữ vai trò tiền lệ phương pháp. [Tài liệu CAMS Global](https://confluence.ecmwf.int/pages/viewpage.action?pageId=216491537)
""")


def main():
    copy_base()
    write_reports()
    evidence = FOLDER / "evidence"
    for name in ("cams_noaa_verification.csv", "cams_noaa_metrics.csv", "cams_noaa_paired_ci.csv",
                 "healthyair_sensitivity.csv", "cams_source_manifest.csv", "verification_audit.json",
                 "cams_benchmark_results.csv", "cams_benchmark_predictions.csv", "cams_benchmark_paired_ci.csv",
                 "cams_benchmark_splits.csv", "cams_benchmark_audit.json", "cams_clean_replay.json"):
        shutil.copyfile(RESULTS / name, evidence / name)
    shutil.copyfile(RESULTS / "scheduler_status.json", evidence / "cams_scheduler_status.json")
    shutil.copyfile(RESULTS / "hcmc_airbench_v11_cams_source.bundle", FOLDER / "hcmc_airbench_v11_cams_source.bundle")
    revision = read_json(RESULTS / "source_revision.json")
    revision.pop("clean_checkout", None)
    json_file(evidence / "cams_source_revision.json", revision)
    files = sorted((file.relative_to(FOLDER).as_posix(), file) for file in FOLDER.rglob("*")
                   if file.is_file() and file.name != "REVIEW_MANIFEST.md")
    hashes = {name: sha256(file) for name, file in files}
    write("REVIEW_MANIFEST.md", "# V1.1 CAMS · SHA-256\n\n" +
          "\n".join(f"- {digest}  {name}" for name, digest in hashes.items()))
    staged = ARCHIVE.with_suffix(".zip.partial")
    with ZipFile(staged, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for name, file in [*files, ("REVIEW_MANIFEST.md", FOLDER / "REVIEW_MANIFEST.md")]:
            assert not name.lower().endswith((".grib", ".grib2", ".env", ".sqlite", ".cdsapirc"))
            archive.write(file, f"review_v1_1_cams/{name}")
    with ZipFile(staged) as archive:
        assert archive.testzip() is None
        assert all(hashlib.sha256(archive.read(f"review_v1_1_cams/{name}")).hexdigest() == digest
                   for name, digest in hashes.items())
    staged.replace(ARCHIVE)
    print(f"{ARCHIVE.name}: {len(hashes)+1} files, {ARCHIVE.stat().st_size:,} bytes, SHA-256 {sha256(ARCHIVE)}")


if __name__ == "__main__":
    main()
