# Changelog

## V2 post-audit hardening · 12/12/2026

- Tích hợp checkpoint kiểm chứng theo job CAMS và theo field NOAA, ghi bền và giữ lịch sử các lỗi hoặc revision.
- Thêm kiểm thử gián đoạn liên tiến trình và quy trình recovery. Xem [báo cáo kiểm chứng](docs/v2_hardening/SYSTEM_VALIDATION_REPORT.md).
- Giữ nguyên các bản release đã đóng băng và trạng thái scheduler tiến cứu.

## v1.0 · 09/12/2026

- Đóng băng và kiểm chứng checksum của v0.1. Giữ nguyên raw và các lô NOAA gốc, lưu mã của lần tạo v0.1.
- Giữ số đo và dự báo kế thừa. Thêm trạng thái nhãn, vai trò thời tiết ở giờ đích, cột mốc thu thập lịch sử để trống, độ phủ theo hạn và benchmark splits.
- Thêm xuất CSV, Parquet và SQLite có khóa, kiểm tra khóa ngoại, manifest checksum, từ điển và attribution.
- Kiểm tra lại ngoại lệ tháng 03/2021 bằng ecCodes. Thêm phân tích độ nhạy ô lưới, ngoại lệ, và khoảng tin cậy theo khối ngày.
- Chạy benchmark hồi cứu CMT8 với NOAA, bốn baseline, ba mô hình CPU, ablation và ba giả định độ trễ. HealthyAir giữ vai trò kiểm chứng lịch sử riêng.
- Thêm script và ledger xác minh lần nhận đầu cho dữ liệu NOAA mới, chưa chứng minh mốc phát hành lịch sử.
- CAMS ADS trả 401, tiếp tục lưu trạng thái và schema dự kiến.

## v0.1 · Đóng băng ngày 09/12/2026

Snapshot pipeline feasibility ngày 08/12/2026 gồm NOAA, HealthyAir, OpenAQ và IEM. Các bảng nguồn, log, sơ đồ schema và checksum nằm trong releases/v0.1. Raw, cache GRIB trích và pilot giữ tại đường dẫn gốc được chỉ ra trong snapshot.
