# Nguồn dữ liệu và cách ghép GlobalAirBench V2

Tài liệu này mô tả 28 đặc trưng có trạng thái **Có** trong bảng Word *Tổng hợp các yếu tố ảnh hưởng đến chất lượng không khí*. Nguồn, đơn vị và mốc thời gian được đối chiếu với **GlobalAirBench V2 đã bổ sung**, gồm **5.824.351 giờ-trạm tại 457 trạm**. Bản này có `datetime_utc` từ **01/01/2020 00:00** đến **30/11/2026 23:00**, với mốc chốt loại trừ `2026-12-01 00:00 UTC`. [Manifest của V2 đã bổ sung](../releases/kaggle/v2-cutoff-20261201-backfilled/manifest.json)

## Nguồn và thời gian dữ liệu thực tế

Các mốc dưới đây đều theo UTC. Chúng là giờ sớm nhất và muộn nhất có dữ liệu được giữ trong V2. Độ phủ giữa hai mốc thay đổi theo trạm, cảm biến và chất ô nhiễm.

| Nguồn thực tế | Dữ liệu đưa vào V2 | Giờ đầu UTC | Giờ cuối UTC |
| --- | --- | --- | --- |
| OpenAQ AWS S3 (`openaq_s3`) | Các giá trị quan trắc giờ của `pm25`, `pm10`, `co`, `no2`, `so2`, `o3` | 01/01/2020 00:00 | 30/11/2026 23:00 |
| OpenAQ AWS S3, tổng hợp từ phép đo phút (`openaq_s3_1min_mean`) | Giá trị giờ của `pm25`, `pm10`, `co`, `no2`, `so2` tại các cảm biến đã kiểm chứng | 19/01/2024 17:00 | 30/11/2026 11:00 |
| OpenAQ API v3 (`openaq_v3`) | Quan trắc theo giờ bổ sung cho cả sáu chất. Catalog OpenAQ cũng cung cấp tọa độ trạm dùng trong V2 | 04/06/2020 10:00 | 30/11/2026 23:00 |
| ERA5 qua Open-Meteo Historical Weather API (`weather_model = 'era5'`) | 9 biến khí tượng và `elevation`. Nhãn `era5-open-meteo` cũng xuất hiện trong các tệp bổ sung theo biến | 04/06/2020 10:00 | 30/11/2026 23:00 |
| ERA5 lưới gốc 0,25° qua Earthmover (`era5-earthmover-native-0p25`) | Cùng nhóm khí tượng và `elevation`. Một phần giáng thủy, bức xạ và chiều cao lớp biên được ghép từ các bản bổ sung riêng | 01/01/2020 00:00 | 30/06/2026 23:00 |
| Tính trong GlobalAirBench | Bốn cột lịch có trên toàn bộ trục UTC. Nhóm lag và rolling có dữ liệu theo các mốc riêng ở bảng dưới | 01/01/2020 00:00 | 30/11/2026 23:00 |

