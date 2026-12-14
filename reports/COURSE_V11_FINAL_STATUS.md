# Bàn giao Course Release v1.1

Đã xác minh `releases/course-v1.1` với **66 trạm**, **1.707.618 dòng × 86 cột**, **1.185.676 PM2.5 hợp lệ** và **0 khóa trùng**. Phạm vi UTC từ 2024-01-01T00:00:00+00:00 đến 2026-12-14T00:00:00+00:00. PM2.5 thiếu 30.57%.

Độ mới trong snapshot tại `2026-12-14T00:43:44.192371+00:00` gồm FRESH 18, DELAYED 11, STALE 37, UNAVAILABLE 0. OpenAQ hourly ghi nhận no_new_data 35, ok 31. Xem giờ PM2.5 thực nhập của từng trạm trong `freshness.csv`.

Model LightGBM hiện có tạo đủ 24 giờ đích tương lai trên 3 trạm demo đủ mới. `openaq-1100, openaq-3276359-cmt8, openaq-4937213`. Xếp hạng Top 3 đã được kiểm thử theo cửa sổ 1 và 2 giờ. Chất lượng dự báo realtime chưa được đánh giá bằng nhãn tương lai.

Rolling mới tách riêng tại `data/rolling-v1.1-demo/20261214T000000Z` với 772 dòng đã kiểm tra. Course v1, các thế hệ Rolling trước và HCMC-AirBench vẫn có thể truy cập tại đường dẫn cũ. Không có lịch shutdown GlobalAirBench còn hiệu lực khi kiểm tra. Phiên này không tạo lịch tắt máy.

## Điều kiện theo trạm và horizon

Giữ đủ 66 trạm. Train/validation/test có lần lượt 66/54/50 trạm có nhãn. Có 16 trạm chưa có nhãn test và 46 trạm có ít nhất 720 nhãn trong từng split.

Với ngưỡng 720 cặp origin–target theo từng split, horizon 24 giờ có 45 trạm cho E0, 43 trạm cho E1 và 24/24 trạm cho E2/E3. Có 18 trạm FRESH tại mốc snapshot, 3 trạm qua operational smoke và 3 trạm qua smoke khuyến nghị về mặt kỹ thuật. 0 trạm có điểm PM2.5 khác nhau trong Top 3 của ít nhất một thời lượng. Tệp CSV lưu số cặp cho từng trạm, horizon và cấu hình feature. E5 được đánh dấu là thực nghiệm dự kiến.

Các mục đối chiếu, thay đổi và test nằm trong ZIP review. `git.json` ghi commit bàn giao đã đối chiếu với origin.
