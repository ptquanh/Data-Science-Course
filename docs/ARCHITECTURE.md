# Kiến trúc

```mermaid
flowchart LR
    D[AirQualityBench coordinates and OpenAQ Explorer] --> S[Station screening]
    S --> A[OpenAQ S3]
    S --> B[OpenAQ v3 hours]
    S --> W[Open-Meteo ERA5 and ECMWF IFS]
    A --> R[Versioned raw cache]
    B --> R
    W --> R
    R --> Q[Unit, deployment, timezone and freshness checks]
    Q --> H[Unique UTC station-hour table]
    H --> C[Course snapshot]
    H --> L[Rolling generation]
    L --> F[PM2.5 forecast]
    F --> T[Time-window ranking]
```

`stations.py` lấy ứng viên và xác nhận metadata. `http.py` áp hạn mức, retry và ghi log, `openaq.py` đọc archive/v3, `weather.py` lấy khí tượng, `storage.py` thực hiện ghi atomic, `processing.py` dựng bảng, và `release.py` xác minh rồi xuất snapshot.

Snapshot chỉ xuất hiện sau khi đủ Parquet, schema, manifest và kiểm tra bằng DuckDB. Rolling viết thư mục thế hệ riêng rồi thay con trỏ `current.json` atomically. Dữ liệu gốc theo phiên bản ETag dùng chung giữa hai quy trình. Có thể chạy lại pipeline sau gián đoạn bằng checkpoint. Monitors khác deployment cần station ID khác. Hồ sơ hiện tại công bố CMT8 và giữ bản triển khai One Verandah ngoài bảng.
