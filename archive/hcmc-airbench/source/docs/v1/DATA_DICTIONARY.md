# Từ điển dữ liệu

| Trường | Ý nghĩa |
|---|---|
| station_id, name, site_context, station_type, instrument, metadata_url | Mã vị trí triển khai, tên, môi trường, vai trò, thiết bị và liên kết metadata. |
| latitude, longitude, grid_latitude, grid_longitude | Tọa độ WGS84 của trạm và tâm ô, độ thập phân. |
| valid_time_utc, init_time_utc, lead_time_hours | Timestamp quan trắc hoặc giờ đích, giờ khởi tạo và hạn. Với dự báo, valid = init + lead. |
| available_at_utc, collected_at_utc | Giờ khả dụng gốc và mốc tải thực tế của nhóm. V1 lịch sử để null vì chưa có bằng chứng cấp bản tin. |
| source_id, observation_source_id, weather_source_id | Khóa ngoại tới nguồn dự báo, quan trắc và khí tượng. |
| weather_station_id, weather_at_target_only | Trạm VVTS và cờ vai trò khí tượng tại giờ đích. |
| source, forecast_source, model_version | Nhà cung cấp và họ phiên bản mô hình theo kỳ. |
| url, path, licence, mode, key | URL, đường dẫn bản raw nếu giữ, giấy phép, cách lấy và khóa archive. |
| bytes, sha256, byte_start, byte_end, etag, object_etag | Kích thước, checksum, byte offset gồm hai đầu và dấu đối tượng. |
| last_modified, archive_last_modified, start, end_exclusive | Metadata archive và phạm vi truy vấn. Last-Modified chỉ mô tả đối tượng kho. |
| variable, units, value, sensor_id | Đại lượng, đơn vị, giá trị nguồn chuẩn hóa và ID cảm biến nếu biết. |
| pm25_forecast, pm25_bilinear | PM₂.₅ ô gần nhất và nội suy song tuyến tính, µg/m³. |
| grid_method, grid_distance_km | Cách lấy mẫu và khoảng cách tới tâm ô gần nhất. |
| pm25_observed, forecast_error | Nhãn PM₂.₅ và dự báo trừ số đo, µg/m³. Null khi thiếu nhãn. |
| quality_flag, observation_quality_flag, forecast_quality_flag | Cờ nguồn và chất lượng. hour_absent, reported_missing, invalid_range và conflicting_duplicates không tạo nhãn. review_pm25_zero, review_pm25_gt500 giữ giá trị kèm cờ. |
| usable, label_present, trace | Dùng được, có nhãn và mưa vết. |
| temperature, relative_humidity, wind_speed, wind_direction | °C, %, m/s và độ; hướng gió thiếu giữ null. |
| altimeter, sea_level_pressure | Hai trường áp suất khác nhau, hPa. MSLP VVTS trống trong các lô. |
| coverage_kind, month | source_slot_coverage đo độ phủ theo lịch của nguồn. verified_label_on_forecast đo nhãn trên lịch dự báo. Tháng UTC. |
| expected_slots, reported, usable, invalid, flagged, coverage | Mẫu số, số dòng thấy, số hợp lệ, ngoài ngưỡng, có cờ và usable/expected. Lead = 0 là gộp hoặc không áp dụng. |
| design, fold, partition | Phương án fixed validation, fixed test hoặc rolling-origin; mã fold; train, embargo hoặc evaluation. |
| evaluation_start_utc, training_end_exclusive_utc | Biên kỳ đánh giá và biên loại trừ của tập train. |

Các bảng dài giữ PM₂.₅, PM₁, PM₁₀, TSP, O₃, NO₂, SO₂ và CO trong µg/m³. um003 dùng hạt/cm³, dew_point °C, wind_gust m/s, visibility km và precipitation_1h mm. PM₁₀ trong archive cùng ID chỉ xuất hiện ở One Verandah. Ký hiệu thời gian Z là UTC.

[Schema](DATASET_SCHEMA.md) · [Giao thức benchmark](config/benchmark_protocol.json)
