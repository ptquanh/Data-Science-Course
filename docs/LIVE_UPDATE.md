# Cập nhật gần thời gian thực

Đặt `OPENAQ_API_KEY` trong môi trường tiến trình hoặc trong `.env` ở thư mục chạy. Biến môi trường được ưu tiên. Giá trị key chỉ được gửi trong header xác thực của OpenAQ.

```powershell
globalairbench update releases/course-v1.1 --station openaq-3276359-cmt8
globalairbench update releases/course-v1.1 --all-stations
globalairbench update releases/course-v1.1 --loop
powershell -File scripts/update_hourly.ps1 -Snapshot releases/course-v1.1
```

Có thể dùng script cho Task Scheduler theo giờ. Bộ thu giữ nguyên sensor đã chốt. Từng sensor dùng watermark S3 của snapshot, bổ sung từ archive gần nhất nếu có. Khoảng cũ bắt đầu từ watermark trừ 48 giờ, chia lô tối đa 7 ngày và phân trang 100 kết quả. Cửa sổ 72 giờ gần nhất được truy vấn để bắt quan trắc trễ. Với sensor đã ngừng báo cáo, trường `datetimeLast` xác định điểm dừng khoảng cũ và collector vẫn kiểm tra cửa sổ gần nhất.

Khi endpoint liệt kê sensor trả lỗi 5xx, collector xác minh sensor ID đã chốt trong metadata location và thử endpoint của từng sensor. Payload được lưu theo nội dung rồi mới ghi checkpoint sau khi cập nhật cache. Cửa sổ gần nhất được kiểm tra lại sau 20 phút. Cửa sổ cũ đã hoàn tất có thể tái sử dụng khi chạy tiếp. Timestamp hourly API dùng period end. Hour đã có trong cùng sensor được upsert khi giá trị hoặc metadata đổi. Khi S3 có đủ bản ghi hợp lệ thì ưu tiên phiên bản S3, giữ đường dẫn cache v3 để đối chiếu.

Phân loại độ mới theo giờ PM2.5 thực có trong dataset tại từng trạm. Fresh ≤3 giờ, delayed ≤24 giờ, stale >24 giờ, unavailable khi không có quan trắc. Trạng thái collector được lưu riêng để phân biệt stale với lỗi truy cập. Metadata Explorer là bằng chứng phụ, không tự tạo bản ghi đo. Weather watermark và giờ nhận được báo riêng. Bản tương lai từ Forecast API có file riêng.

Giới hạn OpenAQ free là 60/phút, 2.000/giờ. Limiter nội bộ dùng 50/phút, 1.800/giờ. Open-Meteo free là 600/phút, 5.000/giờ, 10.000/ngày, 300.000/tháng. Limiter dùng 450/phút, 4.700/giờ, 8.500/ngày và 250.000 trên cửa sổ 31 ngày. Các lần retry và pagination đều tính vào hạn mức, với `Retry-After` hoặc reset header cho 429. [OpenAQ limits](https://docs.openaq.org/using-the-api/rate-limits) · [Open-Meteo pricing](https://open-meteo.com/en/pricing)
