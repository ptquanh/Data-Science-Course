# HCMC-AirBench V1.0

Kiểm chứng hồi cứu và hiệu chỉnh dự báo PM₂.₅ tại TP.HCM. Kỳ chính gồm CMT8 từ 01/09/2025 đến 31/08/2026 UTC. CMT8 mở rộng có giờ đích từ 12/02/2025 đến 04/12/2026. HealthyAir gồm sáu trạm trong cửa sổ 23/02/2021–21/06/2022, phân tích riêng. Sân bay VVTS cung cấp khí tượng. One Verandah có mã riêng vì là lần triển khai AirGradient trước CMT8.

V1 giữ 71.300 dòng dự báo NOAA tại bảy trạm, 56.400 dòng có đối chứng, tương ứng 11.280 khóa trạm–giờ. Một khóa có năm hạn 12, 24, 36, 48 và 72 giờ. Sáu trạm HealthyAir chỉ phủ hai ô lưới NOAA 0,25°. Dòng có chung nhãn hoặc ô lưới có thể phụ thuộc nhau.

Dùng cho kiểm tra độ phủ, phân tích độ nhạy không gian, đánh giá dự báo và hiệu chỉnh đơn giản. Benchmark dùng model initialization làm giờ quyết định giả định. Kỳ đánh giá đã xuất hiện trong EDA. CMT8 dùng cảm biến chưa xác minh hiệu chỉnh tại chỗ. HealthyAir thiếu cờ từng mẫu phút. Khí tượng tại giờ đích dùng hậu kiểm. CAMS chưa có quyền tải.

[Schema](DATASET_SCHEMA.md) · [Từ điển](DATA_DICTIONARY.md) · [Quyền sử dụng](LICENSE_AND_ATTRIBUTION.md) · [Tái lập](REPRODUCIBILITY.md)
