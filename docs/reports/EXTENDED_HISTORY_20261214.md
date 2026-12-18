# GlobalAirBench Extended History ngày 14/12/2026

Course Release v1.1, Global Expansion Metadata v1 và các tập đánh giá năm
2026 được giữ nguyên. Extended History dùng bảng Parquet theo giờ UTC và
đóng băng các mốc riêng dưới `releases/extended-history/`.

## Snapshot cuối cho đồ án

Snapshot độc lập nằm tại `releases/extended-history/course-final-20261214/`.
Gói `releases/extended-history/GlobalAirBench_Extended_History_Course_Final.zip`
chứa toàn bộ Parquet, manifest, checksum, nhật ký thu thập đã lọc,
đối chiếu nguồn, báo cáo kiểm thử, changelog và kết quả Learning Curve.

Snapshot có **5.883.193 giờ-trạm thực đo, 86 cột và 82 phân vùng** cho
465 trạm tại 151 quốc gia và vùng lãnh thổ. Trong đó có 5.700.132 giờ
PM2.5 hợp lệ. Snapshot bổ sung 3.912.015 giờ-trạm so với Milestone 02.
Quan trắc hợp lệ trải từ 01/01/2020 00:00 UTC đến 14/12/2026 07:00 UTC
(14:00 giờ Việt Nam).

| Hàng đợi | Có quan trắc | Đã kiểm tra và trống | Còn chờ | Lỗi còn mở |
| --- | ---: | ---: | ---: | ---: |
| H20 | 747 | 145 | 0 | 0 |
| H24 | 2.908 | 565 | 0 | 0 |
| CATALOG | 0 | 0 | 199.167 | 0 |

Đã xử lý 644 tác vụ H20 và 3.253 tác vụ H24 còn lại từ Milestone 02.
Tác vụ Dhaka được chạy lại sau khi xác thực `measurand` là tên cột
`parameter` của tệp nguồn cũ. CATALOG giữ nguyên trạng thái chờ. Bộ 34 kiểm
thử đều đạt, gồm hai kiểm thử tích hợp nguồn qua mạng. Kiểm thử hồi quy
DuckDB xác nhận bước kiểm tra quan trắc kế thừa đọc hết kết quả trước khi
mở luồng kiểm tra lag và rolling.

### Độ phủ quan trắc và ERA5

| Năm UTC | Trạm có quan trắc | Giờ-trạm | Giờ PM2.5 | Giờ có nhiệt độ ERA5 | Trạm có nhiệt độ ERA5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2020 | 40 | 231.525 | 194.961 | 206.467 | 34 |
| 2021 | 50 | 181.598 | 161.513 | 181.598 | 50 |
| 2022 | 54 | 194.928 | 178.159 | 194.928 | 54 |
| 2023 | 58 | 338.213 | 317.811 | 338.213 | 58 |
| 2024 | 205 | 1.009.366 | 975.134 | 848.527 | 135 |
| 2025 | 334 | 1.647.554 | 1.624.760 | 1.465.985 | 206 |
| 2026 | 438 | 2.280.009 | 2.247.794 | 535.624 | 125 |

Trong 66 trạm benchmark, 58 trạm có quan trắc trước năm 2024. Trong toàn
snapshot, số trạm có từ một đến bảy năm thực đo lần lượt là 132, 144,
132, 4, 3, 18 và 32. `station_history.csv` liệt kê năm thực đo của từng
trạm. `station_year_coverage.csv` ghi số giờ theo chất và số giờ có ERA5.

ERA5 phủ đủ 714.739 giờ-trạm thực đo trong 2021–2023 và có nhiệt độ trên
3.771.342 giờ-trạm của toàn snapshot (64,10%). 137 trạm chưa có khí tượng
ở Milestone 02 đã có dữ liệu. Tổng cộng 248/465 trạm có ít nhất một giờ
ERA5 và 517/1.179 cặp trạm–năm thực đo vẫn thiếu ERA5 toàn bộ. Ba đợt bổ
sung ghi 420 cặp trạm–năm. Bản ERA5 lưới gốc đã truy cập chỉ có tới
30/06/2026 23:00 UTC. Các giờ thiếu khí tượng được giữ null.

