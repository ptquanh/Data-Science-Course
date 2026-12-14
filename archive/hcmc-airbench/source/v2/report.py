"""Assemble and verify the internal V2 feasibility package."""

import hashlib
import json
from pathlib import Path
import re
import shutil
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from v2.common import OUT, ROOT, RAW, json_file, sha256

DOCS=ROOT/"docs"/"v2"
FOLDER=ROOT/"reports"/"review_v2_feasibility"
ZIP=ROOT/"HCMC_AirBench_V2_Feasibility.zip"
STATIC=("TEMPORAL_PROVENANCE_SPEC.md","RESEARCH_PLATFORM_ARCHITECTURE.md",
        "RELATED_DATASETS_AND_SYSTEMS.md","V2_ROADMAP.md")
TOP=("station_candidates.csv","pollutant_availability_matrix.csv")
SHARED_SOURCE=("noaa.py","cams_config.py","v1_common.py","sources.py","v11_collector.py","v11_protocol.json",
               "requirements-v12.lock.txt")


def read(name):
    return json.loads((OUT/(name+".json")).read_text(encoding="utf-8"))


def write(name,text):
    (FOLDER/name).write_text(text.strip()+"\n",encoding="utf-8")


def num(x):
    return f"{int(x):,}".replace(",",".")


def numf(x, digits=2):
    return f"{x:.{digits}f}".replace(".",",")


def gas_description(results):
    state=results["gases"]["state"]
    if state=="complete":
        selected=pd.DataFrame(results["multi"]).query("variable in ['o3','no2','so2','co']")
        counts=", ".join(f"{r.variable.upper()} {num(r.usable_pair)}" for r in selected.itertuples(index=False))
        scope=results["gases"]["scope"]
        period="15–17/07/2021" if scope=="three-day main job" else "một init trong ngày 15/07/2021"
        return (f"Đã dẫn xuất {num(results['gases']['converted'])} giá trị CAMS ở lớp 137 ({period}). Có cặp quan trắc theo biến "
                f"{counts}, trên {results['gases']['hours']} giờ đích và {results['gases']['stations']} vị trí. "
                "Đây là đối chiếu thăm dò giữa lớp thấp nhất của mô hình và quan trắc mặt đất. "
                "Giữ nguyên riêng mass mixing ratio, áp suất, nhiệt độ, độ ẩm, hệ số và cờ chuyển đổi.")
    if (OUT/"cams_gas_fast_fields.csv").is_file():
        sample=read("cams_gas_fast_acquisition")
        return (f"Pilot nhỏ đã giải mã {num(sample['decoded_messages'])} trường khí ở level 137 "
                f"và giữ mass mixing ratio gốc. Có {num(results['gases']['native_rows_with_measurement'])} trên "
                f"{num(results['gases']['native_aligned_station_rows'])} dòng trùng khóa với phép đo. Hai phía "
                "giữ nguyên đơn vị khác nhau. Lô nhiệt và ẩm chưa qua xác minh nên chưa đánh giá nồng độ mặt đất.")
    return ("Yêu cầu ADS cho O₃, NO₂, SO₂, CO tại level 137 đã được gửi trong cửa sổ pilot. Tại mốc đóng gói "
            "chưa có trường đã giải mã cho phép báo cáo cặp khí. Điều kiện đề xuất là nhiệt và ẩm cùng lớp, áp suất bề mặt "
            "và hệ số hybrid. Trạng thái từng ADS job lưu riêng.")


