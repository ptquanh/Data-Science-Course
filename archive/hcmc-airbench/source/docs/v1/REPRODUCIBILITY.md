# Tái lập

Chạy từ thư mục HCMC-AirBench trong checkout có dữ liệu. Bản ZIP review mang tài liệu, code, cấu hình, preview, kết quả và minh chứng nhỏ. Để tính lại toàn bộ cần releases/v0.1/data hoặc dựng lại dữ liệu gốc theo README của repo. Phần raw và cache được giữ tách khỏi release.

```powershell
python -m pip install -r requirements-v1.txt
python freeze_v01.py
python audit_sources_v1.py probes
python audit_sources_v1.py grib
python monitor_availability.py --hours-back 18
python science_v1.py
python benchmark_v1.py
python release_v1.py
python notebook_v1.py
python package_v1.py
```

Notebook có thể tái tính cả science và ML khi đặt biến HCMC_AIRBENCH_REBUILD=1. Giao thức và seed lưu trong benchmark_protocol.json. Dùng cùng input v0.1 đã có SHA-256 và kiểm tra manifest song song với kết quả. Rebuild có thể thay đổi các timestamp ghi log và thời gian chạy. Bảng dữ liệu lịch sử không đổi dữ liệu raw. Khi chạy khoản kiểm tra ecCodes cần thư viện native hoặc wheel có sẵn native cho nền tảng. Windows đã dùng ecCodes 2.50.1 và rasterio 1.5.2.

Thử SQL trong SQLite. File sql/v1_examples.sql có JOIN qua trạm và nguồn, GROUP BY, subquery, thống kê missing, ngoại lệ và đối chiếu ensemble tương thích. Câu cuối trả tập rỗng hợp lệ khi chưa có CAMS.

Polling dùng SQLite ghi nhận per-message, checkpoint cache, và retry HTTP. Có thể chạy định kỳ từ Task Scheduler hoặc truyền --interval-minutes 10 cho script. first_success_utc là thời điểm nhóm tải thành công, một cận trên cho lúc đối tượng khả dụng qua endpoint. HTTP 404 trước đó là một lần thăm dò, chưa đủ để suy ra giờ công bố chính thức. Tùy chọn --cmt8-days 7 ghi nhận lần nhận tệp OpenAQ theo ngày. Timestamp của tệp ngày chưa chứng minh trễ theo từng số đo. Cửa sổ đích tiến cứu dự kiến 10/12/2026–09/03/2027 UTC, khóa dữ liệu và cấu hình mô hình trước khi chấm. [Cấu hình tiến cứu](config/prospective_protocol.json)

## Mở quyền CAMS

1. Đăng nhập vào Atmosphere Data Store. Mở tab Download của đúng bộ CAMS Global Atmospheric Composition Forecasts và chấp nhận giấy phép.
2. Tại trang How to API, lấy token cá nhân. Lưu hai dòng cấu hình trong %USERPROFILE%\.cdsapirc, dùng URL https://ads.atmosphere.copernicus.eu/api và key của tài khoản. Không gửi token qua chat hoặc Git.
3. Cài cdsapi và chạy python sources.py --download-cams. Hậu xử lý phải xác minh đơn vị/mốc thời gian và ghép cùng trạm, init, valid, lead. Chỉ mở rộng sau khi giao tháng 08/2026 đủ bằng chứng.

[Cấu hình API](https://ads.atmosphere.copernicus.eu/how-to-api) · [Dataset CAMS](https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts?tab=download)
