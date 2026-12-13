# HCMC-AirBench V1.2

**Đồ án môn Khoa học Dữ liệu · Xây dựng dataset kiểm chứng dự báo PM₂.₅ tại Thành phố Hồ Chí Minh**

## Tóm tắt

Đồ án xây dựng một bộ dữ liệu có thể kiểm toán để đối chiếu dự báo chất lượng không khí từ NOAA GEFS-Aerosols và CAMS với quan trắc tại TP.HCM. Bản V1.2 hợp nhất 106.950 dòng dự báo từ hai hệ, 35.650 khóa ghép trực tiếp và 28.085 cặp có nhãn. Dữ liệu giữ thời gian, phép đo thiếu, mã nguồn, byte range và checksum. Trên cặp cùng khóa, NOAA có MAE thấp hơn tại CMT8 và CAMS có MAE thấp hơn tại HealthyAir. Benchmark bổ sung cho thấy Random Forest chỉ dùng lịch đạt MAE 7,20 µg/m³ ở fixed test CMT8 đã xem. Kết quả tách biệt đánh giá dữ liệu, mô hình và điều kiện triển khai.

## 1. Bài toán và đơn vị phân tích

Câu hỏi chính là liệu có thể tái lập một phép kiểm chứng PM₂.₅ đa nguồn với cùng vị trí, giờ đích và hạn dự báo hay không. Đơn vị dự báo là vị trí, hệ dự báo, giờ khởi tạo, hạn và biến. Giờ đích được tính bằng giờ khởi tạo cộng hạn. Đơn vị quan trắc dùng để đếm nhãn là vị trí, giờ đích và biến. Cùng một số đo PM₂.₅ có thể xuất hiện ở năm hạn và ở cả hai hệ. Vì vậy, 84.485 dòng long có nhãn chỉ tham chiếu 11.280 nhãn trạm–giờ khác nhau. 28.085 cặp ở bảng wide dùng 5.617 nhãn trạm–giờ khác nhau. Ngay cả các nhãn trạm–giờ riêng cũng có thể phụ thuộc theo thời gian hoặc vị trí.

| Nguồn | Đối tượng được sử dụng | Số bản ghi theo bảng |
|---|---|---:|
| HealthyAir v1 | Quan trắc không khí của sáu vị trí, giai đoạn lịch sử 2021–2022 | 420.384 |
| OpenAQ | Quan trắc AirGradient, tách hai đợt triển khai CMT8 và One Verandah | 83.986 |
| IEM | Khí tượng METAR sân bay Tân Sơn Nhất, mã VVTS | 486.794 |
| NOAA | Dự báo PM₂.₅ bề mặt GEFS-Aerosols, ô gần nhất | 71.300 |
| CAMS | Dự báo PM₂.₅ bề mặt từ ADS, lịch giao với NOAA | 35.650 |

Các dòng quan trắc có thể là nhiều biến trên một giờ hoặc vị trí trong lịch có giá trị thiếu. One Verandah và VVTS xuất hiện trong danh mục trạm. Bảy vị trí đánh giá dự báo gồm CMT8 và sáu trạm HealthyAir. [Dataset Card](DATASET_CARD.md) · [Ghi nguồn](LICENSE_AND_ATTRIBUTION.md)

## 2. Quy trình Khoa học Dữ liệu

### Thu thập, chuẩn hóa và provenance

Các đầu vào là V1.0 và V1.1 đã có checksum. NOAA dùng GRIB lưu trữ, đọc chỉ mục để lấy bản tin theo byte range. CAMS dùng bảy lô từ ADS đã xác minh 11.510 bản tin. V1.2 hợp nhất các điểm trích đã công bố trong workspace. HealthyAir dùng giờ dân sự Việt Nam trước khi đổi sang UTC. Quan trắc OpenAQ giữ mã nguồn, mã cảm biến khi có và cờ theo bản chuẩn hóa đã khóa. PM₂.₅ dự báo được lưu bằng µg/m³. Khí tượng được lưu theo từng đại lượng và đơn vị.

Giá trị ô gần nhất là phép trích chính. NOAA có giá trị song tuyến tính của V1.0 làm biến tham khảo. Bảy vị trí ghép vào một tâm CAMS (10,80°B, 106,80°Đ). Hai tâm NOAA có cùng vĩ độ 10,75°B và kinh độ 106,50°Đ hoặc 106,75°Đ. Kiểm tra này được làm trên các tọa độ trong bảng dự báo và có thể lặp lại bằng SQL. Tọa độ tâm, phương pháp trích và độ phân giải danh nghĩa được lưu ở cấp nguồn. Cùng ô CAMS và cùng bản tin cho cùng giá trị ở các trạm được trích. Thiết kế này giới hạn khả năng diễn giải khác biệt không gian ở quy mô trạm.

