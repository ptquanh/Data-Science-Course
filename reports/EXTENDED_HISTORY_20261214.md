# GlobalAirBench Extended History ngày 14/12/2026

Course Release v1.1, Global Expansion Metadata v1 và các tập đánh giá năm
2026 được giữ nguyên. Extended History dùng bảng Parquet theo giờ UTC và
đóng băng các mốc riêng dưới `releases/extended-history/`.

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
