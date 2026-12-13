"""Assemble the local V1 reports and checksum-verified review bundle."""

from importlib.metadata import version
import json
from pathlib import Path
import platform
import shutil
import sqlite3
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

import render_v1
from v1_common import RELEASE, REVIEW, ROOT, SNAPSHOT, WORK, csv_file, json_file, load, sha256


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def md(name, body, folder=REVIEW):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(body.strip() + "\n", encoding="utf-8")


def schema_docs(schema):
    lines = [
        "# Schema HCMC-AirBench V1.0",
        "Tám bảng có bản CSV, Parquet UTC và SQLite. Parquet là bản có kiểu dữ liệu gốc. "
        "SQLite thực thi các khóa và có chỉ mục giờ đích. CSV dùng UTC ISO 8601 với Z. "
        "Số dòng và quy tắc khóa do release_v1.py kiểm tra.",
        "[Schema máy đọc](evidence/schema.json) · [Từ điển](DATA_DICTIONARY.md)",
    ]
    for name, info in schema.items():
        fk = ", ".join(f"{column} → {target[0]}.{target[1]}" for column, target in info["foreign_keys"].items())
        lines.append(f"## {name}\n\n{info['rows']:,} dòng. Khóa chính gồm "
                     + ", ".join(info["primary_key"]) + "."
                     + (f" Khóa ngoại {fk}." if fk else ""))
        if name == "forecast_verification":
            lines.append("SQLite có thêm khóa ngoại ghép tới khóa chính air_forecasts.")
        lines.append("| Trường | Kiểu Parquet | Ô thiếu |\n|---|---|---:|\n" + "\n".join(
            f"| {f['name']} | {f['dtype']} | {f['nulls']:,} |" for f in info["fields"]
        ))
    md("DATASET_SCHEMA.md", "\n\n".join(lines))