### Cấu trúc, ghép khóa và chất lượng

Bảng dài forecast_verification giữ từng dự báo theo nguồn, kèm giá trị quan trắc, cờ nhãn và liên kết tới tệp hoặc bản tin. Bảng rộng paired_model_comparison giữ một NOAA và một CAMS trên mỗi bộ khóa cùng vị trí, init, valid, lead và biến. Chỉ các init 00/12 UTC và hạn 12, 24, 36, 48, 72 giờ thuộc lịch ghép. Giữ đủ 35.650 khóa tương thích, trong đó 7.565 chưa có nhãn. NOAA có 14.900 dòng thiếu nhãn trên toàn lịch. Dòng thiếu nhãn giữ null, sai số chỉ được tính khi có số đo. Bảng chất lượng cho phép xem số dự kiến, số báo, số sử dụng được, cờ và coverage theo tháng, nguồn, trạm, biến và hạn.

Ở cấp dữ liệu, kiểm tra khóa không null và không trùng, liên kết khóa ngoại, phép tính valid, nhất quán nhãn trạm–giờ, ghép một-một, offset và checksum. Ở cấp phương pháp, tách tập train, validation và test theo thời gian. Mốc cắt đặc trưng dùng init trừ độ trễ giả định; embargo tập train là 78 giờ. Các thời điểm lấy khí tượng, PM₂.₅ lịch sử và residual phải nằm trước hoặc đúng mốc cắt. Khí tượng tại giờ đích dành cho mô tả. Thời điểm phát hành forecast lịch sử được giữ null; thời điểm tải một lô CAMS ghi nhận thao tác tải của nhóm.

## 3. Đánh giá dự báo vật lý

| Tập cặp có nhãn | Số cặp | MAE NOAA | MAE CAMS | CI 95% cho CAMS − NOAA |
|---|---:|---:|---:|---:|
| CMT8 toàn kỳ | 6.345 | 11,59 | 12,72 | [0,31, 2,14] |
| HealthyAir | 21.740 | 22,33 | 10,72 | [−20,00, −6,42] |
| HealthyAir, cả hai giá trị dự báo ≤500 | 21.694 | 18,14 | 10,71 | — |

Đơn vị MAE là µg/m³. Mẫu bootstrap ghép cặp theo khối ngày giữ các hạn và trạm trong cùng ngày, với khối chính 7 ngày và độ nhạy 3/14 ngày. Trên HealthyAir, bỏ 46 cặp theo ngưỡng cố định làm RMSE NOAA thay đổi từ 110,64 xuống 25,71 µg/m³. Kết quả MAE cùng chiều sau lọc. Hai mạng đo thuộc giai đoạn khác nhau và có công cụ, mức phủ, vị trí và điều kiện khác nhau. Đối chiếu xác nhận thứ tự MAE trên các lát này. Dữ liệu hiện có không xác định nguyên nhân hoặc thứ tự hiệu năng phổ quát. [Chỉ số theo lead](cams_noaa_metrics.csv) · [Độ nhạy](healthyair_sensitivity.csv)

## 4. Benchmark và thực nghiệm ablation

Chỉ số chính là sai số tuyệt đối trung bình. Bản xuất còn có RMSE, sai số tuyệt đối trung vị, bias, tương quan Pearson và Spearman. Coverage là tỷ lệ dòng có dự báo trong số dòng có nhãn trên tập đủ điều kiện; chỉ số dựa trên giao đủ năm lead và mô hình trong từng suite. Các thiết kế gồm fixed validation, fixed test và rolling-origin tháng. Độ trễ giả định lần lượt 1, 3, 6 giờ.

RF_TIME_ONLY học trực tiếp PM₂.₅ từ sin/cos giờ trong ngày và sin/cos ngày trong năm theo giờ Việt Nam. Mô hình dùng 100 cây, độ sâu tối đa 8, tối thiểu 20 mẫu mỗi lá và seed 138, theo V1. Nó không nhận lead, NOAA, CAMS, PM₂.₅ lịch sử, khí tượng hoặc residual. Vì đặc trưng chỉ từ giờ đích, các lead cùng giờ có cùng dự báo trong một fold. Fit dùng cùng các dòng có nhãn đủ điều kiện và embargo như V1.1 core. Đây là bổ sung trên kỳ hồi cứu đã xem; không chọn lại siêu tham số.

