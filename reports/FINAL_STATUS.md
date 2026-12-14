# Bàn giao GlobalAirBench

Đã đóng băng `releases/course-v1` với **66 trạm**, **25 quốc gia**, **6 châu lục**, **51 thành phố đã xác minh** và **1,707,090 dòng × 84 cột**. PM2.5 hợp lệ có 1,183,193 dòng, tỷ lệ thiếu 30.69%. Parquet 126.33 MiB.

Khung giờ nhãn UTC từ **2024-01-01T00:00:00+00:00** đến **2026-12-13T16:00:00+00:00**.

Git lưu mã GlobalAirBench và bản sao mã HCMC-AirBench đã commit. Dataset, Kaggle và checkout cũ giữ nguyên tại thư mục ban đầu. Archive manifest xác minh 241 artifact cũ bằng SHA-256.

Forecast live có dữ liệu khí tượng ECMWF IFS. OpenAQ v3 hourly vẫn bị chặn vì thiếu `OPENAQ_API_KEY`. Dự báo PM2.5 kiểm tra realtime trả stale khi quan trắc archive đã nhập quá cũ. Smoke replay chạy trên dữ liệu thật ở một origin lịch sử.

Mã pipeline tại `f258408a045a14948e368b30a6a2d557ac7255d2` trên nhánh `feat/globalairbench`. `git.json` trong ZIP review ghi HEAD bàn giao và kiểm chứng trạng thái remote.

[Thu thập](DATA_COLLECTION_REPORT.md) · [Chất lượng](DATA_QUALITY_REPORT.md) · [Độ mới](LIVE_FRESHNESS_REPORT.md) · [Ngân sách](API_BUDGET_REPORT.md) · [Kiểm thử](TEST_REPORT.md)
