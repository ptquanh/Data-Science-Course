"""Render documentation from the independently checked course release artifacts."""
from course.release import DB, ROOT, WORK
from v2 import checkpoint as cp


def n(value):
    return f"{value:,}".replace(",", ".")


def make(candidate):
    audit=cp.load(candidate/"provenance/release_validation.json")
    july=cp.load(WORK/"research_reference/reference_summary.json") or {}
    ext=cp.load(WORK/"research_reference_overlap/reference_summary.json")
    s=audit["native_stats"]
    c=audit["native_common"]
    through=audit["latest_completed_july_day"]
    first_native,last_native=audit["native_init_dates"]
    day_count=audit["native_completed_days"]
    days=f"{first_native} đến {last_native} theo UTC ({day_count} ngày)"
    tables=len(audit["core_logical_rows"])+len(audit["additional_tables"])
    fields=n(audit["native_rows"])
    air_rows=n(audit["core_logical_rows"]["air_observations"])
    weather_rows=n(audit["core_logical_rows"]["weather_observations"])
    overlap=n(audit["native_core_duplicate_keys"])
    added=n(audit["native_added_unique_rows"])
    forecasts=n(audit["forecast_rows"])
    labeled=n(audit["forecast_label_rows"])
    independent=n(audit["independent_labeled_station_hours"])
    first,last=audit["course_valid_range"]
    ref=(f"Tháng 07/2021 có {july.get('archive_objects',0)}/31 file ngày và "
         f"{n(july.get('usable_hours',0))}/744 giờ PM2.5 hợp lệ. "
         f"Hai luồng OpenAQ–EPA khớp {july.get('epa_equal',0)}/{july.get('epa_pairs',0)} giờ so được. "
         "Hồ sơ Lãnh sự quán Mỹ giữ ở thư mục nghiên cứu riêng do điều khoản phân phối và cờ QA chưa đủ bằng chứng.")
    ext_ref=(f"Trong cửa sổ giao với HealthyAir ghi nhận {n(ext['usable_hours'])} giờ dùng được trên "
             f"{n(ext['expected_nominal_hours'])} giờ dự kiến. Phần này cũng thuộc lớp nghiên cứu riêng."
             if ext else "Phạm vi ngoài tháng 07/2021 chưa thuộc release chính thức.")
    is_full_year=day_count==365
    resource=cp.load(candidate/"provenance/acquisition_resources.json") or {}
    disks=resource.get("local_raw_snapshot",{})
    resource_note=("Cache dữ liệu forecast mới đang giữ "
                   f"{disks['noaa']['grib_bytes']/1e9:.2f} GB GRIB NOAA và "
                   f"{disks['cams']['grib_bytes']/1e6:.2f} MB GRIB CAMS. "
                   "Các con số là kích thước file đã lưu, tách khỏi payload lặp hoặc dở dang."
                   if {"noaa","cams"} <= disks.keys() else "")
    next_work=("Kiểm chứng việc mở rộng native cho HealthyAir, bổ sung trạm độc lập và chuẩn bị Data Descriptor."
               if is_full_year else "Tiếp tục các lô native liền kề chưa hoàn chỉnh để đạt một năm CMT8.")
    ref_flags=(f" Hồ sơ mở rộng có {n(ext['sentinel_rows'])} giá trị sentinel và "
               f"{n(ext['missing_nominal_hours'])} giờ không có dòng quan trắc." if ext else "")
    docs={
      "EXECUTIVE_SUMMARY.md":f"""# Executive summary

**Dataset đã đóng băng và sẵn sàng dùng cho đồ án.** Bắt đầu từ SQLite {DB} hoặc CSV/Parquet cùng tên.

1. **Quy mô.** Năm nguồn chính thức, bảy vị trí kiểm chứng PM2.5, chín vị trí trong registry Core khi tính cả One Verandah và VVTS. Có 11 biến quan trắc không khí, 10 biến khí tượng và một chất ô nhiễm dự báo chính thức là PM2.5. Có {forecasts} dòng dự báo duy nhất, {labeled} dòng có nhãn và {independent} khóa trạm–giờ đích có nhãn. Các bảng nguồn giữ {air_rows} dòng quan trắc không khí và {weather_rows} dòng khí tượng. Có {tables} bảng vật lý, bao gồm cả bảng dẫn xuất và thăm dò.
2. **Thời gian.** Giờ đích hợp nhất từ {first} đến {last}, trong hai giai đoạn của V1.2. Phần native bao phủ kỳ khởi tạo {days}, lead 12–72 giờ. NOAA chạy bốn kỳ mỗi ngày, bước 3 giờ. CAMS chạy hai kỳ mỗi ngày, bước 1 giờ.
3. **V2 bổ sung.** {fields} field CMT8 đã xác minh. Có {added} khóa mới sau dedup với V1.2. Giao chung native có {n(c['labeled_pairs'])}/{n(c['pairs'])} cặp nguồn ghép với nhãn.
4. **Dùng chính thức.** V1.2, Native Resolution đã nghiệm thu và OpenAQ CMT8 làm continuity track. Giữ split, prediction-level và kết quả ML V1.2.
5. **Thăm dò và nghiên cứu.** AirGradient là so sánh cùng thiết bị; multi-pollutant và AOD là exploratory. {ref}
6. **Sau kỳ thi.** {next_work} Kiểm tra thêm quyền sử dụng nguồn và tính độc lập của quan trắc. Chi tiết nằm trong ROADMAP_AFTER_EXAM.md.
7. **Tình trạng.** Đã đối chiếu CSV, Parquet và SQLite. Có manifest SHA-256 và coverage CSV. Scheduler tiến cứu giữ Disabled.
""",
      "DATASET_RELEASE_REPORT.md":f"""# Báo cáo phát hành HCMC-AirBench Course Release

## Phạm vi

Bảo toàn V1.2 Core với 106.950 dòng dự báo, 84.485 dòng có nhãn, 11.280 khóa trạm–giờ đích có nhãn, 5 nguồn, 7 vị trí kiểm chứng và 10 bảng. Từng CSV và Parquet được sao chép theo checksum V1.2. SQLite mở rộng trên bản sao riêng, giữ 10 bảng Core.

| Nguồn native CMT8 | Init UTC | Bước lead | Run | Field | Dòng có nhãn | Hạn cuối valid |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| NOAA | 00/06/12/18 | 3 giờ | {s['NOAA']['runs']} | {n(s['NOAA']['forecast_rows'])} | {n(s['NOAA']['pairs'])} | {s['NOAA']['last_valid_utc']} |
| CAMS | 00/12 | 1 giờ | {s['CAMS']['runs']} | {n(s['CAMS']['forecast_rows'])} | {n(s['CAMS']['pairs'])} | {s['CAMS']['last_valid_utc']} |

Ngày khóa phạm vi theo init {days}. Lead 12–72 giờ tính cả hai đầu. Mỗi field native có một điểm CMT8. Run gồm nhiều field. Nhãn tại cùng giờ đích có thể ghép với nhiều lead, run và nguồn. Native có {n(audit['native_label_rows'])} lượt ghép và {n(audit['native_unique_labeled_hours'])} giờ nhãn phân biệt.

## Chống trùng và kết quả hợp nhất

Khóa khoa học gồm nguồn, trạm, biến, init UTC và lead. Valid time phải bằng init cộng lead. {overlap} khóa chồng lấp được kiểm tra giá trị, ô lưới và SHA-256. Bảng hợp nhất dùng V1.2 tại các khóa này. Bảng native riêng giữ support đầy đủ của các run. Sau dedup có {forecasts} dòng, trong đó {labeled} có nhãn và {independent} khóa trạm–giờ đích độc lập.

Cặp nguồn yêu cầu cùng trạm, biến, init, valid, lead và nhãn quan trắc chung. Có {n(c['pairs'])} cặp native, trong đó {n(c['labeled_pairs'])} có nhãn.

## Nghiên cứu riêng

{ref} {ext_ref}{ref_flags} Khí tầng thấp, AOD tầng cột, thí nghiệm PM10 và AirGradient không tham gia benchmark PM2.5 chính thức.
""",
      "DATASET_CARD.md":f"""# Dataset card

HCMC-AirBench Course Release phục vụ đồ án Khoa học Dữ liệu và phân tích dự báo PM2.5 hồi cứu ở TP.HCM. Core gồm CMT8 và sáu vị trí HealthyAir thuộc hai giai đoạn. Native chỉ mở rộng CMT8 với kỳ init {days}.

- **Phân tích phù hợp** · độ phủ, kiểm chứng theo nguồn/lead trên nhãn thật, so sánh cặp và bài tập CSDL/ML theo giao thức đã đóng băng.
- **Biến quan trắc không khí** · {', '.join(audit['air_variables'])}.
- **Khí tượng** · {', '.join(audit['weather_variables'])}.
- **Không gian** · đo tại điểm và dự báo tại tâm ô gần nhất. Các trạm có thể dùng chung ô.
- **Nhãn** · OpenAQ giữ vai trò continuity track ở CMT8. Giờ thiếu để null.
- **Availability** · receipt archive phục vụ truy vết thu thập. Chưa đánh giá dự báo tiến cứu.
- **Nguồn thăm dò** · AirGradient và multi-pollutant có vai trò riêng, hồ sơ Lãnh sự quán Mỹ lưu ngoài bản chính thức.
""",
      "DATA_DICTIONARY.md":"""# Từ điển dữ liệu

Schema của Core lưu ở provenance/v1_2_schema.json. Tên, kiểu và khóa của từng bảng bổ sung có trong provenance/release_validation.json.

| Trường | Định nghĩa |
| --- | --- |
| forecast_source, station_id, variable | Nhà cung cấp dự báo, mã deployment, biến chuẩn hóa |
| init_time_utc, valid_time_utc, lead_time_hours | Giờ khởi tạo, giờ đích và lead tính theo giờ. Mọi mốc dùng UTC |
| pm25_forecast, pm25_observed | Giá trị PM2.5 dự báo và quan trắc, µg/m³. Giá trị thiếu lưu null |
| native_units, units | Đơn vị raw và đơn vị chuẩn. CAMS kg m⁻³ nhân 10⁹. NOAA [10^-6g/m^3] tương ứng µg/m³ |
| grid_latitude, grid_longitude | Tọa độ tâm ô được ghép với trạm |
| asset_id, asset_sha256, message_sha256 | ID job ADS hoặc URL NOAA, SHA-256 của asset và của message |
| message_byte_start, message_byte_size | Vị trí trong object gốc NOAA hoặc file kết quả ADS và độ dài message |
| data_track, origin | Bản ghi ưu tiên khi hợp nhất và cách bằng chứng raw/receipt được thu nhận |
| collected_at_utc, available_at_utc | Giờ thu archive có bằng chứng và mốc availability đã quan sát. Thiếu bằng chứng để null |
| forecast_run_id | Ghép nguồn với kỳ init UTC. Một run mang nhiều lead |
| observation_quality_flag, label_present | Cờ quan trắc và chỉ báo có nhãn |
| timebucket_utc | Timestamp do AirGradient báo, giữ nguyên chuỗi provider |
| eligible_period, in_cache, released, status | Phạm vi phục vụ release, hiện diện trong cache đã xác minh và quyết định phát hành |
""",
      "DATASET_SCHEMA.md":f"""# Schema logic

{tables} bảng vật lý có cùng tên trong SQLite, CSV và Parquet. SQLite có ba view đọc trực tiếp.

| Nhóm | Tên |
| --- | --- |
| Core nguyên trạng | {', '.join(audit['core_logical_rows'])} |
| Native | native_forecasts, native_source_manifest, native_expected_actual_coverage, native_daily_coverage, native_core_overlap |
| Tích hợp | course_forecasts, course_forecast_verification, course_paired_model_comparison, course_lead_summary |
| Registry | station_registry, source_registry |
| Exploratory | airgradient_comparison, exploratory_multi_pollutant, exploratory_aod, exploratory_pollutant_availability |
| View | v_course_observations, v_course_labeled_forecasts, v_course_common_labeled |

Bảng course_forecasts và course_forecast_verification dùng khóa forecast_source, station_id, variable, init_time_utc và lead_time_hours. Bảng cặp dùng station_id, variable, init_time_utc, valid_time_utc và lead_time_hours. Dùng bảng course_forecasts để phân tích hợp nhất. Dùng bảng native_forecasts để giữ đầy đủ support từng run của phần mở rộng.
""",
      "QUALITY_VALIDATION_REPORT.md":f"""# Kiểm tra chất lượng

| Tiêu chí | Kết quả |
| --- | --- |
| Expected–actual | Đủ {fields}/{fields} khóa trong phạm vi phát hành {days}. Coverage CSV lưu {n(audit['native_planned_keys'])} khóa dự kiến, với {n(audit['native_verified_keys_including_unreleased'])} khóa đã kiểm chứng kể cả ngoài phạm vi release. |
| Khóa chính | Bảng Core giữ nguyên kiểm chứng V1.2. Bảng mới kiểm tra null, trùng và có PRIMARY KEY trong SQLite. |
| Timestamp | Tất cả khóa tích hợp thỏa init cộng lead bằng giờ đích. Mỗi run đủ lead theo lịch nguồn. |
| Nhãn độc lập | {labeled} lượt ghép dự báo tương ứng {independent} khóa trạm–giờ có nhãn. Các giờ thiếu để null. |
| Đơn vị | Metadata giải mã GRIB và đơn vị PM2.5 hợp lệ. Các proxy nhiều chất giữ trường semantics. |
| Chống trùng | {overlap} khóa trùng Core, {audit['native_core_duplicates_with_value_disagreement']} khác biệt vượt dung sai số, {audit['native_core_duplicates_with_different_message_sha256']} SHA-256 message khác. |
| Nhất quán | Đọc lại toàn bộ bảng bổ sung từ ba định dạng, so sánh giá trị và giá trị thiếu. CSV và Parquet Core khớp checksum gốc. SQLite integrity_check và foreign_key_check đạt. |
| Tài nguyên | Log batch có số kỳ, số field, byte body, số worker và thời gian thực. {resource_note} |

Một phần cache NOAA chỉ còn extraction receipt của lần giải mã trước. Pipeline đối chiếu khóa, checksum, metadata init/valid, vị trí ô và giá trị với V1.2 trước khi tái sử dụng. CAMS phục hồi được lô cuối từ staging đủ message sau lỗi timeout khi đọc metadata. Giờ nhận chưa được xác minh để null.
""",
      "OBSERVATION_LIMITATIONS.md":f"""# Giới hạn trong quan trắc

**CMT8.** Hai feed OpenAQ và AirGradient cùng deployment. Kiểm tra độ nhạy V2 Feasibility từng thử dịch AirGradient +1 giờ, tương quan 0,971 trên 741 cặp và chênh tuyệt đối trung bình 9,066 µg/m³. Course Release giữ nguyên dữ liệu từng feed, để AirGradient ở track đối chiếu và OpenAQ ở continuity track. Chưa xác minh trường raw/corrected hay quy ước cửa sổ của luồng AirGradient provider. [Quy ước OpenAQ](https://docs.openaq.org/using-the-api/dates-datetimes) · [Tài liệu AirGradient](https://www.airgradient.com/documentation/kb/kb-diy-air-quality-parameters)

**Lãnh sự quán Mỹ.** {ref} {ext_ref}{ref_flags} Sentinel, vắng giờ và record thiếu giá trị được gắn cờ riêng. Bằng chứng alias dựa trên tọa độ và các giờ EPA đối chiếu được. Chuỗi này không tạo thêm một trạm chuẩn cùng kỳ CMT8.

**Support.** CMT8 là cảm biến quang học. Cần trạm độc lập cùng kỳ để đánh giá sai khác qua loại thiết bị. Ô mô hình và điểm quan trắc có support khác nhau. Giờ nhận archive theo ngày, Last-Modified, init forecast và giờ đo là các mốc khác nhau.
""",
      "REPRODUCIBILITY.md":f"""# Tái lập và truy vấn

Dùng Python 3.13 và requirements-v12.lock.txt ở source bundle. Chạy từ workspace có V1.2, dữ liệu pilot và thời điểm receipt gốc. ADS cần quyền truy cập hợp lệ trong cấu hình riêng. Các lệnh sau ưu tiên cache theo field và job.

    python -m pip install -r requirements-v12.lock.txt
    python -m course.native NOAA 1 7 --workers 12
    python -m course.native NOAA 8 14 --workers 12
    python -m course.native NOAA 15 21 --workers 12
    python -m course.native NOAA 22 31 --workers 12
    python -m course.native CAMS 1 7
    python -m course.native CAMS 8 19
    python -m course.native CAMS 20 31
    python -m course.reference
    python -m course.reference --healthyair-overlap
    python -m course.expansion NOAA earlier --workers 14
    python -m course.expansion NOAA later --workers 14
    python -m course.expansion CAMS earlier
    python -m course.expansion CAMS later
    python -m course.release --through {through} --include-completed --output data/course_work/replay_candidate

Để khởi tạo batch chưa có dữ liệu sau hạn chạy học phần, dùng --stop-new-after với mốc ISO 8601 có timezone đã chọn. Đường dẫn candidate phải mới. Bộ kiểm tra từ chối ngày chưa đủ khóa của hai nguồn. Các bảng có preview, SHA-256 và source manifest. Checkpoint thô giữ cục bộ trong data/course_work.

    SELECT * FROM v_course_observations WHERE station_id = 'cmt8' LIMIT 20;
    SELECT * FROM v_course_common_labeled WHERE station_id = 'cmt8' LIMIT 20;
    SELECT * FROM course_lead_summary ORDER BY station_id, forecast_source, lead_time_hours;
    SELECT * FROM native_daily_coverage WHERE missing_fields > 0;
""",
      "BENCHMARK_PROTOCOL.md":"""# Giao thức benchmark

Prediction-level, kết quả, paired intervals và split ML V1.2 được giữ nguyên. Train cutoff, giả định delay và mô hình dùng cấu hình V1.2. Tập mới dành cho forecast verification hồi cứu, giữ giá trị raw và nhãn đúng valid time.

Dùng course_paired_model_comparison hoặc v_course_common_labeled để so sánh trên giao cùng init, valid, lead và trạm. MAE trong course_lead_summary là support riêng từng nguồn. Khí tượng giờ đích phục vụ mô tả hồi cứu. AirGradient, dữ liệu tham chiếu riêng và pilot nhiều chất vẫn ở ngoài benchmark ML.
""",
      "CHANGELOG.md":f"""# Changelog

Course Release 2026 kết hợp V1.2 Core và native CMT8 {days}, bổ sung coverage init–lead, provenance asset, registry nguồn/trạm và các bảng phân tích. Quy tắc chống trùng ưu tiên V1.2 và lưu bằng chứng đối chiếu. Track AirGradient và multi-pollutant được gắn exploratory. Lịch sử Lãnh sự quán Mỹ giữ riêng.
""",
      "ROADMAP_AFTER_EXAM.md":f"""# Sau kỳ thi

- {next_work} Dùng checkpoint hiện có và đối chiếu coverage theo kỳ khởi tạo.
- Đánh giá việc mở rộng HealthyAir native, độ ổn định của lưới và thay đổi phiên bản mô hình giữa các kỳ.
- Xác nhận quyền phân phối lịch sử AirNow, cờ QA và trạm chuẩn độc lập cùng kỳ. Xác định raw/corrected và cửa sổ ghi giờ thực tế của hai feed CMT8.
- Tiếp tục các pilot khí, AOD, Data Descriptor và nền tảng nghiên cứu sau khi hoàn tất QC; chỉ công khai khi được chủ dự án đồng ý.
- Nếu đã lỡ warm-up tiến cứu, đăng ký cửa sổ 72 giờ mới trước khi thu thập. Chỉ bật scheduler khi chủ dự án cho phép.
"""
    }
    terms=(ROOT/"docs/v1.2/LICENSE_AND_ATTRIBUTION.md").read_text(encoding="utf-8")
    docs["LICENSE_AND_ATTRIBUTION.md"]=terms+"""
## Course Release

Giữ attribution NOAA/NCEP GEFS-Aerosols và CAMS ECMWF ADS theo sản phẩm trên. Manifest lưu ngày tải nếu có receipt. AirGradient Public Map tại CMT8 ghi công AirGradient và Thomas Versteeg theo CC BY-SA 4.0; giá trị và timestamp gốc được giữ nguyên. Hồ sơ Lãnh sự quán Mỹ/EPA AirNow chỉ giữ trong workspace nghiên cứu riêng. [AirGradient](https://www.airgradient.com/documentation/kb/kb-diy-data-ownership-and-sharing/) · [AirNow International](https://gispub.epa.gov/airnowembassy/) · [AirNow Data Exchange Guidelines](https://docs.airnowapi.org/docs/DataUseGuidelines.pdf)
"""
    for name,content in docs.items():
        cp.write(candidate/"docs"/name,content.encode())
    return list(docs)
