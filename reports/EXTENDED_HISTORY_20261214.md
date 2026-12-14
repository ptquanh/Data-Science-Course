# GlobalAirBench Extended History ngày 14/12/2026

Course Release v1.1, Global Expansion Metadata v1 và các tập đánh giá năm
2026 được giữ nguyên. Extended History dùng bảng Parquet theo giờ UTC và
đóng băng các mốc riêng dưới `releases/extended-history/`.

## Milestone 02

Snapshot mới nhất nằm ở `releases/extended-history/milestone-20261214-02/`.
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

[Quy trình thu thập, ghép thời gian và đánh giá](../docs/EXTENDED_HISTORY.md)
