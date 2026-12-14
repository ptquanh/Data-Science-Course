# Thu thập và chọn trạm

Khoảng nhãn UTC từ **2024-01-01T00:00:00+00:00** đến **2026-12-13T16:00:00+00:00**. Đã đóng băng **66 trạm**, **25 quốc gia**, **6 châu lục** và **51 thành phố có tên đã xác minh**.

| Châu lục | Trạm |
|---|---:|
| Africa | 3 |
| Asia | 11 |
| Europe | 22 |
| North America | 15 |
| Oceania | 12 |
| South America | 3 |

## Quyết định chọn trạm

- `archive_qualified_not_selected` có **7** ứng viên.
- `eligible_not_acquired` có **42** ứng viên.
- `included` có **66** ứng viên.
- `insufficient_training_pm25` có **17** ứng viên.
- `metadata_error` có **10** ứng viên.
- `metadata_incomplete` có **1** ứng viên.
- `no_period_overlap` có **1** ứng viên.
- `no_pm25_sensor` có **28** ứng viên.
- `redistribution_unverified` có **57** ứng viên.

Giữ bảng quyết định đầy đủ trong `station_selection.csv`, metadata và attribution trong `stations.json`. Ground truth được lấy từ archive gốc của OpenAQ. Khí tượng lịch sử lấy từ ERA5 qua Open-Meteo. Log request và dấu vết nguồn nằm trong `collection_requests.jsonl.gz` và `source_inventory.jsonl.gz`.

Dung lượng Parquet **132,471,055 byte**. Các file phát hành được kiểm tra SHA-256 từ `SHA256SUMS`.
