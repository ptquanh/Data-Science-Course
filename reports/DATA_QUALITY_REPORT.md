# Chất lượng GlobalAirBench

Snapshot có **1,707,090 dòng**, **84 cột** và **1,183,193** nhãn PM2.5 hợp lệ. DuckDB xác minh **0** khóa trùng và **1,181,881** giờ có cả PM2.5 và nhiệt độ mô hình.

| Biến | Tỷ lệ thiếu |
|---|---:|
| boundary_layer_height | 17.42% |
| cloud_cover | 0.53% |
| co | 90.34% |
| humidity | 0.53% |
| no2 | 75.96% |
| o3 | 88.38% |
| pm10 | 61.16% |
| pm25 | 30.69% |
| precipitation | 0.53% |
| pressure | 0.53% |
| so2 | 89.17% |
| solar_radiation | 0.53% |
| temperature | 0.53% |
| wind_direction | 0.53% |
| wind_speed | 0.53% |

## Phủ PM2.5 theo quốc gia

| Quốc gia | Trạm | Giờ hợp lệ | Độ phủ |
|---|---:|---:|---:|
| AU | 12 | 267,080 | 86.05% |
| BD | 1 | 10,255 | 39.65% |
| CA | 5 | 122,231 | 94.51% |
| CN | 2 | 22,714 | 43.91% |
| CO | 3 | 23,630 | 30.45% |
| CY | 1 | 24,927 | 96.37% |
| CZ | 1 | 15,272 | 59.05% |
| DE | 2 | 42,279 | 81.73% |
| ES | 4 | 53,353 | 51.57% |
| FR | 1 | 18,569 | 71.79% |
| GB | 4 | 46,452 | 44.90% |
| ID | 1 | 10,090 | 39.01% |
| KE | 1 | 3,280 | 12.68% |
| KW | 1 | 8,647 | 33.43% |
| MN | 1 | 8,317 | 32.16% |
| NL | 1 | 17,762 | 68.67% |
| NO | 1 | 20,772 | 80.31% |
| PK | 3 | 34,000 | 43.82% |
| PL | 4 | 92,169 | 89.09% |
| PT | 1 | 17,714 | 68.49% |
| RS | 1 | 20,220 | 78.18% |
| SE | 1 | 10,159 | 39.28% |
| US | 10 | 240,461 | 92.97% |
| VN | 2 | 24,863 | 48.06% |
| ZA | 2 | 27,977 | 54.08% |

## Kiểm tra nguồn

- `duplicate_source_rows` gồm 0 bản ghi hoặc khóa.
- `invalid_value_or_unit` gồm 684,842 bản ghi hoặc khóa.
- `outside_deployment` gồm 16,766 bản ghi hoặc khóa.
- `s3_api_conflict` gồm 0 bản ghi hoặc khóa.
- `s3_api_overlap` gồm 0 bản ghi hoặc khóa.
- `source_records` gồm 3,506,693 bản ghi hoặc khóa.

Từng trạm và tháng có số liệu theo biến trong `coverage_station_month.csv`. Kết quả benchmark ghi/đọc năm và năm-tháng nằm ở `layout_benchmark.json`. Release lưu theo năm và deployment để giảm số file nhỏ.
