# Nguồn và quy ước

| Nguồn | Sản phẩm và thời gian | Metadata và đơn vị |
|---|---|---|
| OpenAQ AWS | Gzip CSV hẹp, một object mỗi location và ngày nguồn | Thử thật cho thấy `sensors_id` và `units`. Parser chấp nhận cả tên số ít được ghi trong tài liệu. Timestamp giờ kết thúc khoảng đo. Tệp có ETag, size và thời điểm sửa trên S3. |
| OpenAQ API v3 | `locations/{id}`, `locations/{id}/sensors`, `locations/{id}/latest`, `sensors/{id}/hours` | `hours` dùng `datetime_from`, `datetime_to`, `limit` và `page`. `period.datetimeFrom/To` có timestamp UTC. Latest chỉ phục vụ chẩn đoán. |
| Open-Meteo Historical Weather | ERA5 toàn cầu, lưới khoảng 25 km, output giờ, độ trễ công bố khoảng 5 ngày | Chín trường lịch sử, bao gồm boundary-layer height, kiểm tra đúng m/s, °C, %, mm, hPa, W/m² và m theo biến. Các trường tức thời lấy tại t, mưa và shortwave theo khoảng giờ trước t. |
| Open-Meteo Forecast | ECMWF IFS 0.25°, Open-Meteo nội suy ra bước giờ, mô hình upstream cập nhật theo chu kỳ 6 giờ | Tám trường, thiếu boundary-layer height trong lựa chọn live. Metadata thời điểm bản tin có hiệu lực của dịch vụ dùng để cache và truy vết. |
| Historical Forecast, Previous Runs, Single Runs | Lưu dự báo lịch sử; khả dụng theo mô hình, mốc thời gian và lead | Dùng cho thí nghiệm as-of sau khi chứng minh được initialization và availability của từng bản tin. Đợt course dùng ERA5 cho phân tích hồi cứu. |

OpenAQ hoạt động theo quy ước time-ending. t=03:00 UTC nhãn cho khoảng [02:00,03:00). Grid giữ nguyên giờ kết thúc đó. Hai nguồn được ghép ở cấp station và t, không dựa trên tên thành phố. Mô hình khí tượng và tái phân tích có nguồn gốc khác quan trắc trạm.

[OpenAQ AWS](https://docs.openaq.org/aws/about) · [OpenAQ time-ending](https://docs.openaq.org/using-the-api/dates-datetimes) · [OpenAQ hourly v3](https://docs.openaq.org/api/operations/sensor_hourly_measurements_get_v3_sensors__sensors_id__hours_get) · [Open-Meteo ERA5](https://open-meteo.com/en/docs/historical-weather-api) · [Forecast](https://open-meteo.com/en/docs) · [Historical Forecast](https://open-meteo.com/en/docs/historical-forecast-api) · [Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) · [Model Updates](https://open-meteo.com/en/docs/model-updates) · [IFS](https://open-meteo.com/en/docs/ecmwf-api)
