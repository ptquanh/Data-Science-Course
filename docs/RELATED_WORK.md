# Công trình liên quan

Xu và cộng sự (2026) công bố AirQualityBench, gồm 3.720 trạm và sáu chất trong giai đoạn 2021–2025. Benchmark giữ validity mask, phân tích độ phủ không đều và đánh giá trên nhãn quan trắc có thật. Repository ghi đơn vị gốc có thể khác nhau trong cùng chất. GlobalAirBench kế thừa cách đặt bài toán, validity mask và danh sách tọa độ để tìm ứng viên. Bộ course tự lấy dữ liệu từ OpenAQ S3/v3 và Open-Meteo, giữ khóa trạm-giờ truy vấn được bằng SQL, theo dõi độ mới và kiểm tra đơn vị/khả năng ghép cho hai nguồn. [Paper](https://arxiv.org/abs/2605.05854) · [Repository](https://github.com/Star-Learning/AirQualityBench) · [Dataset card](https://huggingface.co/datasets/xuxing123/AirQualityBench)

| Hạng mục | AirQualityBench | GlobalAirBench |
|---|---|---|
| Thời gian và trạm | 2021–2025, 3.720 trạm | Từ đầu 2024 đến watermark của mỗi snapshot, số thực tế ở báo cáo release |
| Nguồn | OpenAQ | Thu thập lại OpenAQ S3 và v3 khi có key, ghép Open-Meteo ERA5; IFS phục vụ rolling |
| Đơn vị | Giá trị theo thang nguồn, đi cùng thống kê và mask | Nồng độ khối lượng chuẩn hóa, lọc đơn vị không quy đổi được, giữ raw |
| Dạng dữ liệu | Tensor HDF5, tọa độ và đồ thị | Parquet với khóa deployment-giờ UTC, SQL view và provenance mỗi chất |
| Thực nghiệm | So sánh các mô hình không gian-thời gian toàn cầu | Giao thức E0–E5 cho ablation khí tượng và local/global, có snapshot split |
| Vận hành | Bộ phát hành benchmark lịch sử | Rolling với watermark thực, forecast interface và rank cửa sổ hoạt động |

Số liệu phủ và độ mới GlobalAirBench được ghi ở [báo cáo bàn giao](../reports/FINAL_STATUS.md).
