# Hướng dẫn vận hành tiến cứu

Giao thức đăng ký đang dùng là v11_protocol.json. V1.2 chỉ bổ sung dataset hồi cứu và RF_TIME_ONLY. Lịch hiện ở trạng thái Disabled. Các lệnh kiểm tra dưới đây không lấy dữ liệu hoặc phát dự báo.

## Kiểm tra host trước khi triển khai

1. Cài Python theo lock trong checkout trên máy Windows luôn hoạt động. Dùng python -m pip check, kiểm đường dẫn chạy được từ tài khoản tác vụ và xác nhận đồng hồ Windows đang đồng bộ.
2. Chạy python v12_prospective_preflight.py. Đọc trạng thái task, kiểm tra archive chứng cứ, hash mô hình, các trigger append-only, heartbeat và điều kiện warm-up. Chạy trên host đích để xác nhận các điều kiện thực tế. Review hiện chỉ có bằng chứng từ máy workspace.
3. Kiểm tra tài khoản Windows có thể duy trì phiên đăng nhập vì tác vụ kế thừa dùng Interactive. Trên host luôn bật nhưng không giữ phiên đăng nhập, cấu hình Task Scheduler dưới tài khoản dịch vụ có quyền ghi ledger và đọc model trên host đó, xác minh logon phi tương tác bằng một tác vụ kiểm tra riêng. Cơ chế đang dùng đã được kiểm ở chế độ Interactive.
4. Trên host mới, chép đúng bộ mô hình đã đóng băng vào data/v11_work/frozen. Bảo toàn ledger gốc và dùng ledger mới cho bằng chứng của host mới. Nếu chuyển giữa kỳ, ghi lại gián đoạn và giữ mốc nhận của từng host.

## Khi có yêu cầu bật

1. Kiểm tra mốc trong giao thức. Theo phiên bản đã đăng ký, warm-up từ 07:00 giờ Việt Nam ngày 13/12/2026. Giờ đích đầu tiên là 07:00 ngày 16/12/2026, và kỳ kết thúc trước 07:00 ngày 16/03/2027. Nếu không thể đáp ứng warm-up, tạo bản giao thức mới có mã phiên bản riêng, thời điểm đăng ký thực, cửa sổ tương lai, tối thiểu 72 giờ warm-up và ánh xạ các mô hình cùng checksum. Tách ledger theo phiên bản và giữ bản cũ.
2. Chỉ sau khi được phép bật, dùng Task Scheduler bật task HCMC-AirBench-V1.1-Collector đã tồn tại. Trên host mới chưa có task, install_v11_task.ps1 -PythonPath <python.exe> đăng ký tác vụ và cho phép chạy sau khoảng một phút. Installer dùng cấu hình IgnoreNew, lịch 10 phút, tự bù lượt lên lịch và giới hạn mỗi lần chạy 8 phút.
3. Theo dõi data/v11_work/collector/status.json và ledger ledger.sqlite. Kiểm tra start, finish, failed, nhận NOAA, AirGradient và IEM. SQLite sử dụng WAL, ràng buộc và trigger append-only. Backup qua API SQLite hoặc khi collector đã dừng, giữ các mốc thật. Trạng thái finish riêng lẻ xác nhận hoàn tất một lượt, còn cửa sổ warm-up yêu cầu gap tối đa 25 phút theo protocol.
4. Chỉ chấm các mô hình đã khai báo B0, B3 và RF_TIME_NOAA trên cùng khóa có nhãn. Giữ receipts của OpenAQ theo ngày riêng với khả dụng của phép đo theo giờ. Dự báo đủ điều kiện phải được ghi trước giờ đích. Effective lead tính từ decision_time_utc đến valid_time_utc. Lưu bằng chứng về model hash và định nghĩa feature.

RF_TIME_ONLY và các thử nghiệm CAMS hiện thuộc hồi cứu. Thêm một mô hình vào kỳ mới cần đăng ký và đóng băng trước khi dự báo kỳ đó. So sánh với mô hình dùng quan trắc gần thời gian thực cần xác nhận phép đo cùng định nghĩa với CMT8 hourly đã dùng để huấn luyện. Tệp archive tải sau này không cung cấp first-seen của từng phép đo trong quá khứ.
