# HCMC-AirBench V2 post-audit hardening

Checkpoint CAMS theo job và checkpoint NOAA theo forecast field đã được tích hợp vào pipeline V2. Trong 22 kịch bản mô phỏng, mọi kết quả có cùng logical SHA-256 và checksum payload như lần chạy sạch. Mười tám tác vụ cần phục hồi đã hoàn thành. Hai worker dùng chung scope và lượt chạy lại sau complete đều không tải lại dữ liệu hợp lệ.

Pilot trên API thật lấy được 61 bước CAMS theo giờ và 21 bước NOAA mỗi 3 giờ, phủ toàn bộ lead 12–72 giờ theo lịch gốc của từng nguồn. Cả 21 giờ giao có nhãn CMT8. Replay các file thật đã lưu giữ nguyên cả hai hash với 0 request mạng. Một lượt pilot ban đầu phát hiện lỗi parser ecCodes trên Windows khi khởi tạo đồng thời. Lượt chạy với khóa parser hoàn thành đủ phạm vi.

- **CMT8.** Dịch timestamp AirGradient +1 giờ cải thiện tương quan lên 0,971. Chênh tuyệt đối trung bình còn 9,066 µg/m³ trên 741 cặp. Giữ feed riêng trong khi chưa xác minh trường raw/corrected và quy ước bucket của đường xuất thực tế.
- **Mạng trạm.** Bổ sung 149 giờ lịch sử Lãnh sự quán Mỹ trong bảy object ngày. Chưa lấy được chuỗi nồng độ trạm độc lập cùng kỳ CMT8. Quang Trung là ứng viên có mã trạm để đề nghị cung cấp dữ liệu.
- **Tiến cứu.** Scheduler vẫn `Disabled`. Warm-up hiện tại dự kiến 07:00 ngày 13/12/2026, đánh giá từ 07:00 ngày 16/12/2026 giờ Việt Nam. Kiểm tra lúc 16:35 ngày 12/12 cho thấy cửa sổ chưa bắt đầu. Điều kiện là bằng chứng 72 giờ đủ coverage theo giao thức. Nếu lỡ mốc, cần đăng ký cửa sổ mới trước khi thu thập.
- **Quản lý mã nguồn.** Commit bản vá là `3dfe054` trong repo Git AirBench cục bộ. Ba gói đóng băng đã đối chiếu SHA-256. Review chỉ dùng pilot, fixture nhỏ và dữ liệu dẫn xuất, không có credential.

Xem chi tiết trường hợp lỗi trong `SYSTEM_VALIDATION_REPORT.md`, tiến độ khoa học trong `V2_CONSTRUCTION_PROGRESS.md` và cách phục hồi trong `RECOVERY_AND_RESUME_GUIDE.md`.
