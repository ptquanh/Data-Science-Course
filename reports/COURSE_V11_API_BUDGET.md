# Ngân sách các request của đợt v1.1

| Provider | Request | Trọng số | Trạng thái HTTP | Remaining nhỏ nhất từ header |
|---|---:|---:|---|---:|
| explorer | 8 | 8 | HTTP 200 (8) | — |
| open-meteo | 24 | 78 | HTTP 200 (24) | — |
| openaq | 497 | 497 | HTTP 200 (481), HTTP 500 (16) | 10 |
| s3 | 79 | 79 | HTTP 200 (79) | — |

Bộ đếm bắt đầu ở probe xác thực v1.1, gồm retry, fallback và lượt tích hợp thật. ERA5 hoàn tất với 0 request thất bại ở lượt cuối và tái sử dụng các khoảng đã có trong cache. OpenAQ tính request theo cửa sổ giới hạn công bố. Đơn vị Open-Meteo là trọng số ước tính của dự án.
