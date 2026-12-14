# Đối chiếu S3 và API hourly

Đối chiếu cùng sensor, chất và giờ UTC trên 66 trạm có bản ghi API hợp lệ. Có **5.215** khóa giao nhau, trong đó **2.570** khóa PM2.5.

- `different` có 1.043 khóa.
- `exact` có 4.171 khóa.
- `float_roundoff` có 1 khóa.

OpenAQ v3 trả về một khoảng đo theo giờ. Phép đối chiếu dùng `period.datetimeTo.utc` và timestamp S3 theo quy ước kết thúc khoảng đo. Các khóa khớp giá trị kiểm chứng sự căn chỉnh này trong scope. Nhiều bản ghi S3 không có thông tin nội suy/tổng hợp riêng để suy ra phương pháp cho ngoài scope. [Giờ OpenAQ](https://docs.openaq.org/using-the-api/dates-datetimes) · [OpenAQ hourly API](https://docs.openaq.org/api/operations/sensor_hourly_measurements_get_v3_sensors__sensors_id__hours_get)

Mỗi bất đồng lưu hai giá trị, cờ API, mức sai khác và khóa nguồn trong `s3_api_conflicts.csv`. Trong dữ liệu đối chiếu, **1.044** chênh lệch khớp khi làm tròn số S3 đến 3 chữ số có nghĩa theo half-up. Còn **0** chênh lệch chưa giải thích được bằng phép này. Đây là kiểm chứng thực nghiệm trên các cặp đã thu thập. Bảng chính lấy số S3 với độ chính xác gốc.

Khi ghép PM2.5 đúng giờ, 2356/2570 cặp khớp ở ngưỡng 1e−8. Dịch một giờ về trước hoặc sau lần lượt cho 366 và 366 cặp khớp. Snapshot có **0** khóa chọn sai nguồn so với chính sách ưu tiên S3.
