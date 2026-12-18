# GlobalAirBench Global Expansion ngày 14/12/2026

Bản hiệu chỉnh dùng cho EDA nằm tại
`releases/global-full/milestone-20261214-geography-metadata-v1/` và được đóng gói
trong `GlobalAirBench_Global_Expansion_Metadata_v1.zip`. Mốc gốc nằm tại
`releases/global-full/milestone-20261214-geography/`. Đây là mốc độ phủ địa lý
từ phần lịch sử OpenAQ đã thu thập. Course Release v1.1 phục vụ ML và giữ nguyên dữ liệu cùng
tập test, với 1.707.618 dòng, 86 cột và 1.185.676 nhãn PM2.5. Kiểm tra
toàn bộ khóa kế thừa xác nhận 0 giờ có giá trị hợp lệ thay đổi.

## Hiệu chỉnh metadata và chuyển giai đoạn

Dòng lưới rỗng của Course v1.1 được ưu tiên khi ghép metadata, nên
`data_license` thành NULL dù giá trị đo đã được chọn từ OpenAQ API v3.
Bộ ghép hiện lấy giấy phép theo bản ghi thực sự được chọn cho từng chất.
Năm dòng có thời điểm kết thúc 00:00 UTC ngày 14/12/2026 được đối chiếu với
catalog tại thời điểm thu và metadata OpenAQ truy vấn có xác thực. Khoảng đo
bắt đầu lúc 23:00 UTC ngày 13/12. Ngày địa phương dùng để đối chiếu là
13/12 tại Mỹ và Colombia, 14/12 tại Úc và Việt Nam.

| Location | Giấy phép có hiệu lực | Attribution do OpenAQ trả về |
| --- | --- | --- |
| 1100 | US Public Domain | Unknown Governmental Organization |
| 3163445 | CC BY 4.0 | Juan Carlos |
| 3276359 | CC BY 4.0 | Thomas Versteeg |
| 4937213 | CC BY 4.0 | Alejandro Piracoca Mayorga |
| 5522 | CC BY-SA 4.0 | Unknown Governmental Organization |

