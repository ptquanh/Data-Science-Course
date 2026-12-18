# 📘 Cổng Tài Liệu Kỹ Thuật — GlobalAirBench

> ⬅️ [Quay lại trang chủ Repository](../README.md)

Tài liệu kỹ thuật của hệ thống **GlobalAirBench** được tổ chức gọn thành hai nhóm chính ngay trong `docs/`: [`guides/`](./guides/) (kiến trúc, nguồn dữ liệu & vận hành) và [`reports/`](./reports/) (báo cáo kiểm định, ngân sách API & bàn giao milestone).

---

## 1. Kiến trúc & Dữ liệu cốt lõi (`docs/guides/`)

| Tài liệu | Nội dung chính |
| :--- | :--- |
| [ARCHITECTURE.md](guides/ARCHITECTURE.md) | Sơ đồ luồng xử lý từ tìm kiếm trạm OpenAQ, ghép ERA5, lưu trữ atomic đến sinh snapshot và dự báo. |
| [DATA_SOURCES.md](guides/DATA_SOURCES.md) | Mô tả chi tiết các nguồn dữ liệu: OpenAQ S3, OpenAQ API v3, Open-Meteo ERA5, ECMWF IFS. |
| [DATA_COLLECTION.md](guides/DATA_COLLECTION.md) | Hướng dẫn thu thập lại dữ liệu, biến môi trường và cấu hình collector. |
| [DATA_DICTIONARY.md](guides/DATA_DICTIONARY.md) | Định nghĩa schema, kiểu dữ liệu, đơn vị đo và quy ước các cột đặc trưng. |
| [GLOBALAIRBENCH_V2_NGUON_DU_LIEU.md](guides/GLOBALAIRBENCH_V2_NGUON_DU_LIEU.md) | Đối chiếu 28 đặc trưng, mốc thời gian UTC và quy trình ghép nguồn trên bản V2 (5,82 triệu giờ-trạm). |
| [ATTRIBUTION.md](guides/ATTRIBUTION.md) | Nguồn gốc, trích dẫn học thuật và điều khoản giấy phép dữ liệu (CC BY 4.0, ODC-BY, UK OGL, MIT). |

---

## 2. Mở rộng, Vận hành & Thực nghiệm (`docs/guides/`)

| Tài liệu | Nội dung chính |
| :--- | :--- |
| [GLOBAL_EXPANSION.md](guides/GLOBAL_EXPANSION.md) | Quy trình mở rộng độ phủ địa lý toàn cầu (465 trạm quan trắc / 26.715 địa điểm catalog). |
| [EXTENDED_HISTORY.md](guides/EXTENDED_HISTORY.md) | Quy trình thu thập lịch sử mở rộng (cửa sổ huấn luyện 1, 2, 4 và 6 năm) và đường cong học tập. |
| [LIVE_UPDATE.md](guides/LIVE_UPDATE.md) | Cơ chế cập nhật gần thời gian thực (Rolling Dataset) và con trỏ `current.json` atomic. |
| [EXPERIMENT_PROTOCOL.md](guides/EXPERIMENT_PROTOCOL.md) | Giao thức chia tập, metric đánh giá và tiêu chuẩn thực nghiệm dự báo PM2.5. |
| [RECOMMENDATION_DESIGN.md](guides/RECOMMENDATION_DESIGN.md) | Thiết kế giao diện khuyến nghị cửa sổ thời gian ít ô nhiễm (Time Recommendation). |
| [KNOWN_LIMITATIONS.md](guides/KNOWN_LIMITATIONS.md) | Các giới hạn hiện tại về độ phủ trạm, độ trễ cảm biến và dữ liệu thiếu. |
| [RELATED_WORK.md](guides/RELATED_WORK.md) | Tổng quan và đối chiếu với các công trình chuẩn mực liên quan (AirQualityBench, v.v.). |

---

## 3. Báo cáo kiểm định & Bàn giao (`docs/reports/`)

| Báo cáo | Nội dung |
| :--- | :--- |
| [FINAL_STATUS.md](reports/FINAL_STATUS.md) | Tổng hợp trạng thái bàn giao cuối cùng và chỉ mục snapshot. |
| [COURSE_V11_FINAL_STATUS.md](reports/COURSE_V11_FINAL_STATUS.md) | Trạng thái đóng băng bộ dữ liệu huấn luyện/đánh giá **Course Release v1.1**. |
| [COURSE_V11_DATA_QUALITY_AUDIT.md](reports/COURSE_V11_DATA_QUALITY_AUDIT.md) | Kiểm toán chất lượng dữ liệu, ngoại lai và độ hợp lệ đơn vị trên v1.1. |
| [COURSE_V11_S3_API_RECONCILIATION.md](reports/COURSE_V11_S3_API_RECONCILIATION.md) | Đối soát xung đột và chồng lấn giữa OpenAQ S3 và OpenAQ API v3. |
| [COURSE_V11_API_BUDGET.md](reports/COURSE_V11_API_BUDGET.md) · [API_BUDGET_REPORT.md](reports/API_BUDGET_REPORT.md) | Thống kê ngân sách request API khi thu thập. |
| [COURSE_V11_CHANGELOG.md](reports/COURSE_V11_CHANGELOG.md) | Nhật ký thay đổi từ bản Course v1 lên v1.1. |
| [GLOBAL_EXPANSION_20261214.md](reports/GLOBAL_EXPANSION_20261214.md) | Báo cáo bàn giao mốc mở rộng địa lý toàn cầu. |
| [EXTENDED_HISTORY_20261214.md](reports/EXTENDED_HISTORY_20261214.md) | Báo cáo bàn giao mốc Extended History kèm kết quả learning curve. |
| [DATA_COLLECTION_REPORT.md](reports/DATA_COLLECTION_REPORT.md) · [DATA_QUALITY_REPORT.md](reports/DATA_QUALITY_REPORT.md) | Báo cáo thu thập và kiểm soát chất lượng dữ liệu ban đầu. |
| [LIVE_FRESHNESS_REPORT.md](reports/LIVE_FRESHNESS_REPORT.md) | Kiểm tra độ tươi mới dữ liệu trên luồng Rolling. |
| [COURSE_V11_TEST_RESULTS.md](reports/COURSE_V11_TEST_RESULTS.md) · [TEST_REPORT.md](reports/TEST_REPORT.md) | Kết quả kiểm thử pipeline và tích hợp. |

---

## 4. Sản phẩm Đồ án cuối kỳ (`deliverables/`)

- [Tổng quan bản nộp GlobalAirBench](../deliverables/README.md)
- [Báo cáo đồ án đầy đủ (PDF)](../deliverables/GlobalAirBench_Full_Report.pdf)
- [Tài liệu bàn giao bộ slide EDA](../deliverables/eda/HANDOFF_EDA_SLIDES.md)
