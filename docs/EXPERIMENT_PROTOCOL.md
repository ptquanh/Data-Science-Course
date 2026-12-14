# Giao thức thực nghiệm

Train trước 2026-01-01 00:00 UTC, validation đến trước 2026-07-01 00:00 UTC, test từ 2026-07-01 tới giờ cuối snapshot. Giữ cả origin lẫn target trong split tương ứng. Dự báo h=1…24, tính MAE, RMSE và bias theo h trên các nhãn quan trắc hợp lệ chung giữa mọi mô hình được so sánh. Báo micro và trung bình theo trạm. Không nội suy nhãn test. Thống kê chuẩn hóa và đặc trưng của mô hình chỉ fit từ train. Rolling features loại giờ hiện tại. Một cấu hình có thể dùng PM2.5 tại origin nếu nguồn đã nhận quan trắc đó trước giờ phát hành.

| Cấu hình | Thí nghiệm |
|---|---|
| E0 | Persistence từ PM2.5 đã nhận gần nhất. |
| E1 | PM2.5 lag/rolling và thời gian địa phương. |
| E2 | E1 + lịch sử PM10, NO2, O3, SO2, CO và validity masks. Tính feature trễ theo giờ UTC. |
| E3 | E2 + khí tượng. ERA5 chỉ dùng cho so sánh hồi cứu; so sánh khả dụng live cần bản tin as-of. |
| E4 | Tập feature tương ứng với Local Model, học pooled từ nhiều trạm và giữ nguyên tập đánh giá ghép cặp. |
| E5 | Thực nghiệm mở rộng, giới hạn lịch sử huấn luyện của trạm đích còn 30/90 ngày. Giữ cùng trạm đích và test với E4. |

Đối chiếu RQ1 bằng E2/E3. Đối chiếu RQ2 bằng mô hình local/global với cùng feature bundle và nhãn. RQ3 dùng E5. `configs/experiments.json` lưu bố cục. Báo thêm tỷ lệ dự báo khả dụng và phân bố coverage để thấy thiên lệch.

Smoke model LightGBM CPU gộp PM2.5 và một feature lead, lấy các origin mẫu cách đều trong tập train. Dùng model đã fit để inference, không retrain theo đợt cập nhật. Phát hành tại wall clock, origin là giờ UTC vừa hoàn chỉnh. Nếu input quá cũ, trả stale. Replay thời gian trước này xác minh đường chạy mô hình trên dữ liệu thô thật, chưa chứng minh kỹ năng dự báo realtime hoặc dữ liệu lịch sử sẵn có lúc đó.

## Điều kiện vào benchmark

Course v1.1 ghi riêng `station_eligibility.json` và `station_eligibility_by_horizon.csv`. Một cặp hợp lệ có target PM2.5 quan trắc tại đúng origin + horizon và cả hai cùng thuộc một split. Bảng báo số cặp theo trạm, 24 horizon và cấu hình feature, kèm số cặp complete-case. Quy tắc 720 cặp tối thiểu trong từng split dùng để mô tả eligibility, không thay đổi tập trạm hoặc biên split. Các cấu hình hồi cứu dựa trên mốc giờ đo và không suy ra availability as-of. Khi so sánh mô hình, lấy giao các khóa đánh giá hợp lệ giữa cấu hình. E5 ghi số cặp theo cửa sổ train 30/90 ngày dưới trạng thái dự kiến.