Hai mục “Unknown Governmental Organization” giữ nguyên cách ghi của OpenAQ.
`license_evidence.json` ghi nguồn, giờ truy vấn và điều khoản. File
`license_attribution.json` và view `reviewed_license_attribution` lưu ngày
hiệu lực, attribution và cảm biến của từng dòng. [Tài liệu giấy phép theo location của OpenAQ](https://docs.openaq.org/resources/locations)

Trạm Dhekelia `663502` giữ mã nguồn `-99`. Dùng ID
`territory:dhekelia` và tên **Dhekelia Sovereign Base Area** để hiển thị.
Đây là ID vùng lãnh thổ nội bộ. [Tài liệu chính thức về các lãnh thổ Anh](https://assets.publishing.service.gov.uk/media/69b1718558d4ef5adaf0e46a/UK_Overseas_Territories_Information_paper.pdf)

Bản hiệu chỉnh có 87 checksum khớp, 35 phân vùng giữ nguyên từng byte và
85 cột còn lại của phân vùng tháng 12/2026 khớp toàn bộ. Bảng vẫn có
1.499.382 dòng, 86 cột, 465 trạm và 151 đơn vị địa lý. Tổng kiểm thử offline
là 21 bài đạt, hai bài tích hợp nguồn chạy theo chế độ opt-in được bỏ qua.
SHA-256 của ZIP hiệu chỉnh là
`7b513f89306ec08b1b035468479d24fdc7b24c2e0aba12f1019a983ebffe56ed`.
SHA-256 của danh sách checksum trong bản hiệu chỉnh là
`5155b82bea69549319be7bb9bf9d55856a3b15d7d2688e443c05bf34c724980a`.

Giai đoạn hiện tại là **EDA và Machine Learning**. Dùng Global Expansion
cho EDA và visualization, Course v1.1 cho ML và Rolling Dataset cho live
forecasting và time recommendation. Catalog 26.715 địa điểm, 465 trạm có
quan trắc, 46 ứng viên benchmark lịch sử của Course v1.1 và 88 ứng viên
persistence còn dữ liệu mới tại thời điểm freeze là các nhóm riêng. Rolling
Dataset áp dụng điều kiện live tại thời điểm phát hành dự báo. Hàng đợi
140.478 tác vụ tiếp tục ở trạng thái chờ trong đợt hiệu chỉnh.

## Phạm vi đã thu

| Chỉ số | Kết quả |
| --- | ---: |
| Quốc gia và vùng lãnh thổ trong danh mục OpenAQ | 159 |
| Mã có địa điểm OpenAQ | 158 |
| Địa điểm đã tải đủ 27 trang | 26.715 |
| Cảm biến đã khám phá | 110.516 |
| Nhà cung cấp và loại giấy phép | 176 và 12 |
| Địa điểm qua sàng lọc metadata | 17.056 tại 151 mã |
| Trạm có số đo nhập vào bảng | 465 |
| Quốc gia và vùng lãnh thổ có số đo | 151 trên 6 châu lục |
| Trạm và quốc gia/vùng lãnh thổ có số đo trong cửa sổ 30 ngày | 410 và 134 |
| Dòng, cột và phân vùng Parquet | 1.499.382, 86 và 36 |

Catalog có 26.713 địa điểm cố định, 2 di động, 11.116 có hoạt động
trong 7 ngày, 15.018 có dữ liệu lịch sử và 581 chưa rõ trạng thái.
Có 21.159 địa điểm gắn cảm biến PM2.5, 5.555 chỉ có chất ô nhiễm khác và
6.770 chưa xác minh được quyền phân phối từ metadata. Bảng theo giờ sử dụng
sáu chất ô nhiễm đã chuẩn hóa trong v1.1.

| Châu lục | Trạm có dữ liệu | Quốc gia và vùng lãnh thổ có dữ liệu |
| --- | ---: | ---: |
| Châu Phi | 78 | 32 |
| Châu Á | 136 | 45 |
| Châu Âu | 149 | 44 |
| Bắc Mỹ | 45 | 14 |
| Châu Đại Dương | 25 | 6 |
| Nam Mỹ | 32 | 10 |

Đối chiếu với khoanh vùng Natural Earth 1:10m xác nhận 449 trạm nằm trong
polygon và 16 trạm khớp vùng ven bờ. Có 149 mã với quan trắc nằm trong
polygon và 2 mã bổ sung có quan trắc khớp duy nhất ở ven bờ. Năm trạm
được sửa mã địa lý phân tích. File `observed_geography_audit.csv` ghi
cả mã gốc, mã sau đối chiếu và phương pháp đối chiếu cho từng trạm.
View độ phủ có 163 đơn vị địa lý sau đối chiếu toàn catalog, gồm các
lãnh thổ được xác định từ tọa độ. Trong số đó có 151 đơn vị có quan trắc.

| Chất ô nhiễm | Quan trắc giờ hợp lệ |
| --- | ---: |
| PM2.5 | 1.431.910 |
| PM10 | 676.149 |
| NO₂ | 415.735 |
| O₃ | 202.975 |
| SO₂ | 189.933 |
| CO | 165.960 |

Giờ quan trắc hợp lệ mới nhất và giờ PM2.5 hợp lệ mới nhất cùng là
01:00 UTC ngày 14/12/2026, tức 08:00 giờ Việt Nam. Đợt cập nhật API
thử 79 trạm riêng biệt. CMT8 có PM2.5 mới nhất lúc 00:00 UTC, chạy
được 24 bước dự báo persistence và trả ba khung khuyến nghị. Đối chiếu
CMT8 có 40 giờ S3/API trùng nhau và 0 xung đột. File
`forecast_availability.csv` phân biệt ứng viên live tại thời điểm snapshot
với điều kiện benchmark v1.1. Đánh giá ML trên các trạm mới nằm ngoài mốc này.
Tại thời điểm chốt 08:54:36 giờ Việt Nam, có 88 trạm có PM2.5 đã nhận trong
3 giờ, 9 trạm trong khoảng 3–24 giờ, 365 trạm quá 24 giờ và 3 trạm thiếu PM2.5.

## Khí tượng và hàng đợi

Có nhiệt độ tại 1.272.502 giờ-trạm, tương đương 84,87% số dòng. Open-Meteo
ERA5 có 1.263.554 dòng và ERA5 lưới gốc Earthmover có 8.948 dòng. Còn
226.880 dòng thiếu khí tượng. Khí tượng có provenance theo sản phẩm và ô lưới.
Bản benchmark so sánh 48 giờ tại mỗi trạm demo, với
MAE nhiệt độ ERA5 lưới gốc so với Open-Meteo từ 0,03 đến 1,37 °C. Snapshot
Earthmover dừng tại 2026-06-30 23:00 UTC. CDS ARCO trả HTTP 401 khi thăm dò
ẩn danh. Khí tượng ERA5 lưới gốc chưa có lượng mưa và bức xạ trong mốc này.

| Pha | Có dữ liệu | Đã thử và trống | Đang chờ |
| --- | ---: | ---: | ---: |
| P0 | 350 | 49 | 12.151 |
| P1 | 29 | 3 | 13.434 |
| P2 | 58 | 6 | 114.893 |

Đợt S3 tải 14.348 object mới trong 535,37 giây cộng dồn các lượt, trung bình
26,8 object/giây. Queue archive có 0 tác vụ lỗi hoặc bị chặn khi đóng băng.
Log bàn giao ghi 14.820 lần thử S3, 373 lần thử OpenAQ API và 65 đơn vị
ngân sách Open-Meteo. Trần cấu hình OpenAQ là 50 lần/phút và
1.800 lần/giờ. Trần Open-Meteo là 450 đơn vị/phút, 4.700 đơn vị/giờ và
8.500 đơn vị/ngày. Các lượt thu sử dụng hạn mức miễn phí và nguồn công khai.

Queue còn 140.478 tác vụ, bao gồm phần lịch sử chưa thu ở các địa điểm
đủ điều kiện. Khí tượng còn thiếu được ghi ở `weather_collection_status.csv`.
API đã đối chiếu metadata chi tiết ở 103 địa điểm, với 423 cảm biến
có cả thời điểm đầu và cuối. Một yêu cầu inventory tại location 663502 trả
HTTP 500 sau retry. Các mốc thời gian cấp location vẫn có trong catalog và
được ghi riêng với mốc cấp sensor.

## Kiểm tra và tệp bàn giao

Parquet phân vùng UTC theo năm và tháng, với khóa `station_id, datetime_utc`.
Kiểm tra toàn bảng trả 0 khóa trùng, 0 khóa null, 0 giờ lệch UTC, 0 dòng rỗng,
0 lỗi validity mask và 0 nhãn PM2.5 thiếu timestamp nhận. Kiểm thử có xác thực,
kiểm tra SHA-256 và đối chiếu lag/rolling theo UTC nằm trong quy trình bàn giao.
Kết quả gồm 20 bài kiểm thử đạt, 85 checksum khớp và 557 dòng lag/rolling
khớp với phép đối chiếu độc lập. Parquet chiếm 69,5 MiB, cache raw dùng
chung chiếm 289,1 MiB và ổ đĩa còn 134,8 GiB khi chốt.

- SHA-256 của `manifest.json` là `e4c32ced19dbb4453a83a6b9d231fb08815e08c8c401ddb0e84aed8442fbff10`.
- SHA-256 của danh sách `SHA256SUMS` là `bf092032d222319e27fa2f4fec125ccd42ad04b47830b0fca898327d7fca6d77`.
- Danh sách checksum Course v1.1 giữ SHA-256 `c9a6f6e9fe14c39bfb9df9408d201471c14750c62f09696c2a6e4087f6308b77`.

Thư mục snapshot có `manifest.json`, `SHA256SUMS`, `views.sql`,
`coverage.png`, `observed_stations.geojson`, catalog và kết quả audit,
CSV độ phủ, thời điểm quan trắc, điều kiện dự báo, nguồn thu
`source_inventory.jsonl.gz` và log `collection_requests.jsonl.gz`
đã rà soát đủ 15.205 dòng để loại thông tin xác thực. Xem [quy trình chạy lại và nguồn tham chiếu](../guides/GLOBAL_EXPANSION.md).
