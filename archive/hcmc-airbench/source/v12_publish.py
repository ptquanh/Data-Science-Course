"""Publish the local review ZIP and attach its release documentation."""

import hashlib
import json
import re
import shutil
from zipfile import ZIP_DEFLATED, ZipFile

from v1_common import json_file, sha256
from v12_release import RELEASE, ROOT, WORK, read_csv

REPORT = ROOT / "reports" / "review_v1_2"
DOCS = ROOT / "docs" / "v1.2"
ZIP = ROOT / "HCMC_AirBench_Final_Project_Review.zip"
DATA_DOCS = ("DATASET_RELEASE_REPORT.md", "DATASET_CARD.md", "DATA_DICTIONARY.md",
             "LICENSE_AND_ATTRIBUTION.md", "CHANGELOG.md")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(name, text):
    temp = REPORT / name
    temp.parent.mkdir(parents=True, exist_ok=True)
    temp.write_text(text.strip()+"\n", encoding="utf-8")


def dictionary(schema):
    previous = ROOT / "docs" / "v1" / "DATA_DICTIONARY.md"
    hints = {}
    for line in previous.read_text(encoding="utf-8").splitlines():
        if line.startswith("| ") and not line.startswith("| Trường"):
            _, fields, desc, _ = line.split("|")
            hints.update({field.strip(): desc.strip() for field in fields.split(",")})
    hints.update(
        available_at_utc="UTC khi bản tin gốc khả dụng. Null trong archive của cả hai nguồn.",
        collected_at_utc="UTC nhận tệp archive đã ghi nhận. Các dòng của cùng lô CAMS chia sẻ mốc. Null khi thiếu bằng chứng.",
        paired_label="True nếu khóa rộng có nhãn quan trắc dùng được. Hai forecast luôn có trong bảng rộng.",
        message_sha256="SHA-256 trên chính byte của bản tin GRIB được trích.",
        message_byte_start="Offset byte 0-based trong hiện vật được nêu ở message_offset_reference.",
        message_byte_size="Số byte liên tiếp của bản tin. Cộng với offset để xác định biên phải loại trừ.",
        message_offset_reference="upstream_noaa_grib_object hoặc downloaded_ads_subset. CAMS offset tính trên tệp con ADS.",
        native_units="Đơn vị gốc của trường PM₂.₅ trong bản tin trước khi đổi sang µg/m³.",
        grid_resolution_deg="Bước danh nghĩa của lưới theo độ. NOAA 0,25°, CAMS sản phẩm ADS 0,4°.",
        error="Dự báo của nguồn trừ nhãn quan trắc, µg/m³. Null khi thiếu nhãn.",
        pm25_bilinear="Nội suy song tuyến tính tùy chọn kế thừa từ NOAA V1.0. CAMS null.",
        grid_method="Cách trích dự báo theo vị trí. Benchmark chính dùng ô gần nhất.",
        byte_end="Byte cuối (bao gồm) của range NOAA trong đối tượng upstream.",
        byte_start="Byte đầu (0-based) của range NOAA trong đối tượng upstream.",
        sha256="SHA-256 của hiện vật mô tả bởi dòng nguồn. CAMS là tệp ADS, NOAA là vùng byte đã lấy.",
        label_present="True nếu nhãn PM₂.₅ hợp lệ được ghép trên khóa vị trí–giờ.",
        forecast_error="Dự báo trừ giá trị quan trắc, µg/m³. Null khi thiếu nhãn.",
        observation_source_id="Khóa source_manifest của dòng quan trắc được tham chiếu.",
        weather_at_target_only="True nếu các cột khí tượng trong bản ghi là tại valid_time và chỉ dùng mô tả.",
        end_exclusive="Biên phải loại trừ của phạm vi nguồn. Với CAMS là ngày sau ngày init cuối của yêu cầu.",
        start="Biên đầu của phạm vi nguồn hoặc truy vấn.",
    )
    out = ["# Data Dictionary", "",
           "Giờ lưu UTC. Khóa chính không null. Các cột tiền tố noaa_ và cams_ trong bảng rộng chỉ số của nguồn tương ứng. "
           "Các bảng CSV dùng ô trống cho null, Parquet lưu kiểu cột, SQLite lưu timestamp theo ISO 8601.", ""]
    for name, item in schema.items():
        out.extend([f"## {name}", "", f"**Khóa chính** · {', '.join(item['primary_key'])}", "",
                    "| Trường | Kiểu Parquet | Null | Ý nghĩa |", "|---|---|---:|---|"])
        for field in item["fields"]:
            col = field["name"]
            root = re.sub(r"^(noaa|cams)_", "", col)
            desc = hints.get(col, hints.get(root))
            assert desc, (name, col)
            out.append(f"| {col} | {field['dtype']} | {field['nulls']:,} | {desc} |")
        out.append("")
    out.extend(["## Các bảng benchmark trong ZIP", "",
                "- benchmark_predictions.csv chứa khóa suite, design, fold, độ trễ, trạm, init, valid và lead, "
                "nhãn, cột dự báo theo mã phương pháp, timestamp của nhóm feature, cutoff, biên tập train và cờ common_support.",
                "- V1.1_CORE là tập NOAA với support đã khóa. V1.1_CAMS là suite phụ trên lịch CAMS. Các ô dự báo "
                "trống khi phương pháp không thuộc suite hoặc thiếu feature. Cột RF_TIME_ONLY chỉ có trong suite core "
                "và được đánh dấu V1.2 trong bảng chỉ số.",
                "- benchmark_results.csv ghi scope, model, label_rows, available_rows, scored_rows, coverage và sáu chỉ số. "
                "benchmark_paired_ci.csv ghi cặp mô hình, effect (MAE ứng viên trừ tham chiếu), CI, block_days và reps.",
                "- Thời gian rf_time_only_calendar_known_at_utc ghi init vì lịch đích đã biết ở init. "
                "rf_time_only_training_max_target_utc là nhãn mới nhất được dùng để fit từng fold."])
    return "\n".join(out)


