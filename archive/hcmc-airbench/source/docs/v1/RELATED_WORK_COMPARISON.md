# Related work và khoảng trống

Tìm kiếm web và đối chiếu DOI, trang nhà xuất bản hoặc tài liệu chính thức, cập nhật 09/12/2026. Các nhóm truy vấn gồm Vietnam Southeast Asia PM2.5 dataset, HCMC WRF PM2.5 forecast, Malaysia CAMS forecast verification, WeatherBench forecast verification, NOAA operational aerosol archive và PM2.5 bias correction temporal latency. Ưu tiên nguồn sơ cấp mô tả cả dữ liệu và thiết kế, gồm các tiền lệ địa phương, khu vực và benchmark quốc tế. Đây là khảo sát có tiêu chí để chốt phạm vi, chưa phải systematic review. “Chưa xác minh” giới hạn trong tài liệu đã đọc.

| Nguồn | Phạm vi và kỳ | Quan trắc và dự báo | Init, valid, lead | Provenance, khả dụng và QC | Đánh giá và tái sử dụng |
|---|---|---|---|---|---|
| HealthyAir | TP.HCM, 2021–2022 | Sáu trạm đo, thêm khí tượng | Quan trắc theo giờ | DOI, phiên bản, thiết bị và điểm đo. Thiếu cờ từng mẫu phút | Data Descriptor, CSV công khai |
| DS108/Kaggle | TP.HCM, 2022–2026 | Chuỗi AQI và lịch sử khí tượng | Khóa giờ tổng hợp | Raw/processed, notebook và một số cờ điền | Phân loại AQI, thiếu bảng kiểm chứng theo lần chạy |
| Truong và cộng sự | Việt Nam, 2012–2020 | Bản đồ PM₂.₅ ngày từ quan sát không gian, đối chiếu mặt đất | Giá trị ngày | Mô tả nguồn và kiểm tra; release-time từng giá trị nằm ngoài scope | Nghiên cứu phơi nhiễm, khác tần suất và biến đích |
| WRF tại TP.HCM | TP.HCM, minh họa trong 2021 | US Diplomatic Post và WRF kết hợp ML | Khung giờ dự báo nêu trong bài | Phương pháp mô hình và trạm; dataset ghép cấp bản tin chưa xác minh | Tiền lệ cho dự báo PM₂.₅ tại chính TP.HCM |
| Kiểm chứng CAMS Malaysia | Malaysia, 2018–2020 | CAMS-GACF và mạng PM₂.₅ theo giờ | Chạy 00/12 UTC, đến 120 giờ | Nêu nguồn và đợt haze; bảng ghép có hash và availability chưa xác minh | Tiền lệ kiểm chứng mô hình toàn cầu tại Đông Nam Á |
| NOAA GEFS / CAMS ADS | Toàn cầu, nhiều năm | Archive forecast khí quyển dạng lưới | Giữ trục forecast gốc | Nguồn và metadata grid/run, thiếu xác minh thời điểm công bố từng bản tin | Người dùng chọn cách ghép trạm và tập nhãn |
| WeatherBench 2 | Toàn cầu, bộ dữ liệu đa năm | Nhiều forecast khí tượng và tham chiếu ERA5 | Init/lead là trục chính | Phiên bản archive và code/giao thức mở | Tiền lệ thiết kế benchmark, nhãn ở lưới khí tượng |
| Hiệu chỉnh ensemble PM₂.₅ tại Mỹ | Mỹ, 06/2012 | Khoảng 500 vị trí, ba mô hình hóa học | Hindcast, thiết kế theo thời gian | Nêu độ trễ đo và lịch chạy là vấn đề vận hành | Tiền lệ hiệu chỉnh bias hồi cứu |
| HCMC-AirBench V1 | TP.HCM, 2021–2022 và 2025–2026 | HealthyAir/CMT8, NOAA, VVTS | Khóa init–valid–lead–station | Hash, byte range, cờ nhãn và ngoại lệ. Availability lịch sử để trống | Split thời gian, tập chung, block bootstrap, nhạy theo độ trễ |

Khoảng trống có thể bảo vệ là bộ tích hợp tại TP.HCM cho phép tái tạo cặp dự báo–quan trắc từ dấu vết bản tin, theo dõi độ phủ nhãn và phân tích hai mạng theo giai đoạn riêng. Dự báo PM₂.₅ ở TP.HCM và đối chiếu forecast toàn cầu ở Đông Nam Á đã có tiền lệ. Để bảo vệ giá trị công bố cần kiểm tra chất lượng cảm biến, đối chiếu mô hình hay kỳ độc lập và phát hành có DOI.

- [HealthyAir](https://doi.org/10.1016/j.dib.2022.108774) · [DS108 Kaggle](https://www.kaggle.com/datasets/kienuit/ho-chi-minh-city-air-quality-dataset-2022-2026) · [Bản đồ PM₂.₅ của Việt Nam](https://doi.org/10.1016/j.scitotenv.2022.159537)
- [WRF tại TP.HCM](https://doi.org/10.4209/aaqr.210108) · [CAMS Malaysia](https://doi.org/10.4209/aaqr.220444)
- [NOAA GEFS](https://registry.opendata.aws/noaa-gefs/) · [CAMS](https://doi.org/10.24381/04a0b097) · [WeatherBench 2](https://doi.org/10.1029/2023MS004019) · [Hiệu chỉnh PM₂.₅](https://pmc.ncbi.nlm.nih.gov/articles/PMC7788047/)
