# Audit nguồn và nhãn course

Đã đọc lại **57.910** phiên bản object S3 từ manifest v1, gồm **3.506.693** bản ghi thuộc sáu chất trong phạm vi cố định. Đối chiếu **264/264** mẫu PM2.5 khớp Parquet.

| Nguyên nhân loại ưu tiên | Mọi chất | PM2.5 |
|---|---:|---:|
| negative_value | 62.597 | 26.690 |
| non_finite_value | 0 | 0 |
| invalid_numeric_value | 0 | 0 |
| unsupported_unit | 622.245 | 0 |
| invalid_timestamp | 0 | 0 |
| off_hour_timestamp | 0 | 0 |
| coordinate_mismatch | 16.766 | 10.034 |
| license_restriction | 0 | 0 |

Có 36.724 khóa PM2.5 đúng lưới của sensor đã chốt bị loại và thực sự thiếu trong v1 (7.01% số khóa PM2.5 thiếu v1). Trong tất cả 1.219.986 bản ghi PM2.5 của archive v1, 36.724 bản ghi bị loại trước chọn sensor (3.01%). Chênh lệch tọa độ phản ánh bản ghi lệch deployment đang công bố. Các bản ghi âm và đơn vị không tương thích được giữ trong raw, loại khỏi bảng.

Các nguyên nhân được xếp theo thứ tự xử lý. Source flag là dấu hiệu riêng, không phải một lần loại thêm. S3 trong scope v1 không có cột cờ chất lượng. Cờ có từ v3 được giữ ở QC khi áp dụng. Trong v1.1 có 90 bản ghi nguồn v3 đạt kiểm tra đầu vào và mang cờ chất lượng. Tệp chi tiết phân nhóm theo trạm, nhà cung cấp, sensor, tháng, chất, đơn vị gốc và việc sensor có được chốt.

PM2.5 có 0 bản ghi ngoài đầu giờ UTC trong tập được audit. Có 0 bản ghi hợp lệ dư thừa tại cùng khóa giờ/sensor đã chốt. PM2.5 có 1.187.405 cặp liên tiếp đúng 1 giờ, 32.513 có khoảng cách dài hơn và 0 cặp dưới giờ. Có 0 bản ghi PM2.5 mang UTC offset lẻ theo phút trong v1. CSV archive có offset đo nhưng không có trường mô tả độ dài kỳ đo. Giờ UTC lệch phút/giây, kể cả giờ địa phương với offset 30 hoặc 45 phút, sẽ không được làm tròn vào lưới. Không quy đổi ppm/ppb thành nồng độ khối lượng. [OpenAQ AWS archive](https://docs.openaq.org/aws/about)