def reports():
    manifest = load_json(RELEASE / "release_manifest.json")
    audit = load_json(RELEASE / "dataset_audit.json")
    schema = load_json(RELEASE / "schema.json")
    replay = load_json(WORK / "clean_replay.json")
    bench = load_json(WORK / "benchmark_audit.json")
    preflight = load_json(WORK / "prospective_preflight.json")
    browser = load_json(WORK / "dashboard_audit.json")
    assert preflight["task"]["state"] == "Disabled" and preflight["ledger"]["prospective_rows"] == 0
    sizes = audit["forecasts"]
    ml = read_csv(WORK / "benchmark_results.csv")
    fixed = ml.loc[ml.fold.eq("retrospective_test") & ml.lead_time_hours.eq("all")
                   & ml.assumed_delay_h.eq(3) & ml.benchmark_suite.eq("V1.1_CORE")].set_index("model")
    raw = read_csv(WORK / "cams_noaa_metrics.csv")
    raw = raw.loc[raw.dimension.eq("all")].set_index(["cohort", "source"])
    write("EXECUTIVE_SUMMARY.md", f"""
# HCMC-AirBench V1.2 · Tóm tắt đồ án

Dataset hợp nhất {audit['total_forecasts']:,} dòng dự báo PM₂.₅ tại TP.HCM, gồm {sizes['NOAA']['forecast_rows']:,} NOAA và {sizes['CAMS']['forecast_rows']:,} CAMS. Trong {audit['paired_rows']:,} khóa lịch tương thích, {audit['paired_label_rows']:,} cặp có nhãn, tương ứng {audit['distinct_labeled_paired_station_hours']:,} nhãn trạm–giờ khác nhau. Bảy vị trí sử dụng một ô CAMS và hai ô NOAA.

Trên cùng khóa có nhãn tại CMT8 toàn kỳ, MAE NOAA là {raw.loc[('cmt8_all','NOAA'),'mae']:.2f} và CAMS là {raw.loc[('cmt8_all','CAMS'),'mae']:.2f} µg/m³. Tại HealthyAir, MAE lần lượt là {raw.loc[('healthyair','NOAA'),'mae']:.2f} và {raw.loc[('healthyair','CAMS'),'mae']:.2f} µg/m³. Kết quả HealthyAir cùng chiều sau kiểm tra ngoại lệ. Thiết kế hồi cứu giữ riêng hai mạng và hai giai đoạn quan trắc.

RF_TIME_ONLY dùng đặc trưng lịch và cùng tham số RF cố định. Ở fixed test với độ trễ giả định 3 giờ, MAE là **{fixed.loc['RF_TIME_ONLY','mae']:.2f}** trên {int(fixed.loc['RF_TIME_ONLY','target_hours'])} giờ đích chung. Seasonal Naive và full RF đạt {fixed.loc['B2','mae']:.2f} và {fixed.loc['M2','mae']:.2f}. Giữ nguyên các kết quả V1.1, kể cả các ablation không cho thấy lợi ích rõ.

ZIP review gồm báo cáo tiếng Việt, bản thảo Data Descriptor tiếng Anh, dashboard ngoại tuyến, notebook, SQL, dự báo cấp dòng và source bundle. Bản đầy đủ CSV, Parquet và SQLite ở releases/v1.2 trong workspace. Scheduler **Disabled**. Chưa có kết quả tiến cứu.

[Báo cáo đồ án](FINAL_PROJECT_REPORT.md) · [Phát hành dataset](DATASET_RELEASE_REPORT.md) · [Data Descriptor](DATA_DESCRIPTOR_DRAFT.md) · [Audit](REPRODUCIBILITY_AUDIT.md)
""")
    counts = "\n".join(f"| {name} | {count:,} |" for name, count in manifest["rows"].items())
    write("DATASET_RELEASE_REPORT.md", f"""
# Báo cáo phát hành dataset V1.2

Hợp nhất các điểm trích đã xác minh từ V1.0 và V1.1. Hai gói nguồn giữ SHA-256 gốc. Các bảng bên dưới được xuất ra cả CSV và Parquet. SQLite giữ 10 bảng có khóa, foreign keys và chỉ mục theo vị trí–giờ. Phạm vi phát hành hiện là workspace nội bộ.

| Bảng | Số dòng |
|---|---:|
{counts}

Kiểm tra một-một trên khóa trạm, init, valid, lead và biến xác nhận đủ {audit['paired_rows']:,} khóa. Long có {audit['matched_long_rows']:,} dòng có nhãn, gồm {sizes['NOAA']['label_rows']:,} NOAA và {sizes['CAMS']['label_rows']:,} CAMS. Có {audit['unique_labeled_station_hours']:,} nhãn trạm–giờ duy nhất trong long, {audit['distinct_labeled_paired_station_hours']:,} trong wide. Không coi các lead hoặc nguồn dùng chung nhãn là các phép đo độc lập.

NOAA giữ {sizes['NOAA']['missing_labels']:,} dòng thiếu nhãn, CAMS giữ {sizes['CAMS']['missing_labels']:,}. Giá trị mô hình và bản tin đều có ở từng khóa wide. CAMS có {sizes['CAMS']['archive_collected_at_known']:,} dòng mang giờ tải archive xác minh được. Tất cả forecast gốc giữ thời điểm khả dụng null. Byte range NOAA dựa trên đối tượng nguồn, offset CAMS dựa trên tệp ADS đã tải.

Full release ở releases/v1.2. Trong ZIP, paired_model_comparison_preview.csv là mẫu các cặp có nhãn trải trên cả bảy vị trí. Các bảng gốc, chất lượng, provenance và truy vấn được mô tả thêm trong hồ sơ.

[Data Card](DATASET_CARD.md) · [Data Dictionary](DATA_DICTIONARY.md) · [Release manifest](release_manifest.json) · [Schema](schema.json) · [Điều khoản](LICENSE_AND_ATTRIBUTION.md) · [Changelog](CHANGELOG.md)
""")
    write("DATASET_CARD.md", f"""
# Dataset Card · HCMC-AirBench V1.2

Hợp nhất NOAA GEFS-Aerosols, CAMS Global, HealthyAir v1, OpenAQ/AirGradient và IEM METAR. Phạm vi là TP.HCM. Hai tập quan trắc thuộc kỳ HealthyAir 2021–2022 và CMT8 2025–2026. One Verandah xuất hiện trong dữ liệu quan trắc và VVTS cung cấp khí tượng.

**Dùng để** kiểm chứng hồi cứu PM₂.₅ ở năm hạn 12, 24, 36, 48, 72 giờ, phân tích độ phủ và giới hạn dữ liệu, phát triển mô hình hiệu chỉnh trên phân hoạch thời gian, so sánh cùng support. Bảng NOAA có lịch đầy đủ V1.0. Bảng CAMS khớp các init 00/12 UTC trên lịch giao.

**Đơn vị phân tích** gồm trạm, valid, init, lead, nguồn và biến. Một nhãn PM₂.₅ theo trạm–giờ có thể lặp qua lead và nguồn. Long có {audit['total_forecasts']:,} dòng và {audit['unique_labeled_station_hours']:,} nhãn trạm–giờ duy nhất. Wide có {audit['paired_rows']:,} cặp và {audit['paired_label_rows']:,} cặp có nhãn. Thiếu dữ liệu giữ null. Cờ chất lượng và tỷ lệ bao phủ giữ theo lịch của từng nguồn.

**Provenance** gồm tệp hoặc yêu cầu, byte range, SHA-256, mô hình nguồn, phương thức lấy điểm và tọa độ ô. Hai tâm NOAA (10,75°B, 106,50°Đ và 106,75°Đ) và một tâm CAMS (10,80°B, 106,80°Đ) phục vụ các vị trí ghép. Cùng ô hoặc cùng giờ sinh ra phụ thuộc. Cách hiểu theo không gian trạm và suy rộng sang mạng khác cần tính đến hạn chế này.

**Giới hạn** gồm thiếu hiệu chuẩn độc lập tại CMT8, vùng ghép hẹp, hai mạng khác thời kỳ, giờ khả dụng gốc chưa được xác minh, tập test đã từng xem trong phát triển và coverage thay đổi. Dataset phục vụ nghiên cứu, review và giảng dạy nội bộ. Công bố công khai và phạm vi sử dụng One Verandah vẫn chờ quyết định.

[Schema](schema.json) · [Từ điển dữ liệu](DATA_DICTIONARY.md) · [Ghi nguồn](LICENSE_AND_ATTRIBUTION.md) · [Hướng dẫn chạy](REPRODUCIBILITY_AUDIT.md)
""")
    write("DATA_DICTIONARY.md", dictionary(schema))
    write("REPRODUCIBILITY_AUDIT.md", f"""
# Audit tái lập V1.2

Checkout sạch của source bundle được chạy từ Git commit **{replay['source_commit']}** với {replay['python']} và dependency lock. Lần replay gắn các file đầu vào theo manifest và chạy tại checkout riêng. Không tải lại archive. So sánh {replay['exact_release_artifacts']} artifact dataset bằng SHA-256, đối chiếu benchmark ở cấp giá trị và chạy lại chính audit của prediction CSV. 

Audit độc lập đọc **{bench['prediction_rows']:,} dòng dự báo**, tái tính **{bench['metric_rows']:,} dòng chỉ số** và **{bench['independently_recomputed_ci_rows']:,} CI**. Kiểm init + lead = valid, cutoff, giới hạn fit, số mẫu có nhãn, support, metric và moving-block bootstrap. V1.1 core và V1.1 CAMS giữ riêng suite. JSON audit lưu hyperparameter, cột thời gian và checksum đầu vào huấn luyện.

Đã kiểm SQLite integrity, foreign keys, khóa dài–rộng, các câu SQL và MAE thô tính độc lập. Notebook chạy {replay['notebook_code_cells']} cell code. {browser['browser']} đã chạy dashboard local, chọn cả 5 nguồn, lọc cặp, chuyển suite và kiểm bố cục mobile {browser['mobile']['width']} px. Lượng lỗi JavaScript ghi nhận là {browser['javascriptExceptions']}.

## Chạy lại từ snapshot

1. Clone hcmc_airbench_v12_source.bundle, dùng Python cùng phiên bản trong clean_replay.json và cài requirements-v12.lock.txt. Kiểm tra môi trường bằng python -m pip check.
2. Đặt releases/v1.0, ba CSV huấn luyện của releases/v0.1/data và hai ZIP review V1.0/V1.1 gốc theo release_manifest.json và benchmark_audit.json. Toàn bộ hash đầu vào được ghi kèm. Các đầu vào lịch sử và database đầy đủ được giữ tại workspace, và ZIP chỉ đóng gói sản phẩm review.
3. Chạy python v12_release.py, python v12_benchmark.py, python v12_dashboard.py và python v12_notebook.py. Các file xuất ở releases/v1.2 và data/v12_work. Chạy sql/v12_examples.sql trên hcmc_airbench_v1_2.sqlite. Khi mở notebook bên ngoài repo, đặt AIRBENCH_RELEASE trỏ thư mục dataset và AIRBENCH_BENCHMARK trỏ thư mục chứa benchmark.
4. Kiểm tra REVIEW_MANIFEST.md cho file trong ZIP. File release_manifest.json ghi checksum các bảng CSV, Parquet, SQLite và schema đã cấp phiên bản. Git bundle được đối chiếu với manifest mã nguồn.

[Clean replay](clean_replay.json) · [Audit benchmark](benchmark_audit.json) · [Trạng thái tiến cứu](prospective_preflight.json) · [Hướng dẫn vận hành](OPERATIONS_GUIDE.md)
""")