### Kiểm tra dữ liệu lệch mốc giờ

Năm location trọng điểm chiếm 1.890.931/1.940.894 lượt bị loại
`off_utc_hour` ở Milestone 02, tương đương 97,43%. Đây là lượt xử lý
checkpoint, có thể có khoảng nguồn giao nhau.

| Location | Lượt bị loại tại mốc 02 | Cảm biến được phép tổng hợp | Cặp giờ mẫu khớp API trên cảm biến được phép |
| ---: | ---: | ---: | ---: |
| 278919 | 728.542 | 5 | 40 |
| 278914 | 298.212 | 2 | 16 |
| 278918 | 290.957 | 2 | 16 |
| 278917 | 287.742 | 2 | 16 |
| 281864 | 285.478 | 2 | 10 |

Phản hồi OpenAQ ghi các phép đo kết thúc theo phút tại năm location
trọng điểm. Cả 148 cặp cảm biến–giờ trong mẫu đối chiếu khớp số phút quan
trắc và giá trị trung bình của `/hours`. Trong đó, 98 cặp thuộc 13 cảm
biến của các chất có trong schema. Mỗi giờ dùng ít nhất 45 phút hợp lệ, cùng cảm
biến và đơn vị gốc trong khoảng `(đầu giờ UTC, cuối giờ UTC]`. Các mẫu thu
thập theo kỳ 3 hoặc 5 phút ở bảy location còn lại có nhịp không đều và
không được tổng hợp bằng quy tắc này. API của location 2812757 ghi kỳ 5
phút nhưng đối chiếu S3 chưa đủ căn cứ để xác nhận hai nguồn tương đương.
Kiểm tra cờ chất lượng cấp phút thực hiện trên mẫu API. Các giờ dựng từ
CSV S3 dựa vào các trường có trong archive, gồm giá trị, đơn vị, thời
điểm, cảm biến và tọa độ deployment.