def reports():
    ds, stations, stats, live, checked = map(read,("pilot_join_audit","station_discovery_audit",
         "noaa_temporal_acquisition","live_audit","v2_integrity_audit"))
    temporal=ds["temporal"]
    cams=read("cams_temporal_acquisition")
    raw_noaa=stats["index_body_bytes"]+stats["grib_body_bytes"]
    peers=ds["reference"]
    gas=gas_description(ds)
    assert checked["scheduler_state"]=="Disabled"
    write("EXECUTIVE_SUMMARY.md",f"""
# HCMC-AirBench V2 · Tính khả thi mở rộng

**Độ phân giải.** Trên CMT8 tháng 07/2026, CAMS có {num(temporal['cams_hourly'])} giờ dự báo gốc theo bước 1 giờ, trong đó {num(temporal['cams_hourly_labeled'])} giờ có PM₂.₅ quan trắc. Lịch giao với NOAA gốc 3 giờ có {num(temporal['shared_keys'])} khóa, {num(temporal['shared_keys_labeled'])} khóa có nhãn. V1.2 có {num(temporal['v12_target_hours'])} giờ đích khác nhau ở lát CMT8 tháng này và {num(temporal['v12_pair_rows'])} dòng lặp qua lead.

**Trạm.** Khảo sát bản đồ công khai ở hai cửa sổ địa lý chỉ xác minh một vị trí đồng kỳ là CMT8. AirGradient và OpenAQ là hai đường nhận của cùng điểm đo. Hồ sơ Lãnh sự có {num(stations['reference_overlap_sample'])} dòng trong đoạn thử giao với CMT8, 0 giá trị dùng được. VN Air/CEM và PAM Air còn thiếu export cấp trạm, điều khoản và bằng chứng thiết bị/hiệu chuẩn.

**Biến.** PM₁₀ CMT8 tạo 24 cặp thăm dò mỗi nguồn trên tập 3 giờ. PM₂.₅ HealthyAir và nhiệt độ CAMS–VVTS cũng ghép được. Hai mô hình có 144 cặp AOD gần 550 nm chưa đối chứng được bằng quan trắc AOD. {gas}

**Vận hành.** Hai lượt thủ công đã ghi {num(checked['live_check_rows'])} lần kiểm tra và {num(live['revision_count'])} receipt phiên bản. Đã nhận bản tin gần thời điểm chạy từ NOAA, ADS, IEM và AirGradient. OpenAQ V3 hourly trả 401; kho theo ngày chỉ cung cấp receipt tệp. Scheduler vẫn Disabled và không có đánh giá tiến cứu.

V1.2 giữ làm baseline. Audit đối chiếu {num(checked['baseline']['dataset_files'])} checksum dataset V1.2 và manifest byte pilot. Phạm vi hiện là review nội bộ. [Trạm](STATION_DISCOVERY_REPORT.md) · [Độ phân giải](TEMPORAL_RESOLUTION_PILOT.md) · [Biến](MULTI_POLLUTANT_PILOT.md) · [Lộ trình](V2_ROADMAP.md)
""")
    id1=stations["openaq_metadata"]["openaq_7440"]
    equal=peers["historical_equal"]
    shift=stations["cmt8_timestamp_alignment"]
    offsets=" / ".join(numf(v["correlation"],3) for v in shift)
    write("STATION_DISCOVERY_REPORT.md",f"""
# Khảo sát trạm quan trắc TP.HCM

Ưu tiên điểm đo có dữ liệu ở kỳ CMT8 và đủ metadata cho kiểm chứng. Bản đồ AirGradient được kiểm bằng cửa sổ lõi 10,55–11,15°B, 106,35–107,05°Đ và cửa sổ rộng 10,25–11,80°B, 106,25–107,80°Đ. Đây là hai khung khảo sát, phạm vi hành chính và thiết bị offline chưa thể suy ra từ kết quả. Cả hai truy vấn PM₂.₅ công khai trả cùng ID 860. [API AirGradient](https://www.airgradient.com/air-quality-api)

| Nguồn hoặc ứng viên | Kết luận | Hồ sơ thực nghiệm |
|---|---|---|
| OpenAQ CMT8 3276359 · PM₂.₅ sensor 11357424 | Khả thi về nguồn hồi cứu | V1.2 có {num(stations['cmt8_openaq_hourly_july'])} nhãn giờ tháng 7. Metadata nhận dạng AirGradient Open Air O-1PS, 10,78533°B, 106,67029°Đ. V1.2 đã tách giai đoạn One Verandah trước đó theo tọa độ. API v3 yêu cầu key trong lượt thử. Giấy phép V1.2 ghi CC BY 4.0 theo metadata CMT8; kiểm riêng thời kỳ triển khai cũ trước chia sẻ. [Explorer](https://explore.openaq.org/locations/3276359) · [Quyền upstream](https://docs.openaq.org/about/terms) |
| AirGradient CMT8 860 | Khả thi làm feed bổ sung; không khả thi để đếm trạm mới | Tên, chủ đóng góp AirGradient/Thomas Versteeg và tọa độ cùng điểm. Metadata công khai khai CC BY-SA 4.0. Đã tải {num(stations['airgradient_history_rows'].get('pm25_1h',0))} bucket giờ PM₂.₅, {num(stations['airgradient_history_rows'].get('pm10_1h',0))} bucket giờ PM₁₀ và {num(stations['airgradient_history_rows'].get('pm25_15m',0))} bucket PM₂.₅ 15 phút. Tương quan khi cộng 0/+1/−1 giờ vào nhãn bucket là {offsets}. Khác biệt giá trị vẫn đáng kể; chưa dùng feed thay nhãn OpenAQ. Chưa có biên bản hiệu chuẩn độc lập. [Metadata 860](https://map-data.airgradient.com/map/api/v1/locations/860) |
| US Diplomatic Post/OpenAQ 7440 và EPA AirNow HC1010001 | Khả thi lịch sử; không khả thi làm chuẩn đồng kỳ từ hồ sơ đã thử | OpenAQ báo Government Monitor tại {id1['coordinates'][0][0]:.6f}°B, {id1['coordinates'][0][1]:.6f}°Đ, tới 04/03/2025. Bài địa phương mô tả BAM-1020 tại Lãnh sự, 4 Lê Duẩn, giai đoạn nghiên cứu 2016–2021. Đọc {num(stations['reference_overlap_sample'])} dòng tháng 02–03/2025, toàn bộ sentinel −999. Có {num(peers['pilot_overlap_rows'])} giờ trùng CMT8, 0 cặp đủ hai nhãn. Inventory 2026 trả 0 object cho ID này. Pilot EPA năm 2021 lấy {num(stations['epa_pilot_rows'])} dòng; {num(equal)} giá trị trùng OpenAQ trên {num(peers['historical_matched_2021'])} khóa giao, cùng phố và tọa độ. Điều này hỗ trợ nhận dạng hai feed của cùng trạm. OpenAQ không ghi license riêng cho location; cần giữ điều khoản và chất lượng nguồn AirNow. [OpenAQ](https://explore.openaq.org/locations/7440) · [EPA](https://gispub.epa.gov/airnowembassy/) · [Thiết bị](https://aaqr.org/articles/aaqr-23-08-oa-0186) |
| US Diplomatic Post/OpenAQ 2446 | Cần thêm bằng chứng về alias lịch sử | Metadata có sensor ID lịch sử và tọa độ lệch vài chục mét, kỳ dừng gần ngày ID 7440 bắt đầu. Chưa có biên bản di chuyển hoặc hardware crosswalk. Giữ alias khả dĩ và không đếm như một trạm độc lập. [OpenAQ 2446](https://explore.openaq.org/locations/2446) |
| PAM Air | Cần thêm bằng chứng | Tài liệu chính thức mô tả cảm biến vật lý, nguồn bên thứ ba, và thông tin giờ gần nhất. Chưa xác minh đường tải công khai cấp thiết bị cho kỳ pilot hoặc quyền dùng lại. Xin export kèm sơ đồ operator, thiết bị, tọa độ và QC. [PAM Air FAQ](https://pamair.org/en/content-app/faqs/) |
| VN Air và CEM/EnviSoft, SCEM | Cần thêm bằng chứng | Đây là ưu tiên tìm trạm đối chứng, vì hệ thống công bố dữ liệu từ mạng nhà nước và địa phương. Hai trang công bố thử trả lớp xác thực của website trong truy vấn trực tiếp. Trang giới thiệu và VN Air có mô tả mạng, chưa cung cấp cho pilot chuỗi nồng độ có ID, tọa độ và giấy phép. Chưa coi app và portal là hai mạng thiết bị. [VN Air](https://play.google.com/store/apps/details?id=vn.gov.cem.envisoft) · [CEM](https://quantracmoitruong.gov.vn/) · [SCEM](https://scem.org.vn/) |
| HealthyAir v1 | Khả thi hồi cứu | Sáu điểm đã có ở V1.2 và kỳ 2021–2022. Phân tích nhiều biến dùng nhãn công bố v1; không có bằng chứng đồng kỳ CMT8. [Dataset v1](https://doi.org/10.17632/pk6tzrjks8.1) |

Đọc lưới NOAA và CAMS thật tại cả hai vị trí CMT8–Lãnh sự xác nhận chúng ghép vào cùng ô NOAA 10,75°B/106,75°Đ và cùng ô CAMS 10,80°B/106,80°Đ. Thêm một trạm độc lập trong cùng ô vẫn bổ sung phép đo, nhưng duy trì phụ thuộc ở phía dự báo. 

[Ứng viên](station_candidates.csv) · [Biên bản nguồn](evidence/station_source_probes.csv) · [Mẫu OpenAQ–EPA](evidence/reference_historical_alias_overlap.csv) · [Độ lệch bucket CMT8](evidence/cmt8_feed_bucket_comparison.csv)
""")
    write("TEMPORAL_RESOLUTION_PILOT.md",f"""
# Pilot độ phân giải thời gian

**Kết luận.** Khả thi cho PM₂.₅ theo bước gốc CAMS 1 giờ và NOAA 3 giờ. NOAA 1 giờ không khả thi với đúng luồng GEFS-Aerosols 2D đã kiểm. 

Đọc inventory toàn bộ 8 cycle mẫu gồm 00/06/12/18 UTC ở hai ngày 15/07/2021 và 15/07/2026. Mỗi cycle có 41 lead từ 0–120 giờ, bước 3 giờ và có .idx. Form ADS hiện liệt kê 121 lựa chọn 0–120 giờ và init 00/12 UTC cho sản phẩm global. Hướng dẫn ECMWF phân biệt surface theo giờ và các field model/pressure level theo bước 3 giờ. Spec NOAA GCAFS đề xuất thay đổi dòng sản phẩm, nên registry cần phân phiên bản trước khi chạy dài ngày. Các bản tin tải trong pilot mang ngữ nghĩa GEFS-Aerosols và đây là bằng chứng cho cửa sổ thí nghiệm. [NOAA GEFS](https://emc.ncep.noaa.gov/emc/pages/numerical_forecast_systems/gefs.php) · [CAMS field cadence](https://confluence.ecmwf.int/pages/viewpage.action?pageId=216491537) · [NOAA GCAFS thông báo](https://www.weather.gov/media/notification/pdf_2026/pns26-07_GCAFSv1.pdf)

## Thiết kế và độ phủ

Lấy trọn tháng đích UTC 01/07–01/08/2026 tại CMT8. Mỗi giờ lấy đúng một bản chạy 00/12 UTC với lead 12–23 giờ. NOAA chọn 12/15/18/21 giờ. Bản tin tháng có phần init rìa để phủ ngày đầu. Tập lịch giao khớp một-một trên station, init, valid, lead và biến; không nội suy thời gian.

| Tập | Số giờ đích | Dòng hoặc giờ có nhãn | Tỷ lệ giờ có nhãn |
|---|---:|---:|---:|
| CAMS theo giờ | {num(temporal['cams_hourly'])} | {num(temporal['cams_hourly_labeled'])} | {numf(100*temporal['cams_label_fraction'])}% |
| Giao khóa NOAA–CAMS 3 giờ | {num(temporal['shared_keys'])} | {num(temporal['shared_keys_labeled'])} | {numf(100*temporal['common_label_fraction'])}% |
| Lát V1.2 CMT8 tháng 07 cùng hai nguồn | {num(temporal['v12_target_hours'])} | {num(temporal['v12_labeled_target_hours'])} giờ đích, {num(temporal['v12_labeled_pair_rows'])} dòng qua lead | {numf(100*temporal['v12_labeled_target_hours']/temporal['v12_target_hours'])}% |

Hai thiết kế khác lịch và phân bố lead. Số giờ tăng thể hiện khả năng phủ thời gian, chưa phải đánh giá chất lượng dự báo theo cùng bài toán.

## Chi phí đã đo

| Hạng mục | NOAA | CAMS |
|---|---:|---:|
| Trường thực tải/giải mã | {num(stats['fields'])} | {num(cams['decoded_messages'])} gồm biên init |
| Byte GRIB nhận qua HTTP | {num(stats['grib_body_bytes'])} | {num(cams['bytes'])} |
| Body chỉ mục NOAA | {num(stats['index_body_bytes'])} | — |
| Thời gian thu nhận theo đồng hồ | {numf(stats['elapsed_wall_seconds'])} s, {stats['workers']} worker | {numf(cams['elapsed_this_call_seconds'])} s gồm gửi job và chờ ADS |
| Giải mã | {numf(stats['decode_cpu_wall_seconds_sum'])} s cộng trên từng trường | {numf(cams['decode_seconds'])} s cho subset |

NOAA đã nhận {num(raw_noaa)} byte body của index và range. NOAA lưu bản tin trích toàn lưới; CAMS server cắt khung 11,2°B–10,4°B và 106,2–107,2°Đ trước khi trả GRIB nén. Con số không quy đổi trực tiếp giữa hai cách tải hoặc dự báo thay đổi thông lượng mạng lâu dài. 

[Khóa tháng](evidence/temporal_paired_july2026.csv) · [Inventory NOAA](evidence/noaa_cycle_inventory.csv) · [Form CAMS](evidence/cams_catalogue_leads.csv) · [Chi phí NOAA](evidence/noaa_temporal_acquisition.json) · [Chi phí CAMS](evidence/cams_temporal_acquisition.json)
""")
    comparison=ds["gases"].get("request_crosscheck")
    replication=""
    if comparison:
        batch=read("cams_gases_acquisition")
        replication=(f"Đã tải lô ba ngày từ request ADS đã đăng ký. ecCodes xác minh {num(batch['decoded_messages'])} bản tin "
                     f"trong {num(batch['bytes'])} byte, gồm cả phần biên của các init. So với hai lô pilot nhỏ, "
                     f"{num(comparison['identical_message_rows'])}/{num(comparison['station_variable_rows'])} dòng "
                     f"trạm–giờ–biến có SHA-256 bản tin trùng nhau và {num(comparison['identical_native_value_rows'])} "
                     "dòng có giá trị gốc trùng nhau. Áp suất bề mặt, nhiệt độ và độ ẩm dùng khi chuyển đổi đã được "
                     "kiểm cùng khóa và tâm ô. [Đối chiếu hai lần tải](evidence/cams_gas_request_crosscheck.csv) · "
                     "[Biên bản ADS](evidence/cams_gases_acquisition.json)")
    write("MULTI_POLLUTANT_PILOT.md",f"""
# Pilot đa chất ô nhiễm

| Biến | Phép thử thực tế | Kết luận mở rộng |
|---|---|---|
| PM₂.₅ | Trong 15–17/07/2021 tại HealthyAir, mỗi hệ có 144 forecast kiểm chứng và 112 cặp có nhãn. | Khả thi; giữ lịch và nhãn missing. |
| PM₁₀ | AirGradient CMT8 cung cấp 742 bucket giờ tháng 07/2026. Lấy NOAA PMTC total <10 µm và CAMS PM₁₀ bề mặt trong 15–17/07/2026, ghép 24 trên 24 giờ mỗi hệ. Bảng thử cả timestamp bucket gốc và dịch +1 giờ. HealthyAir TSP giữ đại lượng riêng. | Khả thi để mở rộng pilot. Chưa dùng optical PM₁₀ làm chuẩn khi thiếu đối chứng và định nghĩa bucket đã được xác nhận. |
| O₃, NO₂, SO₂ và CO | {gas} HealthyAir cung cấp các khí đã quy chuẩn theo bài báo, và độ cao đo/phương pháp chuyển đổi phải được ghi ở phía quan trắc. | Khả thi cho ghép thăm dò ở lớp thấp nhất khi đã xác minh trường phụ trợ. Cần thêm bằng chứng về khả năng đại diện cho nồng độ sát mặt đất. |
| AOD | 144 cặp dự báo cùng khóa, NOAA total column trong dải 545–565 nm và CAMS total column tại 550 nm. Độ sâu quang học là đại lượng không thứ nguyên. | Khả thi đối chiếu mô hình. Cần một sản phẩm AOD quan trắc có QA và footprint phù hợp để kiểm chứng. PM₂.₅ mặt đất không thay AOD. |
| Khí tượng | CAMS 2 m temperature và IEM VVTS ghép 24 trên 24 giờ trong pilot. CAMS surface pressure được giữ cho nghiên cứu hybrid. | Khả thi trong phạm vi nhiệt độ; biến khác giữ điều kiện theo đại lượng, đơn vị, độ cao và giờ gộp. |

{replication}

Khi chuyển mass mixing ratio sang µg/m³, lớp thấp nhất dùng áp suất full-level từ hai half-level, nhiệt độ ảo từ nhiệt độ và độ ẩm cùng lớp, rồi nhân mật độ khí và hệ số 10⁹. Giá trị gốc, checksum của các trường phụ trợ và cờ lớp đi cùng dòng dẫn xuất. Đánh giá hiệu chuẩn thiết bị đất cần đối chứng riêng. [CAMS global data fields](https://confluence.ecmwf.int/pages/viewpage.action?pageId=216491537) · [Hệ số ECMWF L137](https://confluence.ecmwf.int/spaces/UDOC/pages/108117123/L137%2Bmodel%2Blevel%2Bdefinitions) · [HealthyAir phương pháp](https://doi.org/10.1016/j.dib.2022.108774) · [AERONET tại Việt Nam](https://aeronet.gsfc.nasa.gov/new_web/AERONET_Exchange/2024/ASAE_Abstracts_2024.pdf)

[Ma trận](pollutant_availability_matrix.csv) · [Các dòng ghép](evidence/multi_pollutant_forecast_observation.csv) · [Tổng hợp theo chất](evidence/multi_pollutant_join_summary.csv) · [AOD](evidence/aod_forecast_overlap.csv)
""")


