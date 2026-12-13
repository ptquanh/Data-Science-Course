# HCMC-AirBench

## V1.2 · Dataset hợp nhất NOAA và CAMS

- [ZIP nộp đồ án](HCMC_AirBench_Final_Project_Review.zip), [tóm tắt](reports/review_v1_2/EXECUTIVE_SUMMARY.md) và [báo cáo tiếng Việt](reports/review_v1_2/FINAL_PROJECT_REPORT.md).
- [Dataset đầy đủ](releases/v1.2/), [dashboard ngoại tuyến](releases/v1.2/dashboard.html), [notebook](releases/v1.2/SCIENTIFIC_VALIDATION_V1_2.ipynb) và [SQL](sql/v12_examples.sql).
- [Audit tái lập](reports/review_v1_2/REPRODUCIBILITY_AUDIT.md), [điều khoản theo nguồn](docs/v1.2/LICENSE_AND_ATTRIBUTION.md) và [vận hành tiến cứu](docs/v1.2/OPERATIONS_GUIDE.md). Collector vẫn tạm ngưng theo cấu hình phát hành.
- [ZIP review V1.1](HCMC_AirBench_Review_V1_1.zip) và V1.0 được giữ theo phiên bản.

## Scientific Dataset V1

- [Hồ sơ review](reports/review_v1/EXECUTIVE_SUMMARY.md) và [ZIP review](HCMC_AirBench_Review_V1.zip).
- [CSV / Parquet / SQLite](releases/v1.0/) và [snapshot v0.1](releases/v0.1/snapshot.json).
- [Notebook kiểm chứng](notebooks/SCIENTIFIC_VALIDATION_V1.ipynb) và [hướng dẫn tái lập](docs/v1/REPRODUCIBILITY.md).

Bộ dữ liệu kiểm chứng dự báo PM₂.₅ tại TP.HCM theo lần khởi tạo, giờ đích, hạn dự báo và trạm. Pipeline Python chạy trên CPU. HTML được tạo từ các CSV địa phương và mở được ngoại tuyến.

## Chạy lại trong PowerShell

Chạy trong thư mục này. Ngày kết thúc ở các lệnh NOAA là ngày loại trừ, theo UTC.

```powershell
python -m pip install -r requirements.txt
python sources.py

# Đọc logs/noaa-august.json để kiểm tra pilot trước khi tải diện rộng.
python noaa.py 2026-08-01 2026-09-01 august
python noaa.py 2025-09-01 2026-09-01 modern
python noaa.py 2021-03-01 2021-03-08 historical-pilot
python noaa.py 2021-02-23 2022-06-22 historical
python noaa.py 2025-02-12 2025-09-01 modern-early
python noaa.py 2026-09-01 2026-12-05 modern-late

python build.py
python validate.py --check-extreme-grib
python render_dashboard.py
python audit_ds108.py
```

Mỗi lần chạy NOAA kiểm tra cache theo giờ khởi tạo và hạn. Chạy lại cùng lệnh để thử lại các yêu cầu lần trước lỗi. Các cache chứa SHA-256 của bản tin, chỉ mục, metadata GRIB và mẫu điểm. Khi thay tọa độ hoặc thuật toán lấy mẫu, tạo phiên bản thư mục cache mới. Log theo pha lưu số byte GRIB thực tải, thời gian, cache hit và lỗi theo từng cặp giờ đích–hạn. Thư mục data/raw/noaa giữ bản tin đầu mỗi pha nếu pha tải bản tin đó lần đầu. Lịch sử OpenAQ có thể bổ sung sau mỗi lần chạy. Build giới hạn các kỳ nghiên cứu của lần xuất này và báo cáo độ phủ đến ngày 04/12/2026. Để dùng lại dữ liệu pilot địa phương có thể chạy `python sources.py --reuse <thư-mục-pilot>`. UTC là khóa ghép.

## CAMS ADS

Đăng nhập ADS, chấp nhận giấy phép trên tab Download và lấy token cá nhân ở mục **How to API**. Lưu cấu hình trong tệp `.env` cạnh `v11_cams.py` theo mẫu dưới đây. Git bỏ qua tệp này. Nếu chưa đặt token trong `.env`, script vẫn đọc biến môi trường ADS hoặc `.cdsapirc`. [Thiết lập CDS API](https://ads.atmosphere.copernicus.eu/how-to-api) · [CAMS Global Atmospheric Composition Forecasts](https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts?tab=download)

```dotenv
CDSAPI_URL=https://ads.atmosphere.copernicus.eu/api
CDSAPI_KEY=
```

```powershell
python -m pip install 'cdsapi>=0.7.7,<1'
python v11_cams.py --download
```

Sau khi có GRIB, cần xác minh biến và đơn vị, giải mã thời gian khởi tạo và thời gian đích, đồng vị trí ô lưới CAMS và ghép theo `data/processed/cams_august_candidate_keys.csv`. Phiên này chưa có GRIB CAMS để kiểm tra bước giải mã.

## Đầu ra

- [Dashboard HTML](dashboard.html)
- [Báo cáo nghiên cứu và khả thi](reports/DATASET_FEASIBILITY_AND_RESEARCH_REPORT.md)
- [Tóm tắt để trao đổi với giảng viên](reports/EXECUTIVE_SUMMARY.md)
- [Kiểm tra bản tái lập đối với DS108](logs/ds108-comparison.json)
- Dữ liệu gốc trong `data/raw/`, cache trong `data/cache/`, bảng ghép và chỉ số trong `data/processed/`.

Phạm vi chia sẻ và yêu cầu attribution theo từng nguồn được ghi trong báo cáo. Dashboard HTML chứa các giá trị từ CSV đã xử lý.