Tại Almería, location 281864, CSV S3 ghi cùng một giá trị khoảng
3,396 × 10³⁷ µg/m³ cho 12 bản ghi phút của cảm biến 2089654 và 2089695.
OpenAQ v3 trả `null` và `hasFlags=true` tại đúng các mốc phút đó. Sau khi
loại giá trị nguồn này, 10 trung bình giờ khớp API `/hours`. Hai giờ PM10
còn 44 phút hợp lệ nên giữ PM10 trống theo ngưỡng 45 phút.
`offhour_source_exclusions.json` chứa bằng chứng thô, phản hồi và kết quả
đối chiếu cho từng trường hợp. [Tài liệu OpenAQ về measurements và hours](https://docs.openaq.org/resources/measurements)

`offhour_audit.json` ghi timestamp, cadence, chất, cảm biến và đơn vị.
Các mẫu S3, phản hồi API và nhật ký đã lọc đi cùng audit. Bằng chứng
tổng hợp ghi số phút và khóa object cho từng giờ. Danh sách
`inherited_minute_samples.csv` chỉ rõ các giá trị tại đúng mốc giờ đã được
chấp nhận trong Milestone 02 và được bảo toàn trong snapshot này.
Snapshot giữ 93.418 giờ-trạm có ít nhất một giá trị tính từ luồng phút.

### Kiểm chứng toàn bảng và gói bàn giao

Đã kiểm tra toàn bộ 154 checksum trong snapshot và 155 thành phần trong
ZIP, kể cả `SHA256SUMS`. Đối chiếu ngày giờ và giá trị cho thấy 12.323 giá
trị OpenAQ v3 khớp dữ liệu trong 210 phản hồi nguồn lưu tại cache. Mọi
giá trị quan trắc hợp lệ kế thừa từ Course v1.1, Global Expansion và
Milestone 02 được bảo toàn. Milestone 01 vẫn giữ nguyên 90 checksum.

ZIP có 430.633.975 byte. SHA-256 của ZIP là
`0cd090beb0139cee4cf9f2d2f954eb6ff933d5ec2d6d8d21120620743600e8cc`.
SHA-256 của danh sách `SHA256SUMS` là
`e57e669e5d89d9237756d96e97df358f98d1abf536948b0d712cad6ec00f2104`.

Kiểm tra toàn bảng ghi nhận 0 khóa trùng, dòng thiếu quan trắc, timestamp
lệch mốc giờ, lỗi validity mask, nồng độ âm hoặc vô hạn, và dòng thiếu
giấy phép. Sáu lag khớp chính xác và sai khác số học trong năm trường
rolling dưới 1,37 × 10⁻¹² µg/m³ khi tính lại độc lập.

### Learning Curve

Bốn mô hình giữ cấu hình, danh sách trạm benchmark và các horizon 1, 6,
12 và 24 giờ. Course v1.1 cung cấp 725.687 cặp validation cùng 485.687 cặp
test. Dấu vân tay khóa và giá trị đích của hai tập trùng với Milestone 02.
Skill dùng persistence bằng PM2.5 tại origin. Khoảng tin cậy 95% dùng
1.000 lần lấy mẫu ghép cặp theo khối tròn 7 ngày UTC, dùng chung khối cho
mọi trạm và horizon. Các khoảng này có điều kiện theo mô hình đã fit.
[Kết quả Learning Curve dạng JSON](EXTENDED_HISTORY_LEARNING_CURVE_FINAL.json)

| Cửa sổ | Cặp training | Macro MAE validation | Macro MAE test (CI 95%) | MSE skill test (CI 95%) |
| --- | ---: | ---: | ---: | ---: |
| 1 năm | 335.362 | 3,777 | 3,229 (2,978–3,581) | 17,14% (11,14–24,45%) |
| 2 năm | 658.415 | 3,785 | 3,268 (3,027–3,600) | 19,88% (15,96–24,34%) |
| 4 năm | 1.022.016 | 3,825 | 3,308 (3,067–3,639) | 19,52% (15,50–23,47%) |
| 6 năm | 1.275.212 | 3,852 | 3,338 (3,096–3,670) | 19,44% (15,11–23,71%) |

| Cửa sổ | Test RMSE 1 h | Test RMSE 6 h | Test RMSE 12 h | Test RMSE 24 h |
| --- | ---: | ---: | ---: | ---: |
| 1 năm | 5,682 | 8,440 | 9,887 | 9,937 |
| 2 năm | 5,450 | 8,385 | 9,715 | 9,787 |
| 4 năm | 5,411 | 8,436 | 9,742 | 9,807 |
| 6 năm | 5,315 | 8,458 | 9,767 | 9,836 |

MAE và RMSE dùng µg/m³. Cấu hình mô hình và lịch sử training được chốt
trước khi tính các điểm test. Cặp dự báo được sắp theo trạm, origin UTC
và horizon trước khi huấn luyện và chấm điểm. Hai lượt chạy cho kết quả
JSON giống hệt theo byte.

## Milestone 02

Snapshot của mốc 02 nằm ở `releases/extended-history/milestone-20261214-02/`.
Mốc có **1.971.178 dòng, 86 cột, 73 phân vùng và 465 trạm**. Có
471.796 giờ-trạm bổ sung so với Global Expansion. Quan trắc hợp lệ trải
từ 01/01/2020 00:00 UTC đến 14/12/2026 02:00 UTC, tức 09:00 giờ Việt Nam
cho giờ mới nhất. Đợt API có xác thực cuối được chạy lúc 10:04 giờ Việt Nam.

| Năm UTC | Trạm có quan trắc | Giờ-trạm | Giờ PM2.5 | Giờ có nhiệt độ ERA5 |
| --- | ---: | ---: | ---: | ---: |
| 2020 | 40 | 221.091 | 187.100 | 46.794 |
| 2021 | 10 | 4.374 | 3.773 | 0 |
| 2022 | 13 | 11.943 | 10.701 | 0 |
| 2023 | 16 | 21.138 | 20.347 | 0 |
| 2024 | 147 | 671.808 | 639.156 | 472.506 |
| 2025 | 90 | 470.648 | 454.589 | 453.890 |
| 2026 | 438 | 570.176 | 547.887 | 362.266 |

Có **50/66 trạm benchmark** với ít nhất một năm có quan trắc trong
2020–2023. Trên toàn bảng, 306 trạm có một năm thực đo, 98 có hai năm, 20
có ba năm, 29 có bốn năm, 3 có năm năm, 2 có sáu năm và 7 có đủ bảy năm
có quan trắc. Các số này tính theo năm có ít nhất một giờ hợp lệ. Xem
`station_history.csv` để lấy danh sách năm và số giờ của từng trạm.
`station_year_coverage.csv` tách từng năm, chất ô nhiễm và khí tượng.

ERA5 có nhiệt độ ở 1.335.456 giờ-trạm (67,75%), gồm 71.902 giờ-trạm
từ lưới gốc Earthmover. Hàng đợi khí tượng vẫn còn khoảng đo thiếu dữ liệu,
đặc biệt ở 2021–2023. Bảy lượt thu theo batch đã tải tổng cộng
26.937 object mới trong 1.062 giây cộng
dồn của collector. Log theo khoảng chạy ghi 27.252 lần thử S3 và 107 lần
thử OpenAQ API có xác thực. Mốc cách ly 24 object sai ID location tại
deployment 303990 và lưu khóa nguồn cùng ETag trong `archive_rejections.csv`.
Bộ kiểm tra giữ riêng bản ghi lệch giờ, ngoài deployment, sai đơn vị và
cảm biến chưa xác minh trong audit checkpoint. Audit đếm 1.940.894 bản
ghi nguồn lệch giờ UTC và 271.356 bản ghi có giá trị hoặc đơn vị không
hợp lệ trong các lượt xử lý. Các số này đếm theo checkpoint, gồm cả
các khoảng đối chiếu nguồn giao nhau.

| Hàng đợi | Có quan trắc | Đã kiểm tra và trống | Còn chờ |
| --- | ---: | ---: | ---: |
| 2020–2023 của nhóm benchmark | 191 | 57 | 644 |
| 2024–2026 của 465 trạm | 192 | 28 | 3.253 |
| Các khoảng còn lại của catalog | 0 | 0 | 199.167 |

Hàng đợi còn 3.897 tác vụ ở hai nhóm ưu tiên. Đợt mở rộng toàn catalog
đã có trong hàng đợi theo metadata và tiếp tục ở trạng thái chờ cho đến khi
hai nhóm ưu tiên hoàn thành. Tại thời điểm chốt có 0 tác vụ lỗi còn mở.

Kiểm chứng xác nhận **121 checksum**, 736 mẫu lag/rolling chính xác,
0 khóa trùng, 0 dòng rỗng, 0 ô đo âm hoặc vô hạn và 0 giờ hợp lệ thiếu giấy
phép. Tất cả giá trị ô nhiễm hợp lệ của Course v1.1 và Global Expansion
được bảo toàn ở khóa gốc. Có 25 bài kiểm thử offline đạt và 2 bài opt-in
được bỏ qua. SHA-256 của danh sách checksum của mốc là
`d61ec291bc882e1906183ba6185e57018384c46874ade8fd7b5c220dbbea277f`.

### Learning Curve tại mốc 02

Mọi cửa sổ dùng cùng 725.687 cặp validation và 485.687 cặp test của
Course v1.1. Fingerprint khóa và giá trị đích của hai tập khớp mốc 01.
Các horizon cố định là 1, 6, 12 và 24 giờ.

| Cửa sổ | Cặp training thực tế | MAE validation µg/m³ | MAE test µg/m³ |
| --- | ---: | ---: | ---: |
| 1 năm | 335.362 | 3,488 | 3,624 |
| 2 năm | 658.415 | 3,505 | 3,656 |
| 4 năm | 681.852 | 3,505 | 3,658 |
| 6 năm | 816.225 | 3,536 | 3,684 |

Các điểm số mô tả thí nghiệm với phần lịch sử đã thu cho từng cửa sổ.
Dữ liệu lịch sử tiếp tục được chọn theo nguồn, giấy phép và độ phủ,
độc lập với điểm test. [Kết quả Learning Curve dạng JSON](EXTENDED_HISTORY_LEARNING_CURVE_02.json)

## Milestone 01

`releases/extended-history/milestone-20261214-01/` có 1.711.564 dòng,
86 cột, 54 phân vùng và 465 trạm. Có 212.182 giờ-trạm bổ sung so với
Global Expansion. Giờ đo hợp lệ sớm nhất là 01/01/2020 00:00 UTC.
Giờ đo mới nhất trong mốc là 14/12/2026 01:00 UTC. Có 45 trạm benchmark
có quan trắc trước 2024. Không phát hiện giá trị quan trắc kế thừa bị thay đổi.

| Năm | Trạm có quan trắc | Giờ-trạm | Giờ PM2.5 |
| --- | ---: | ---: | ---: |
| 2020 | 40 | 91.558 | 75.745 |
| 2021 | 1 | 1 | 1 |
| 2022 | 2 | 1.549 | 1.549 |
| 2023 | 3 | 2.869 | 2.859 |
| 2024 | 125 | 576.022 | 543.370 |
| 2025 | 90 | 470.648 | 454.589 |
| 2026 | 438 | 568.917 | 546.628 |

`station_history.csv` liệt kê từng năm thực có dữ liệu theo trạm.
`station_year_coverage.csv` có số giờ đo theo chất và số giờ ghép khí tượng.
Mốc có 1.308.650 giờ-trạm ghép được nhiệt độ ERA5. Kiểm tra xác nhận
90 checksum, 0 khóa trùng và 640 điểm kiểm tra lag/rolling khớp.

SHA-256 của danh sách checksum là
`e2fd647d9339305b222aabacbb76dcaaee475d4e5028ff365c043989d2fece08`.
Nhật ký HTTP của mốc đầu có thể gộp dòng cũ từ các PID được Windows tái
sử dụng. Các mốc sau lọc nhật ký theo khoảng chạy ghi trong checkpoint.

### Learning Curve ban đầu

Cả bốn mô hình có cấu hình cố định, dùng 725.687 cặp validation và 485.687
cặp test tại các horizon 1, 6, 12 và 24 giờ. Hai tập này được đọc từ Course
v1.1. Số cặp huấn luyện là số thực tế sau khi kiểm tra origin và target.

| Cửa sổ | Cặp training | MAE validation µg/m³ | MAE test µg/m³ |
| --- | ---: | ---: | ---: |
| 1 năm | 335.362 | 3,490 | 3,627 |
| 2 năm | 658.415 | 3,500 | 3,650 |
| 4 năm | 663.086 | 3,508 | 3,659 |
| 6 năm | 717.264 | 3,517 | 3,664 |

Các cửa sổ 4 và 6 năm sử dụng phần quan trắc hiện có của mốc 01.
Kết quả mô tả mốc đang thu thập. Việc lập lịch, chọn nguồn và cung cấp
dữ liệu lịch sử độc lập với kết quả test.

### Thăm dò 2017–2019

Đã kiểm tra 18 cặp trạm–năm, tìm thấy 5.085 object và xác minh 203
giờ-trạm hợp lệ trong các object mẫu. Năm 2017 có 89 giờ-trạm mẫu hợp lệ.
Mẫu được ghi trong `early_archive_probe.json` cùng khóa object và checksum.
Phần dữ liệu trước 2020 phục vụ thăm dò khả năng nguồn.

[Quy trình thu thập, ghép thời gian và đánh giá](../guides/EXTENDED_HISTORY.md)