| Mô hình · V1.1 core, độ trễ 3 giờ | Fixed test | Rolling-origin gộp |
|---|---:|---:|
| RF_TIME_ONLY | **7,20** | **7,20** |
| RF_NO_GRID, lịch và dữ liệu lịch sử | 7,45 | 7,35 |
| RF_TIME_NOAA, lịch và NOAA | 7,57 | 7,89 |
| M2, Random Forest residual đầy đủ | 8,22 | 8,12 |
| Seasonal Naive | 9,55 | 9,55 |

So sánh trên 363 giờ đích chung của fixed test. RF_TIME_ONLY thấp hơn Seasonal Naive 2,35 µg/m³ (CI 95% [−3,02, −1,41]) và thấp hơn M2 1,01 µg/m³ (CI [−1,48, −0,47]). Chênh với RF_NO_GRID là −0,24 µg/m³ (CI [−0,45, 0,06]). CI mô tả độ bất định trên kỳ hồi cứu đã xem và chưa hiệu chỉnh nhiều phép thử.

- **NOAA.** So sánh direct RF có và không NOAA với các đặc trưng lịch sử giống nhau cho chênh −0,06 µg/m³ (CI [−0,16, 0,06]). Việc thêm NOAA trong cặp này chưa cho thấy lợi ích rõ. RF_TIME_NOAA học residual nên chênh với RF_TIME_ONLY còn phụ thuộc cách học.
- **PM₂.₅ lịch sử, khí tượng, residual.** Trên fixed test ba giờ, chuỗi RF_TIME_NOAA → RF_PLUS_AIR → RF_PLUS_MET → M2 có MAE 7,57 → 7,94 → 7,95 → 8,22. Các nhánh bỏ từng nhóm cũng được lưu. Hướng và độ lớn của thay đổi phụ thuộc cấu hình và thiết kế rolling. Bảng ablation hỗ trợ đối chiếu trên cùng khóa, với các số so sánh theo từng lead và độ trễ.
- **CAMS.** Suite ghép CAMS có 184 giờ đích chung trong fixed test ba giờ. RF M2_pair và M4 có MAE 7,63 và 7,86 (chênh +0,24, CI [−0,09, 0,70]). Ridge E4_pair và E5 có MAE 8,20 và 8,52 (chênh +0,31, CI [−0,52, 1,72]). Các cặp dùng cùng dòng huấn luyện. Chưa có bằng chứng rõ về cải thiện từ CAMS trong hai cặp này.

[Chỉ số](benchmark_results.csv) · [Dự báo cấp dòng](benchmark_predictions.csv) · [Paired bootstrap](benchmark_paired_ci.csv)

## 5. Sản phẩm và kiểm chứng

Dataset có CSV để trao đổi, Parquet giữ kiểu cột và SQLite để truy vấn có khóa và chỉ mục. Dashboard tự chứa, có bộ lọc nguồn, trạm, lead, tháng, suite và độ trễ. Notebook mô tả kiểm tra độ phủ, so sánh trên tập chung, phép ghép và kết quả mô hình. SQL có truy vấn đếm nhãn, tái tính MAE, vết nguồn và lịch thiếu nhãn. Audit độc lập đọc prediction CSV và tái tính 3.024 dòng chỉ số cùng 2.052 khoảng tin cậy ghép cặp từ 24.840 dòng dự báo. 

## 6. Giới hạn và kết luận

Giá trị của đồ án là dataset có khóa ghép, vết nguồn và kiểm chứng có thể chạy lại để nghiên cứu các điều kiện khác nhau. CMT8 là một cảm biến chi phí thấp và chưa có đối chứng chuẩn tại chỗ trong dự án. Hai mạng quan trắc được quan sát ở các giai đoạn khác nhau. Độ phân giải lưới, chia sẻ ô, thiếu nhãn và archive thiếu thời điểm phát hành giới hạn suy rộng theo trạm và vận hành. Kỳ hồi cứu đã được xem trong quá trình phát triển. Scheduler đang tạm ngưng, và báo cáo này chưa có kết quả tiến cứu. [Audit tái lập](REPRODUCIBILITY_AUDIT.md) · [Hướng dẫn vận hành](OPERATIONS_GUIDE.md)