def results():
    science = read_json(WORK / "scientific_acceptance.json")
    source = read_json(WORK / "probes_v1.json")
    independent = read_json(WORK / "grib_acceptance.json")
    avail = read_json(WORK / "availability_acceptance.json")
    release = read_json(RELEASE / "release_manifest.json")
    schema = read_json(RELEASE / "schema.json")
    benchmark = pd.read_csv(WORK / "benchmark_results.csv")
    main = benchmark[(benchmark.assumed_delay_h == 3) & benchmark.lead_time_hours.eq("all")]
    fixed = main[main.fold.eq("retrospective_test")].set_index("model")
    rolling = main[main.fold.eq("pooled")].set_index("model")
    val = main[main.fold.eq("validation")].set_index("model")
    ci = pd.read_csv(WORK / "benchmark_paired_ci.csv")
    ci = ci.loc[ci.design.eq("fixed_test") & ci.block_days.eq(7)].set_index(["candidate", "reference"])
    rf, base = fixed.loc["M2"], fixed.loc["B0"]
    delta = ci.loc[("M2", "B0")]
    improvement = 100*(1-rf.mae/base.mae)
    names = dict(B0="NOAA", B1="Persistence", B2="Seasonal naive", B3="Fixed bias",
                 B4="Rolling bias", M1="Ridge", M2="Random Forest", M3="Gradient Boosting")
    comparisons = "\n".join(
        f"| {key} · {title} | {val.loc[key,'mae']:.2f} | {fixed.loc[key,'mae']:.2f} | "
        f"{rolling.loc[key,'mae']:.2f} | {fixed.loc[key,'rmse']:.2f} | {100*fixed.loc[key,'coverage']:.2f}% |"
        for key, title in names.items()
    )
    ablations = "\n".join(f"| {key} | {fixed.loc[key,'mae']:.3f} | {rolling.loc[key,'mae']:.3f} |"
                           for key in ["E0", "E1", "E2", "E3", "E4"])
    leads = "\n".join(
        f"| +{lead}h | {r['n_target_hours']:,} | {r['mae']:.2f} | {r['rmse']:.2f} | "
        f"{r['medae']:.2f} | {r['bias']:.2f} | {r['pearson']:.3f} | {r['spearman']:.3f} |"
        for lead, r in science["core_lead_metrics"].items()
    )
    checkpoints = avail["status_counts"]
    validation = read_json(WORK / "benchmark_acceptance.json")
    md("EXECUTIVE_SUMMARY.md", f"""
# HCMC-AirBench · V1 review

V1 có {science['verified_rows']:,} dòng dự báo NOAA tại trạm. {science['matched_rows']:,} dòng có nhãn, từ {science['unique_station_target']:,} khóa trạm–giờ đích. Hai giai đoạn có mạng quan trắc riêng. Tám bảng đã xuất CSV, Parquet và SQLite. Các giá trị lỗi nguồn được giữ có cờ.

**CMT8.** Bias NOAA đổi từ {science['monthly_bias']['2026-05']:.2f} tháng 05 sang +{science['monthly_bias']['2026-06']:.2f} µg/m³ tháng 06/2026. Trên {int(base.target_hours)} giờ đích chung tháng 06–08/2026, độ trễ giả định 3 giờ, Random Forest có MAE {rf.mae:.2f} so với {base.mae:.2f} µg/m³ của NOAA, giảm {improvement:.1f}%. Hiệu số MAE {delta.effect:.2f} và khoảng tin cậy 95% [{delta.ci_low:.2f}, {delta.ci_high:.2f}] theo khối 7 ngày. Đây là kiểm thử hồi cứu trên dữ liệu từng được thăm dò.

**HealthyAir.** NOAA có {science['extremes']['rows']} dòng trên 500 µg/m³ tháng 03/2021. ecCodes độc lập xác nhận cực đại {independent['maximum_decoded']:.2f} µg/m³. Kiểm chứng lịch sử có RMSE nhạy mạnh với ngoại lệ.

**Điểm cần chốt cho paper.** CAMS còn 401. Chưa xác minh mốc phát hành lịch sử, hiệu chỉnh CMT8 hay trạm chuẩn có số đo cùng kỳ. Collector đã ghi nhận {checkpoints.get('received',0)} trường NOAA qua các lượt thử. Cửa sổ đích tiến cứu được dành riêng từ 10/12/2026 đến 09/03/2027 UTC. Chưa có kết quả cho kỳ này. [Giao thức tiến cứu](config/prospective_protocol.json)

[Scientific validation](SCIENTIFIC_VALIDATION_REPORT.md) · [ML](ML_EXPERIMENT_REPORT.md) · [Dataset](DATASET_RELEASE_REPORT.md) · [Dashboard](dashboard.html) · [Bản thảo](DATA_DESCRIPTOR_DRAFT.md)
""")
    md("SCIENTIFIC_VALIDATION_REPORT.md", f"""
# Kiểm chứng khoa học

## Đối chiếu các phát hiện trước

Bảng dưới tính trên 1.448 giờ đích chung của một năm CMT8. Đơn vị của sai số và bias là µg/m³.

| Hạn | Giờ đích | MAE | RMSE | MedAE | Bias | Pearson | Spearman |
|---|---:|---:|---:|---:|---:|---:|---:|
{leads}

MAE +24h từ 10,29 lúc 19h địa phương đến 18,37 lúc 13h địa phương. Bias gộp các hạn âm trong cả 9 tháng đầu, dương từ tháng 06/2026. Khi lặp riêng phép hiệu chỉnh bias cố định dùng trọn 9 tháng đầu kiểu thăm dò, MAE tăng ở cả năm hạn trong tháng 06–08. Phép lặp này ở JSON kiểm tra và tách khỏi benchmark có embargo. Sáu trạm HealthyAir phủ hai ô NOAA. Toàn bộ availability lịch sử rỗng. [Theo giờ, tháng, mùa, trạm và ô](evidence/verification_stratified.csv) · [Đối chiếu phát hiện](evidence/scientific_acceptance.json) · [Biểu đồ bias](figures/monthly_bias.png)

## Chất lượng quan trắc

OpenAQ ghi CMT8 dùng AirGradient Open Air O-1PS, sensor PM₂.₅ 11357424. Tên và tọa độ trong AWS tách One Verandah khỏi CMT8. OpenAQ quy ước giờ ở cuối khoảng tổng hợp khi cung cấp hourly means; CSV lưu chuỗi theo giờ nhưng thiếu số mẫu con, hồ sơ độ phủ/phép xử lý từ AirGradient và lựa chọn hiệu chỉnh của thiết bị theo thời gian. CMT8 có 8.687/8.760 giờ dùng được trong năm chính, không có PM₂.₅ bằng 0, khoảng trống dài nhất 8 giờ. Archive AirNow 7440 không có object trong kỳ benchmark chính; object 2025 cuối ngày 04/03, 2026 không có tệp. Envisoft hiển thị mạng và AQI, chưa xác minh được chuỗi PM₂.₅ giờ tải về cùng kỳ với điều kiện tái sử dụng. Vì vậy chưa có đối chứng chuẩn để xác minh sai lệch cảm biến CMT8. [OpenAQ](https://explore.openaq.org/locations/3276359) · [Quy ước giờ](https://docs.openaq.org/using-the-api/dates-datetimes) · [Hiệu chỉnh AirGradient](https://www.airgradient.com/blog/airgradient-calibration-and-data-processing) · [Envisoft](https://envisoft.gov.vn/eip/default/index) · [Thử tải](evidence/probes_v1.json)

HealthyAir có 52.548 dòng nguồn trên sáu trạm, SHA-256 trùng Mendeley v1. Lấy giờ Việt Nam làm timezone của timestamp CSV không kèm offset. Có 207 giá trị PM₂.₅ bằng 0 được gắn cờ, chủ yếu tại trạm 5; thiếu cờ mẫu phút nên chưa xác minh được số 0 là giá trị đo, quy tắc thiết bị hay xử lý trước. Những giờ vắng hoặc giá trị nguồn trống không được nội suy. Độ nhạy dịch giờ được giữ như phân tích riêng, không đổi timestamp. [Độ phủ PM₂.₅](evidence/observation_pm25_qc.csv) · [Khoảng trống](evidence/quality_gaps.csv) · [Lịch sử kiểm tra timestamp](evidence/timing_sensitivity.csv) · [HealthyAir](https://doi.org/10.1016/j.dib.2022.108774)

## NOAA tháng 03/2021

Có {science['extremes']['rows']} dòng tại trạm trên 500 µg/m³, {science['extremes']['paired']} dòng có nhãn. Cụm bắt đầu 03/03/2021 18 UTC và kết thúc 11/03/2021 00 UTC. Đọc lại byte range đúng checksum, kiểm tra PMTF bề mặt, tổng aerosol 62000, build được lấy theo metadata sản phẩm và chỉ mục ghi cỡ hạt nhỏ hơn 2,5 µm. ecCodes xác nhận {independent['fields']} bản tin với sai số tối đa {independent['max_abs_difference']:.6f} µg/m³, kiểm tra thêm {independent['sampled_neighbor_cells']} mẫu ô lân cận và các lần chạy liên tiếp. GRIB cực đại dùng complex spatial differencing, binary scale 11, decimal scale 3, 17 bit, đơn vị 10⁻⁶ g/m³. Giá trị 5.380,10 tại ô HealthyAir 2 không xuất hiện do nhầm hệ số giải mã hoặc đổi đơn vị trong pipeline. NOAA có ghi nâng cấp vật lý bụi năm 2022, ASEAN có báo cáo haze khu vực tháng 03/2021. Hai tài liệu chưa quy được trường hợp này về lỗi vận hành cụ thể hay một đợt nồng độ thật tại trạm.

Trên HealthyAir, toàn bộ 43.680 cặp có MAE 21,53, RMSE 99,69 và MedAE 13,25 µg/m³. Khi loại đồng bộ cả năm hạn tại khóa trạm–giờ có bất kỳ mẫu gần nhất hoặc song tuyến tính vượt 500, còn 43.235 cặp và MAE/RMSE/MedAE lần lượt 17,28/23,90/13,17. Bản phát hành và kết quả chính giữ toàn bộ. [Kết quả ecCodes](evidence/grib_independent_check.csv) · [Phân tích độ nhạy](evidence/outlier_sensitivity.csv) · [NOAA](https://www.weather.gov/media/notification/pdf2/scn22-90_gefs_aerosols_v12.3_update.pdf) · [ASMC](https://asmc.asean.org/haze-review-of-regional-haze-situation-for-march-2021-2/)

## Đồng vị trí, thời tiết và bất định

Đối chiếu gần nhất/song tuyến tính trên nhãn chung. CMT8 năm chính có MAE 13,37 và 13,32 µg/m³. HealthyAir toàn kỳ có MAE 21,53 và 20,96. Báo cáo hiệu số ghép cặp và khoảng tin cậy phần trăm bootstrap khối ngày, 1.500 lặp với khối 3, 7 và 14 ngày. Giữ tất cả trạm, ô và lead của một ngày trong mỗi lần lấy lại. Các khoảng là mô tả riêng từng so sánh.

VVTS tại giờ đích chỉ dùng hậu kiểm. Ví dụ CMT8 hạn +24h có Spearman của sai số có dấu với nhiệt độ −0,340 và RH +0,331, mỗi nhóm 1.442 giờ đích. Gió dùng tốc độ và hai thành phần sin/cos cho hướng; thiếu áp suất mực biển không phân tích. Mùa mưa quy ước tháng 05–11 và mùa khô tháng 12–04. Những tương quan có thể phản ánh mùa, thời điểm và địa điểm; thiết kế này không ước lượng tác động nhân quả. [Khí tượng](evidence/weather_error_associations.csv) · [CI đồng vị trí](evidence/collocation_bootstrap.csv)
""")
    md("ML_EXPERIMENT_REPORT.md", f"""
# Thực nghiệm hiệu chỉnh PM₂.₅

CMT8 năm chính là benchmark. Validation tháng 03–05/2026, kiểm thử hồi cứu tháng 06–08/2026. Fixed test fit lại với dữ liệu trước tháng 06 đã qua embargo; rolling-origin fit trước từng tháng 06, 07, 08. Các khóa trạm–giờ đích giữ nguyên nhóm trong mỗi fold. Embargo 78h gồm hạn tối đa 72h và độ trễ nhãn tối đa 6h. Feature dùng giờ init NOAA làm mốc quyết định và quan trắc/VVTS có timestamp cộng độ trễ giả định 1, 3 hoặc 6 giờ, không muộn hơn init. Sai số quá khứ theo lead chỉ dùng khi nhãn giả định đã khả dụng. Bộ xử lý thiếu, scale và mô hình đều fit trên train. Không nội suy nhãn. Giao thức, cấu hình và seed được ghi trước khi tính benchmark, với hyperparameter cố định. Kỳ kiểm thử đã được xem trong EDA trước đó.

Baseline B1 lấy PM₂.₅ quan trắc gần nhất còn trong giới hạn tuổi 24h tính tại cửa sổ truy xuất. B2 lấy lần cùng giờ địa phương gần nhất theo bội 24h đủ cũ. B3 lấy bias trung bình theo lead của train. B4 lấy bias trượt 30 ngày, tối thiểu 12 residual. Ridge, Random Forest và Gradient Boosting học residual và cộng với NOAA, cắt dự báo âm về 0. VVTS trong bộ đặc trưng là báo cáo đã cũ theo độ trễ giả định. Các biến VVTS tại giờ đích tương lai không dùng.

## Kết quả chính

Độ trễ 3h. Fixed validation có {int(val.loc['B0','target_hours'])} giờ đích chung, fixed test và rolling-origin gộp đều có {int(base.target_hours)} giờ. Coverage là tỷ lệ dự báo có thể tạo trên các dòng có nhãn, trước khi khóa tập chung. MAE/RMSE theo µg/m³.

| Mô hình | MAE validation | MAE fixed test | MAE rolling-origin | RMSE fixed test | Coverage fixed test |
|---|---:|---:|---:|---:|---:|
{comparisons}

Random Forest giảm MAE {improvement:.1f}% ở fixed test. Hiệu số ghép cặp {delta.effect:.2f} µg/m³, CI 95% [{delta.ci_low:.2f}, {delta.ci_high:.2f}] ở khối 7 ngày. Dấu hiệu cải thiện giữ qua khối 3/14 ngày và ba giả định độ trễ. Ridge có MAE {val.loc['M1','mae']:.2f} ở validation vào đầu năm, dù tốt hơn NOAA trong kỳ sau. Bias cố định làm MAE xấu hơn trong kỳ kiểm thử mùa mưa khi bias NOAA đổi dấu. Các kết quả này không xác nhận hiệu năng vận hành hay kỳ mới độc lập. [Kết quả theo hạn, model, fold và độ trễ](benchmark_results.csv) · [CI và cỡ mẫu](evidence/benchmark_paired_ci.csv)

## Ablation trên cùng tập giờ

| Cấu hình | Fixed test MAE | Rolling-origin MAE |
|---|---:|---:|
{ablations}

E0 là NOAA nguyên bản. E1–E4 dùng Ridge với thời gian, thêm lịch sử quan trắc, thêm VVTS khả dụng theo giả định và thêm residual quá khứ. E2 so với E1 có hiệu số −0,18 với CI 7 ngày [−0,36; −0,02]. E3 so với E2 là +0,01 với CI [−0,10; +0,13]; chưa thấy lợi ích rõ cho VVTS trong cấu hình này. E4 so với E3 là −0,06 [−0,09; −0,02]. M4/E5 chờ CAMS. Các khoảng riêng lẻ chưa hiệu chỉnh đa so sánh. Cỡ mẫu bootstrap không tính từng lead là quan trắc độc lập.

[Giao thức](config/benchmark_protocol.json) · [Kiểm tra cutoff và split](evidence/benchmark_acceptance.json) · [Biểu đồ](figures/benchmark_mae.png)
""")
    md("DATASET_RELEASE_REPORT.md", f"""
# Bản phát hành địa phương V1.0

v0.1 khóa {len(read_json(SNAPSHOT/'snapshot.json')['files'])} tệp dữ liệu, log, pipeline và schema bằng SHA-256. V1 kế thừa raw, sửa schema theo changelog. Tám bảng cùng xuất CSV, Parquet và SQLite. Các phép kiểm tra xác nhận số dòng/cột CSV, giá trị/dtype Parquet, tính toàn vẹn và khóa ngoại SQLite. Tổng dung lượng bản xuất có checksum {release['release_bytes']/1e6:.1f} MB. Lần build release đo được {release['elapsed_s']:.1f} giây.

| Bảng | Số dòng | Số cột |
|---|---:|---:|
""" + "\n".join(f"| {name} | {info['rows']:,} | {len(info['fields'])} |"
                 for name, info in schema.items()) + """

Forecast verification có 71.300 dòng, 56.400 có nhãn, trong đó 1.448 giờ đích của kỳ chính CMT8 và 8.736 khóa trạm–giờ HealthyAir. Giá trị, missing mask và cờ ngoại lệ tồn tại ở cả ba định dạng. Manifest lưu hash và chỉ mục range PMTF khi có. Availability và collection time lịch sử để null. Dữ liệu khả dụng tiến cứu lưu ở ledger riêng, Git không giữ token hoặc raw.

SQL minh họa đã chạy qua database, kể cả phép ghép chung NOAA–CAMS trả 0 dòng khi nguồn ADS chưa có. Bản ZIP review chỉ gồm mẫu, báo cáo, code/config và minh chứng nhỏ. [Schema](DATASET_SCHEMA.md) · [Từ điển](DATA_DICTIONARY.md) · [Changelog](CHANGELOG.md) · [Manifest bản phát hành](evidence/release_manifest.json) · [Log SQL](evidence/sql_acceptance.json)
""")
    paper = f"""
# HCMC-AirBench: A Multi-Source Dataset for Air Quality Forecast Verification and Improvement in Ho Chi Minh City, Vietnam

*Working Data Descriptor, 9 December 2026. Author list, affiliations, repository DOI and prospective validation are pending.*

## Abstract

HCMC-AirBench links archived initialization-specific NOAA GEFS-Aerosols surface PM₂.₅ forecasts to observations from seven sites in Ho Chi Minh City over two non-contemporaneous periods. Five lead times produce 71,300 station forecasts and 56,400 observation-matched rows across 11,280 distinct station–target hours. Hourly air quality and airport meteorological records, forecast provenance, quality flags and temporal splits are available in a locally versioned release. In a retrospective CMT8 experiment using 363 identical evaluation hours and a three-hour assumed reporting delay, random forest calibration reduced MAE from {base.mae:.2f} to {rf.mae:.2f} µg/m³. Historical publication latency and low-cost sensor calibration remain unresolved.

## Background & Summary

HealthyAir provides city air observations and previous Ho Chi Minh City studies have evaluated WRF forecasts. CAMS verification in Malaysia also establishes regional precedent. Our contribution is a reusable station-scale archive with explicit init–valid–lead keys, message-level byte and checksum provenance, and matched-support verification. A bounded related-work search did not establish priority across all public datasets.

## Methods

HealthyAir v1 timestamps were interpreted in Vietnam civil time and normalized to UTC. OpenAQ location 3276359 was separated into One Verandah and CMT8 deployments based on source coordinates and names. GEFS index records were parsed to retrieve total surface PM₂.₅ messages only. Across target times 00, 06, 12 and 18 UTC we retained 12, 24, 36, 48 and 72 h leads. Nearest-cell collocation is primary; bilinear samples are stored for sensitivity. VVTS meteorology was matched on target time for descriptive analyses.

## Data Records

Eight related tables cover station metadata, air and weather observations, operational forecast fields, verification rows, source manifest, QC and benchmark splits. The current v1.0 files are stored as CSV, Parquet and SQLite. The forecast key includes station, source, initialization, lead and variable. Quality flags and nullable labels are preserved.

## Technical Validation

Cardinality, foreign keys, timestamp arithmetic and checksums were validated. Fourteen historical messages were independently decoded using ecCodes. The largest sampled value was {independent['maximum_decoded']:.2f} µg/m³ and remains flagged. HealthyAir nearest-grid RMSE is 99.69 µg/m³ on the full set and 23.90 in the synchronized outlier sensitivity analysis. Calendar-day block bootstrap retained repeated leads and simultaneous station observations within calendar-day clusters. In the retrospective CMT8 calibration comparison, the seven-day moving-block interval for random forest minus NOAA MAE was [{delta.ci_low:.2f}, {delta.ci_high:.2f}] µg/m³.

## Usage Notes

Use station and target keys to group shared labels, and retain the historical and contemporary cohorts as distinct networks. Use the lookup schema and source manifest to reproduce specific forecast messages. The model initialization is a retrospective proxy for decision time under explicit latency assumptions. Use only observations and weather staged before this proxy for modeling.

## Code Availability

The local repository contains extraction code, the protocol JSON, a runnable notebook, SQL examples and release validation. Public repository URL, tagged archival commit and code DOI are pending.

## Data Availability

V1.0 is in the local workspace with a release manifest and SHA-256 checksums. Public deposit, final attribution clearance for the older AirGradient deployment and repository identifier are pending. CAMS ADS requires an authenticated request and returned HTTP 401 in the current environment.

## Limitations

The contemporary benchmark uses one low-cost sensor. Calibration and within-hour completeness could not be confirmed, and the public reference archive checked lacks current overlap. Six historical stations occupy only two nearest NOAA grid cells. The two networks are non-contemporaneous and forecast-system changes confound direct comparisons. The current retrospective test was exposed to prior exploratory analysis. Prospective labels and their first receipt times are still required for independent testing. Historical forecast publication timestamps cannot be inferred from archive object metadata.

## References

- Rakholia et al. HealthyAir. [Data article](https://doi.org/10.1016/j.dib.2022.108774) · [Dataset v1](https://doi.org/10.17632/pk6tzrjks8.1)
- Local WRF and regional CAMS verification. [Ho Chi Minh City](https://doi.org/10.4209/aaqr.210108) · [Malaysia](https://doi.org/10.4209/aaqr.220444)
- [NOAA GEFS archive](https://registry.opendata.aws/noaa-gefs/) · [OpenAQ CMT8 metadata](https://explore.openaq.org/locations/3276359) · [IEM METAR](https://mesonet.agron.iastate.edu/request/download.phtml)
- [WeatherBench 2](https://doi.org/10.1029/2023MS004019) · [Forecast bias correction](https://pmc.ncbi.nlm.nih.gov/articles/PMC7788047/)
"""
    md("DATA_DESCRIPTOR_DRAFT.md", paper, ROOT / "paper")
    md("DATA_DESCRIPTOR_DRAFT.md", paper)
    schema_docs(schema)
    return validation


