# Request và hạn mức

Đếm các lần thử HTTP đọc được trong log của quá trình build, gồm khám phá metadata và retry.

| Provider | Lần thử ghi nhận | Trọng số ước tính | HTTP 200 | Kiểm tra dữ liệu thành công |
|---|---:|---:|---:|---:|
| explorer | 235 | 235 | 223 | 223 |
| open-meteo | 64 | 5,843 | 63 | 63 |
| reference | 1 | 1 | 1 | 1 |
| s3 | 74,844 | 74,844 | 74,844 | 74,844 |

**7 dòng log cũ không đọc được** trong giai đoạn các tiến trình chạy chung file log. Collector hiện ghi file riêng theo process. Các lần probe trước collector và integration riêng nằm ngoài số đếm của Course Release. Tích hợp OpenAQ v3 riêng ghi nhận HTTP 401 khi kiểm tra thiếu key.

Trọng số Open-Meteo là ước tính an toàn theo biến, thời lượng và tọa độ, làm tròn lên. Ngân sách và retry được quản lý theo provider. Đợt chạy dùng dịch vụ công khai miễn phí. [Open-Meteo pricing](https://open-meteo.com/en/pricing) · [OpenAQ rate limits](https://docs.openaq.org/using-the-api/rate-limits)
