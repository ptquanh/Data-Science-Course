# Data dictionary

`schema.json` trong từng snapshot là dictionary theo từng cột, gồm tên, kiểu PyArrow, đơn vị, mô tả và khóa. Cả schema 1.0.0 và 1.1.0 dùng một dòng mỗi deployment ở mỗi giờ UTC.

- Nhóm định danh giữ station ID ổn định, location ID từ OpenAQ, tọa độ WGS84, quốc gia ISO alpha-2 và múi giờ IANA. `city` là locality được nguồn cung cấp hoặc tên thành phố đã đối chiếu, để trống nếu chưa xác minh. Nền địa hình `elevation` là giá trị Open-Meteo trả về.
- Sáu chất ô nhiễm chuẩn hóa về µg/m³. Null ở giá trị và false ở validity mask nghĩa là dữ liệu không đủ điều kiện. Nồng độ ở đơn vị ppm/ppb được giữ trong raw; bảng chính để null nếu chưa có điều kiện chuyển đổi. Từng chất có sensor ID, nguồn vận chuyển và object key hoặc endpoint riêng.
- Weather lưu các biến mô hình, tên model, sản phẩm, tọa độ ô lưới, và thời điểm nhận. Dữ liệu tương lai trong `future_weather.csv` chỉ có ở rolling.
- Calendar `year/month/day` là UTC. `local_hour/day_of_week/is_weekend` và encoding vòng dùng múi giờ cục bộ. Ngày đầu tuần là thứ Hai, mã 0. Hai giờ cục bộ trùng nhau khi chuyển DST vẫn có khóa UTC khác nhau.
- Lag 1, 3, 6, 12, 24, 48 giờ dùng khoảng UTC. Rolling mean 3, 6, 12, 24 giờ và rolling std 24 giờ kết thúc ở t−1, yêu cầu đủ quan trắc trong cửa sổ. Phương sai dùng mẫu.
- `qc_flag` là tổng bit 1 PM2.5 thiếu, 2 giá trị hoặc đơn vị không hợp lệ, 4 tọa độ lệch deployment, 8 S3 và API bất đồng, 16 PM2.5 trên 1.000 µg/m³ được giữ để kiểm tra, 32 OpenAQ v3 gắn cờ tại nguồn.
- `aq_fetched_at` là lúc nhận gần nhất trong các chất của dòng. `observation_age_minutes` là chênh lệch từ giờ quan trắc đến thời điểm hệ thống nhận. Các giá trị lịch sử phản ánh thời điểm tải của nhóm và không dùng làm feature. `freshness.csv` đo độ mới tại thời điểm build.

- Từ schema 1.1.0, `pm25_fetched_at` giữ thời điểm pipeline nhận đúng quan trắc đã chọn. `pm25_archive_object_modified_at` giữ LastModified của object S3 khi áp dụng. `datetime_utc` là giờ đo, LastModified là thông tin của object, còn `issued_at_utc` có trong kết quả forecast. Hai nguồn không luôn cung cấp thời điểm công bố từng phép đo, nên bộ dữ liệu không suy ra historical availability từ receipt hoặc LastModified.
- Forecast vận hành lấy `pm25_fetched_at` để lọc toàn bộ giá trị hiện tại, lag và rolling theo thời điểm phát hành. Với snapshot v1 chỉ có receipt cấp dòng, chỉ dùng replay khi đánh giá hồi cứu.

Dữ liệu bổ trợ được dùng để tạo bảng và kiểm toán. Đọc bảng chính không cần join thêm.
