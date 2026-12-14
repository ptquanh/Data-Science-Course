# Course v1 sang v1.1

| Chỉ số | v1 | v1.1 |
|---|---:|---:|
| Dòng | 1.707.090 | 1.707.618 |
| PM2.5 hợp lệ | 1.183.193 | 1.185.676 |
| Trạm | 66 | 66 |

Đã thêm 528 dòng trạm–giờ và các cột `pm25_archive_object_modified_at`, `pm25_fetched_at`. Sensor đã xác minh giữ nguyên. Giờ cũ từng có trong v1 vẫn hiện diện trong v1.1.
Đã sửa mã hóa tên hoặc địa danh của 8 trạm theo metadata OpenAQ v3 đã xác thực. Các cột Parquet khác của các trạm đó đã đối chiếu giống hệt trước và sau.

| Chất | Bổ sung vào giờ có sẵn | Giá trị ở giờ mới | Mất giá trị cũ | Sửa giá trị cũ | Giá trị lấy từ API | Trạm có API |
|---|---:|---:|---:|---:|---:|---:|
| pm25 | 2.359 | 124 | 0 | 0 | 2.435 | 33 |
| pm10 | 1.060 | 23 | 0 | 0 | 1.059 | 14 |
| no2 | 129 | 7 | 0 | 0 | 112 | 3 |
| o3 | 106 | 7 | 0 | 0 | 89 | 2 |
| so2 | 105 | 7 | 0 | 0 | 88 | 2 |
| co | 88 | 7 | 0 | 0 | 71 | 1 |

Thay đổi giá trị là so sánh trên khóa đã có từ v1. Khi S3 và API đều có cùng khóa và sensor hợp lệ, v1.1 áp dụng ưu tiên S3. Hồ sơ chênh lệch PM2.5 được lưu riêng.
Train và validation giữ nguyên biên. Test giữ nguyên giờ bắt đầu, mở cận kết thúc từ 2026-12-13T17:00:00+00:00 đến 2026-12-14T01:00:00+00:00. Model smoke đã có từ trước và điểm test không được dùng để chọn bản phát hành.
Số khóa có thay đổi PM2.5 theo từng split gồm test 2.475, train 8, validation 0.