Tọa độ trạm OpenAQ gắn với toàn bộ khoảng thời gian của V2. Khoảng giờ ghi ở dòng API v3 áp dụng cho **nồng độ** lấy qua API. Open-Meteo Historical Weather và Earthmover là hai kênh cung cấp ERA5. Các mã OM-A và OM-E trong Word chỉ API tham khảo. Trong V2, sáu chất đến từ OpenAQ và độ cao đến từ dữ liệu địa hình đi kèm khí tượng. [OpenAQ AWS](https://docs.openaq.org/aws/about) · [OpenAQ API theo giờ](https://docs.openaq.org/api/operations/sensor_hourly_measurements_get_v3_sensors__sensors_id__hours_get) · [Open-Meteo Historical Weather](https://open-meteo.com/en/docs/historical-weather-api) · [ERA5 qua Earthmover](https://registry.opendata.aws/earthmover-era5/)

## Các cột theo nguồn

### Quan trắc và tọa độ OpenAQ

| Cột V2 | Ý nghĩa | Đơn vị |
| --- | --- | --- |
| `latitude` | Vĩ độ vị trí đặt trạm | Độ |
| `longitude` | Kinh độ vị trí đặt trạm | Độ |
| `datetime_utc` | Mốc UTC kết thúc khoảng đo giờ, cũng là mốc ghép khí tượng | Giờ UTC |
| `pm25` | Nồng độ bụi mịn PM2.5 | µg/m³ |
| `pm10` | Nồng độ bụi PM10 | µg/m³ |
| `co` | Nồng độ carbon monoxide | µg/m³ |
| `no2` | Nồng độ nitrogen dioxide | µg/m³ |
| `so2` | Nồng độ sulfur dioxide | µg/m³ |
| `o3` | Nồng độ ozone | µg/m³ |

Cả sáu chất đều có ít nhất một giá trị tại hai đầu khoảng thời gian của toàn V2 khi xét trên tất cả trạm. Mỗi trạm có tập cảm biến và độ phủ riêng. Khi cần kiểm tra một giá trị PM2.5 cụ thể, đọc `pm25_aq_source` để biết kênh thu thập, cùng `pm25_sensor_id` và `pm25_source_key` để truy về cảm biến và bản ghi nguồn. Các chất còn lại dùng cùng quy ước đặt tên metadata. [Độ phủ theo trạm và năm](../releases/kaggle/v2-cutoff-20261201-backfilled/station_year_coverage.csv)

### Khí tượng và độ cao từ ERA5

| Cột V2 | Đơn vị | Qua Open-Meteo | Qua Earthmover |
| --- | --- | --- | --- |
| `elevation` | m | Độ cao trong phản hồi khí tượng | Độ cao lưới từ địa thế vị bề mặt `z_sfc / 9.80665` |
| `temperature` | °C | `temperature_2m` | `t2m` chuyển từ K sang °C |
| `humidity` | % | `relative_humidity_2m` | Độ ẩm tương đối tính từ `t2m` và điểm sương `d2m` |
| `wind_speed` | m/s | `wind_speed_10m`, yêu cầu trả về m/s | Tính từ hai thành phần gió 10 m `u10` và `v10` |
| `wind_direction` | Độ | `wind_direction_10m` | Tính hướng gió đến từ `u10` và `v10` |
| `precipitation` | mm nước tương đương | `precipitation` của giờ trước | `tp` tích lũy theo giờ, đổi từ m sang mm |
| `pressure` | hPa | `surface_pressure` | `sp` đổi từ Pa sang hPa |
| `solar_radiation` | W/m² | `shortwave_radiation` trung bình giờ trước | `ssrd` tích lũy theo giờ, chia cho 3.600 giây để đổi từ J/m² sang W/m² |
| `boundary_layer_height` | m | `boundary_layer_height` | `blh` tại giờ hiệu lực |
| `cloud_cover` | % | `cloud_cover` | `tcc` đổi từ tỷ phần 0–1 sang phần trăm |

`latitude` và `longitude` mô tả vị trí trạm. Tọa độ điểm ERA5 dùng để truy vết nằm trong `weather_grid_latitude` và `weather_grid_longitude`. `elevation` mô tả địa hình từ phản hồi khí tượng hoặc giá trị lưới ERA5 tương ứng. `precipitation` là tổng giáng thủy quy đổi nước trong giờ trước, gồm cả lượng mưa và phần nước tương đương của tuyết. [Tài liệu Historical Weather](https://open-meteo.com/en/docs/historical-weather-api) · [Bổ sung giáng thủy](../releases/extended-history/precipitation-backfill-20261215/README.md) · [Bổ sung bức xạ](../releases/extended-history/solar-radiation-eda-20261215/README.md)

### Đặc trưng tính từ thời gian và PM2.5

| Cột V2 | Cách tính tại giờ `t` | Giờ đầu có giá trị UTC |
| --- | --- | --- |
| `local_hour` | Giờ 0–23 sau khi đổi `datetime_utc` sang múi giờ của trạm | 01/01/2020 00:00 |
| `day_of_week` | Ngày trong tuần tại địa phương, thứ Hai là 0 và Chủ nhật là 6 | 01/01/2020 00:00 |
| `month` | Tháng 1–12 theo ngày UTC | 01/01/2020 00:00 |
| `is_weekend` | `true` vào thứ Bảy hoặc Chủ nhật theo ngày địa phương | 01/01/2020 00:00 |
| `pm25_lag1` | PM2.5 tại đúng `t − 1 giờ` của cùng trạm | 01/01/2020 01:00 |
| `pm25_lag3` | PM2.5 tại đúng `t − 3 giờ` của cùng trạm | 01/01/2020 03:00 |
| `pm25_lag6` | PM2.5 tại đúng `t − 6 giờ` của cùng trạm | 01/01/2020 06:00 |
| `pm25_lag24` | PM2.5 tại đúng `t − 24 giờ` của cùng trạm | 02/01/2020 00:00 |
| `pm25_rolling_mean_24h` | Trung bình 24 quan trắc giờ từ `t − 24 giờ` đến `t − 1 giờ` của cùng trạm | 02/01/2020 00:00 |

Giờ cuối có giá trị của cả chín cột trên là **30/11/2026 23:00 UTC** khi xét toàn V2. Cột lag giữ `NULL` nếu thiếu PM2.5 ở đúng giờ cần lấy. Cột trung bình giữ `NULL` nếu cửa sổ thiếu bất kỳ quan trắc nào trong 24 giờ. [Quy ước đặc trưng trong dự án](DATA_DICTIONARY.md)

## Cách ghép các nguồn

1. **Chuẩn hóa OpenAQ thành bảng trạm-giờ.** Ghép metadata location và cảm biến để xác định `station_id`, tọa độ và múi giờ của trạm. Đưa giờ đo về UTC, kiểm tra cảm biến, vị trí đặt, giấy phép và đơn vị, rồi chuẩn hóa nồng độ về µg/m³. Mỗi cặp trạm và giờ có một dòng, với mỗi chất là một cột. Dữ liệu phút chỉ được tổng hợp theo cùng cảm biến khi đã kiểm chứng cách tổng hợp. Nếu giờ đó chỉ có PM10 thì `pm10` có giá trị và `pm25` có thể vẫn là `NULL`. [Quy ước thời gian OpenAQ](https://docs.openaq.org/using-the-api/dates-datetimes) · [Quy tắc xử lý số đo phút](EXTENDED_HISTORY.md#course-handoff)
2. **Lấy ERA5 tại tọa độ trạm và ghép theo giờ.** Dùng tọa độ trạm để lấy chuỗi khí tượng tại điểm lưới gần nhất, gán lại `station_id`, rồi ghép trái vào bảng quan trắc theo **`station_id` và `datetime_utc`**. Ví dụ, nồng độ mang nhãn `03:00 UTC` mô tả kỳ đo `[02:00, 03:00)`. Ghép với nhiệt độ tại `03:00 UTC` và tổng giáng thủy của giờ kết thúc lúc `03:00 UTC`. V2 hiện có đủ các giá trị khí tượng trong bảng trên ở mọi dòng xuất bản. [Quy ước nguồn của dự án](DATA_SOURCES.md) · [Khung thời gian của các biến ERA5 qua Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api)
3. **Bổ sung theo đúng khóa khi giá trị còn trống.** Các đợt bổ sung giữ quan trắc và khí tượng hợp lệ đã có. Các tệp bổ sung giáng thủy, bức xạ và chiều cao lớp biên dùng cùng khóa trạm-giờ. Vì một dòng có thể nhận một biến khí tượng từ kênh khác, `weather_model` cho biết nguồn khí tượng chính của dòng. Để truy vết từng biến đã bổ sung, dùng các tệp nguồn riêng. [Bổ sung giáng thủy](../releases/extended-history/precipitation-backfill-20261215/README.md) · [Bổ sung bức xạ](../releases/extended-history/solar-radiation-eda-20261215/README.md) · [Bổ sung chiều cao lớp biên](../releases/kaggle/v2-missing-data-audit-20261215/README.md) · [Nguồn khí tượng của các giờ mới](../releases/kaggle/v2-cutoff-20261201-backfilled/weather_provenance.parquet)
4. **Tính cột lịch và lịch sử PM2.5 trên bảng đã ghép.** Tính cột lịch từ dấu thời gian và múi giờ trạm. Tính lag và rolling theo giờ UTC trong từng `station_id`. Bảng giữ các giờ có ít nhất một chất ô nhiễm hợp lệ. Khi trạm bị gián đoạn, lấy lag theo mốc giờ thực tế để giữ đúng khoảng cách thời gian. [Quy ước dữ liệu của dự án](DATA_DICTIONARY.md) · [Báo cáo kiểm tra bản V2](../releases/kaggle/v2-cutoff-20261201-backfilled/README.md)
