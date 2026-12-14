# Hướng dẫn khôi phục và tiếp tục

## Chạy

Chạy từ thư mục gốc AirBench. Dùng Python 3.13 và dependency lock trong `requirements-v12.lock.txt`. Các lệnh dưới đây chạy qua entry point sản xuất. Giữ `.env` và quyền ADS ở workspace riêng.

```powershell
python -m tests.test_v2_checkpoint
python -m v2.cams_pilot --status gas_fast
python -m v2.noaa_pilot multiple --workers 10
python -m v2.construction_pilot native
python -m tests.check_v2_api_cache
```

`v2.noaa_pilot multiple` chạy scope pilot khí lịch sử đã định nghĩa. Để nghiệm thu hoàn toàn offline, chỉ chạy `tests.test_v2_checkpoint` với fixture đi kèm theo cây thư mục `source/data/v2_work/raw` của ZIP. Chạy API pilot trên workspace với các archive quan trắc hiện có. Giữ nguyên SHA-256 đầu vào khi so sánh.

## Xử lý state

| Tình huống | Thao tác |
| --- | --- |
| ADS `submitted` | Chạy lại cùng batch trên cùng cache. Pipeline mở lại job theo ID lưu ở checkpoint. |
| ADS `submitting` không có ID | Đối chiếu collection, yêu cầu và giờ tạo trong ADS My Requests. Gắn đúng ID bằng `python -m v2.cams_pilot gas_fast --reconcile REQUEST_ID` cho scope đã có tên. Với pilot mới, gọi `reconcile()` với đúng root và criteria của lệnh pilot. Nếu nhà cung cấp xác nhận không có job, lưu dấu checkpoint cũ và dùng một scope lưu trữ mới để nộp lại. |
| ADS job đã chắc chắn ở trạng thái lỗi cuối | Nếu còn trong hồ sơ và đã kiểm tra, chạy `python -m v2.cams_pilot gas_fast --retry-failed`. Bản ghi cũ được chuyển vào lịch sử. Nếu job biến mất hoặc bị xóa, lưu bằng chứng và sử dụng tên batch mới sau khi xác nhận. |
| `prepared` | Chạy lại như cũ. Pipeline đối chiếu file ở đích hoặc staging rồi hoàn tất transaction nếu bằng chứng khớp. |
| Field NOAA hoặc file CAMS mất/hỏng | Chạy lại cùng scope. Output hỏng còn đọc được và metadata cũ được lưu dưới `history/`. Kiểm tra trạng thái `complete` và SHA-256 trước khi dùng output. |
| NOAA index hoặc object đổi revision | Giữ nguyên cache cũ và chạy vào một root được định danh theo revision. Đối chiếu ETag, file và checksum trước khi đồng ý dùng revision mới. |
| Lock timeout | Kiểm tra tiến trình còn giữ lock rồi thử lại. File `.lock` nằm tại chỗ kể cả sau khi process nhả khóa. Xóa file trong lúc chạy có thể tạo hai khóa cho một scope. |
| JSON checkpoint hỏng, mất quyền ghi hoặc thiếu file hệ thống | Giữ bản sao các file và log trước khi khôi phục. Trạng thái hỏng sẽ chặn sử dụng cache cho đến khi được xác minh. |

## Mốc tiến cứu

Khi kiểm tra ngày 12/12/2026 lúc 16:35 ICT, Task Scheduler ghi `Disabled`. Warm-up dự kiến từ **07:00 ngày 13/12/2026**, đánh giá từ **07:00 ngày 16/12/2026** giờ Việt Nam. Cửa sổ vẫn khả thi về lịch tại thời điểm kiểm tra và cần đủ bằng chứng suốt 72 giờ, với khoảng trống heartbeat tối đa 25 phút. Heartbeat hoàn thành gần nhất là 13:49 ngày 11/12/2026 ICT.

Nếu đã lỡ ranh giới, chuẩn bị protocol mới với giờ warm-up tương lai trên máy hoạt động liên tục, cố định bản cấu hình và mô hình trước khi chạy, đặt mốc đánh giá tối thiểu 72 giờ sau warm-up và đăng ký trước khi thu thập. Chỉ bật scheduler sau khi có quyết định của chủ dự án. Giữ mốc receipt gốc và để trống giờ first seen của phép đo trong archive ngày nếu không có bằng chứng riêng.