def build():
    FOLDER.mkdir(parents=True,exist_ok=True)
    reports()
    docs=(*STATIC,"EXECUTIVE_SUMMARY.md","STATION_DISCOVERY_REPORT.md","TEMPORAL_RESOLUTION_PILOT.md","MULTI_POLLUTANT_PILOT.md")
    for name in STATIC:
        shutil.copyfile(DOCS/name,FOLDER/name)
    files={name:FOLDER/name for name in docs}
    files.update({name:OUT/name for name in TOP})
    evidence={f"evidence/{path.name}":path for path in OUT.iterdir() if path.suffix in (".csv",".json")}
    for path in (RAW/"cams").glob("*.json"):
        evidence[f"evidence/ads_jobs/{path.name}"]=path
    files.update(evidence)
    files.update({"source/"+name: ROOT/name for name in SHARED_SOURCE})
    files.update({f"source/v2/{file.name}":file for file in (ROOT/"v2").glob("*.py")})
    write("RUN_LOCAL.md","""
# Chạy pilot trong workspace nội bộ

Dùng Python 3.13 và cài source/requirements-v12.lock.txt. Source folder chứa các module dự án; các lệnh dưới đây chạy ở gốc hcmc-airbench với V1.2 có đúng checksum. Các job lịch sử và run logs có timestamp thực nên thay đổi khi tải mới.

1. Chạy python -m v2.stations và python -m v2.source_review để lặp truy vấn discovery và đọc schema công khai.
2. Chạy python -m v2.noaa_pilot inventory, sau đó temporal, multiple và modern_pm10 tương ứng. Raw và checkpoint nằm ở data/v2_work/raw/noaa. Khóa range cùng file index xác minh được trong các receipts.
3. Để tải từ Copernicus, cấu hình ADS credentials riêng tại máy. Chạy python -m v2.cams_pilot với tên temporal, surface, modern_pm10 hoặc gases. Hai lô gas_fast và gas_thermo có cùng init tạo phép thử 4 giờ đích. Đọc checkpoint bằng --status gases gas_fast gas_thermo. Chạy lại thu hồi kết quả pending; chỉ thêm --retry-failed sau khi xác nhận job lỗi và cần gửi lại.
4. Chạy python -m v2.analysis, hoặc --allow-pending-gases khi lô khí chưa sẵn. Chạy python -m v2.collector thủ công nếu cần bằng chứng receipt mới. Lệnh này khởi tạo ledger riêng của V2, không bật lịch.
5. Chạy python -m v2.verify để kiểm byte gốc, lịch, SHA-256 baseline, SQLite và fixture về revision. Chạy python -m v2.report để đóng gói.

Giữ raw ngoài ZIP. Bộ báo cáo chứa mẫu dẫn xuất phù hợp review nội bộ. Giấy phép và attribution theo từng nguồn ghi tại Station Discovery, tài liệu ECMWF và V1.2. CAMS fields are generated using Copernicus Atmosphere Monitoring Service Information 2026. AirGradient data attributed to AirGradient and Thomas Versteeg under CC BY-SA 4.0. AirNow/US Department of State archival data are subject to provider terms and QA caveats. Tái phân phối cần được rà soát và phê duyệt riêng.
""")
    files["RUN_LOCAL.md"]=FOLDER/"RUN_LOCAL.md"
    for file in docs:
        text=(FOLDER/file).read_text(encoding="utf-8")
        assert all(link.startswith("https://") or link in files for link in re.findall(r"\]\(([^)]+)\)",text)),file
    checks={name:sha256(path) for name,path in sorted(files.items())}
    write("REVIEW_MANIFEST.md","# V2 feasibility · SHA-256\n\n"+"\n".join(f"- {h}  {name}" for name,h in checks.items()))
    draft=ZIP.with_suffix(".zip.partial")
    with ZipFile(draft,"w",ZIP_DEFLATED,compresslevel=6) as out:
        for name,path in files.items():
            assert name.endswith((".md",".csv",".json",".py",".txt")) and not Path(name).name.startswith(".")
            out.write(path,name)
        out.write(FOLDER/"REVIEW_MANIFEST.md","REVIEW_MANIFEST.md")
    with ZipFile(draft) as out:
        assert out.testzip() is None
        assert all(hashlib.sha256(out.read(name)).hexdigest()==digest for name,digest in checks.items())
    draft.replace(ZIP)
    for name, path in files.items():
        target = FOLDER/name
        if path != target:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path,target)
    print(f"{ZIP.name}: {len(files)+1} entries, {ZIP.stat().st_size:,} bytes, SHA-256 {sha256(ZIP)}",flush=True)


if __name__=="__main__":
    build()