def main():
    REPORT.mkdir(parents=True, exist_ok=True)
    reports()
    assets = {
        **{name: DOCS / name for name in ("FINAL_PROJECT_REPORT.md", "LICENSE_AND_ATTRIBUTION.md",
                                          "CHANGELOG.md", "OPERATIONS_GUIDE.md")},
        "DATA_DESCRIPTOR_DRAFT.md": ROOT / "paper" / "DATA_DESCRIPTOR_V1_2_DRAFT.md",
        "v12_examples.sql": ROOT / "sql" / "v12_examples.sql",
        "requirements-v12.lock.txt": ROOT / "requirements-v12.lock.txt",
        "quality_report.csv": RELEASE / "csv" / "quality_report.csv",
        **{name: RELEASE / name for name in ("schema.json", "release_manifest.json", "dataset_audit.json",
                                              "dashboard.html", "SCIENTIFIC_VALIDATION_V1_2.ipynb")},
        **{name: WORK / name for name in ("benchmark_predictions.csv", "benchmark_results.csv",
                                           "benchmark_paired_ci.csv", "paired_model_comparison_preview.csv",
                                           "cams_noaa_metrics.csv", "cams_noaa_paired_ci.csv", "healthyair_sensitivity.csv",
                                           "cams_source_manifest.csv", "rf_time_only_splits.csv", "prospective_preflight.json",
                                           "benchmark_audit.json", "dashboard_audit.json", "clean_replay.json",
                                           "source_revision.json", "hcmc_airbench_v12_source.bundle")},
    }
    for name, file in assets.items():
        shutil.copyfile(file, REPORT / name)
    for name in DATA_DOCS:
        shutil.copyfile(REPORT / name, RELEASE / name)
    for file in REPORT.glob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", file.read_text(encoding="utf-8")):
            assert link.startswith("https://") or (REPORT / link).is_file(), (file.name, link)
    artifacts = sorted(set(assets) | {"EXECUTIVE_SUMMARY.md", "DATASET_RELEASE_REPORT.md", "DATASET_CARD.md",
                                      "DATA_DICTIONARY.md", "REPRODUCIBILITY_AUDIT.md"})
    release_record = load_json(RELEASE / "release_manifest.json")
    published = [*DATA_DOCS, "dashboard.html", "SCIENTIFIC_VALIDATION_V1_2.ipynb"]
    release_record["file_sha256"].update({name: sha256(RELEASE / name) for name in published})
    json_file(RELEASE / "release_manifest.json", release_record)
    shutil.copyfile(RELEASE / "release_manifest.json", REPORT / "release_manifest.json")
    record = {name: sha256(REPORT / name) for name in artifacts}
    write("REVIEW_MANIFEST.md", "# HCMC-AirBench V1.2 · SHA-256\n\n" +
          "\n".join(f"- {digest}  {name}" for name, digest in record.items()))
    stage = ZIP.with_suffix(".zip.partial")
    with ZipFile(stage, "w", ZIP_DEFLATED, compresslevel=6) as out:
        for name in [*artifacts, "REVIEW_MANIFEST.md"]:
            assert name != ".env" and not name.lower().endswith((".grib", ".grib2", ".sqlite", ".cdsapirc"))
            out.write(REPORT / name, name)
    with ZipFile(stage) as out:
        assert out.testzip() is None
        assert all(hashlib.sha256(out.read(name)).hexdigest() == check for name, check in record.items())
    stage.replace(ZIP)
    print(f"{ZIP.name}: {len(artifacts)+1} files, {ZIP.stat().st_size:,} bytes, SHA-256 {sha256(ZIP)}", flush=True)


if __name__ == "__main__":
    main()
