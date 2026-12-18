# Kiểm thử xác nhận

| Kiểm tra | Trạng thái | Kết quả |
|---|---|---|
| Unit | PASS | 14 passed, 2 skipped in 3.64s. Hai bài provider chạy riêng. |
| OpenAQ xác thực và Open-Meteo | PASS | 2 passed in 8.57s. |
| Snapshot cũ và mới | PASS | SHA-256 và khóa độc nhất, 1.707.618 dòng mới được đọc lại. |
| Đối chiếu S3/API | PASS | Các khóa bất đồng có bằng chứng và khớp chính sách chọn nguồn. |
| Cache, idempotency và resume | PASS | 5 file chuẩn hóa, replay cache nhất quán SHA-256, không phát sinh HTTP. |
| Provenance và leakage | PASS | 1.707.618 dòng đã được kiểm tra lại lag, rolling và mask. Forecast lọc theo receipt PM2.5. |
| Operational forecast | PASS | 3 trạm có 24 giờ đích sau issuance; trạng thái còn lại được ghi riêng. |
| Recommendation | PASS | 3 trạm xếp hạng theo cửa sổ 1/2 giờ. Trường hợp stale và thiếu giờ bị loại. |

Kết quả retry HTTP và fallback sensor được ghi trong `API_BUDGET.md` và `collection_recovery.json`.

## Chẩn đoán dự báo trùng giá trị

- openaq-1100 có 1/24 giá trị phân biệt, nhóm lớn nhất có 24 giờ đích trùng giá trị.
- openaq-3276359-cmt8 có 2/24 giá trị phân biệt, nhóm lớn nhất có 23 giờ đích trùng giá trị.
- openaq-4937213 có 1/24 giá trị phân biệt, nhóm lớn nhất có 24 giờ đích trùng giá trị.

Các phép kiểm tra stride, target local hour và nhiều origin sẽ thực hiện sau khi phát hành. Baseline khuyến nghị hồi cứu dùng toàn bộ tập cửa sổ hợp lệ có nhãn đầy đủ.