def copy_to(source, relative):
    destination = REVIEW / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def validate_sql():
    sql = ROOT / "sql" / "v1_examples.sql"
    statements = sql.read_text(encoding="utf-8").split(";")
    con = sqlite3.connect(RELEASE / "hcmc_airbench_v1.sqlite")
    try:
        counts = [len(con.execute(statement).fetchall()) for statement in statements if statement.strip()]
    finally:
        con.close()
    assert len(counts) == 5 and counts[0] == 15 and all(counts[i] for i in [1, 2, 3])
    assert counts[-1] == 0
    json_file(REVIEW / "evidence" / "sql_acceptance.json", dict(statements=5, returned_rows=counts))


def main():
    start = perf_counter()
    REVIEW.mkdir(parents=True, exist_ok=True)
    validation = results()
    for file in (ROOT / "docs" / "v1").glob("*.md"):
        copy_to(file, file.name)
    copy_to(ROOT / "CHANGELOG.md", "CHANGELOG.md")
    copy_to(ROOT / "benchmark_protocol.json", "config/benchmark_protocol.json")
    copy_to(ROOT / "prospective_protocol.json", "config/prospective_protocol.json")
    copy_to(ROOT / "requirements-v1.txt", "config/requirements-v1.txt")
    copy_to(ROOT / "requirements.txt", "config/requirements.txt")
    copy_to(ROOT / "README.md", "config/PIPELINE_README.md")
    copy_to(ROOT / "sql" / "v1_examples.sql", "sql/v1_examples.sql")
    copy_to(ROOT / "notebooks" / "SCIENTIFIC_VALIDATION_V1.ipynb", "SCIENTIFIC_VALIDATION_V1.ipynb")
    for module in (
        "freeze_v01", "v1_common", "audit_sources_v1", "sources", "cams_config", "noaa", "monitor_availability",
        "benchmark_v1", "science_v1", "release_v1", "plot_v1", "notebook_v1", "render_v1", "package_v1",
    ):
        copy_to(ROOT / f"{module}.py", f"code/{module}.py")
    for name in (
        "probes_v1.json", "grib_acceptance.json", "grib_independent_check.csv",
        "availability_acceptance.json", "scientific_acceptance.json", "benchmark_acceptance.json",
        "benchmark_paired_ci.csv", "coverage_by_lead.csv", "verification_stratified.csv",
        "weather_error_associations.csv", "outlier_sensitivity.csv", "collocation_bootstrap.csv",
        "quality_gaps.csv", "observation_pm25_qc.csv", "pm25_distributions.csv",
        "observation_receipt_probe.json",
    ):
        copy_to(WORK / name, f"evidence/{name}")
    for name in ("timing_sensitivity.csv", "cams_august_candidate_keys.csv"):
        copy_to(SNAPSHOT / "data" / name, f"evidence/{name}")
    for name in ("schema.json", "release_manifest.json"):
        copy_to(RELEASE / name, f"evidence/{name}")
    copy_to(SNAPSHOT / "snapshot.json", "evidence/snapshot_v0.1.json")
    copy_to(WORK / "benchmark_results.csv", "benchmark_results.csv")
    copy_to(RELEASE / "csv" / "quality_report.csv", "quality_report.csv")
    frame = load("forecast_verification", RELEASE / "csv")
    sample = pd.concat([frame.loc[frame.station_id.eq("cmt8") & frame.label_present].head(20),
                        frame.loc[frame.station_id.eq("cmt8") & ~frame.label_present].head(5),
                        frame.loc[frame.forecast_quality_flag.eq("review_pm25_gt500")].head(10),
                        frame.loc[frame.station_id.str.startswith("healthyair") & frame.label_present]
                        .groupby("station_id").head(5)], ignore_index=True)
    csv_file(sample, REVIEW / "forecast_verification_preview.csv")
    validate_sql()
    packages = ["pandas", "numpy", "pyarrow", "scikit-learn", "matplotlib", "nbformat", "nbclient", "ipykernel"]
    json_file(REVIEW / "evidence" / "run_environment.json", dict(
        python=platform.python_version(), operating_system=platform.system(),
        packages={name: version(name) for name in packages}, grib_reference_decoder="ecCodes 2.50.1",
        extraction_decoder="rasterio 1.5.2 / GDAL", benchmark_seconds=validation["elapsed_s"],
        benchmark_rf_workers=2, gpu_used=False, files_written_before_archive_s=round(perf_counter()-start, 2),
    ))
    render_v1.main()
    files = sorted(f for f in REVIEW.rglob("*") if f.is_file() and f.name != "REVIEW_MANIFEST.md")
    assert all(f.suffix not in (".grib", ".grib2", ".idx", ".sqlite", ".env") for f in files)
    entries = [(f, f.relative_to(REVIEW).as_posix(), sha256(f)) for f in files]
    manifest = "\n".join(f"| {name} | {file.stat().st_size:,} | {digest} |"
                         for file, name, digest in entries)
    md("REVIEW_MANIFEST.md", f"""
# Thành phần hồ sơ review HCMC-AirBench V1

Phiên bản dữ liệu V1.0. Các đường dẫn bên dưới tính từ thư mục review_v1. Checksum bao phủ mọi thành phần ZIP ngoài chính manifest này. Bản xuất đầy đủ nằm riêng trong releases/v1.0.

| Đường dẫn | Byte | SHA-256 |
|---|---:|---|
{manifest}
""")
    archive = ROOT / "HCMC_AirBench_Review_V1.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=6) as zipfile:
        for file in [*files, REVIEW / "REVIEW_MANIFEST.md"]:
            zipfile.write(file, arcname="review_v1/" + file.relative_to(REVIEW).as_posix())
    with ZipFile(archive) as zipfile:
        assert zipfile.testzip() is None
        for _, name, digest in entries:
            import hashlib
            assert hashlib.sha256(zipfile.read("review_v1/"+name)).hexdigest() == digest
    print(f"{archive.name}: {len(files)+1} files, {archive.stat().st_size:,} bytes")
    print(f"SHA-256: {sha256(archive)}")


if __name__ == "__main__":
    main()
