# GlobalAirBench

GlobalAirBench là bộ dữ liệu theo giờ UTC cấp trạm cho đồ án Khoa học Dữ liệu. Bảng `global_air_quality_hourly` ghép quan trắc OpenAQ với khí tượng mô hình Open-Meteo. Khóa là `station_id, datetime_utc`. PM2.5 thiếu được giữ null.

Course Release là snapshot cố định dùng cho EDA và thí nghiệm. Rolling Dataset có cùng schema và bản cập nhật riêng cho các trạm demo. Xem [bàn giao v1.1](reports/COURSE_V11_FINAL_STATUS.md) và [bàn giao v1](reports/FINAL_STATUS.md), [chất lượng dữ liệu](reports/DATA_QUALITY_REPORT.md) và [ràng buộc nguồn](docs/KNOWN_LIMITATIONS.md).

Global Expansion dùng danh mục OpenAQ toàn cầu và lưu các mốc thu thập địa lý riêng dưới `releases/global-full/`. Xem [bàn giao mốc 14/12/2026](reports/GLOBAL_EXPANSION_20261214.md) và [quy trình mở rộng toàn cầu](docs/GLOBAL_EXPANSION.md).

## Chạy từ thư mục repo

```powershell
python -m pip install -e ".[forecast,test]"
globalairbench collect --count 70 --per-region 22
globalairbench build releases/course-v1
globalairbench verify releases/course-v1.1
globalairbench update releases/course-v1.1 --all-stations
python -m pytest -q
```

Collector đọc `OPENAQ_API_KEY` từ môi trường tiến trình hoặc file `.env` tại thư mục chạy. `update` vẫn cập nhật các nguồn công khai khả dụng khi thiếu key và ghi trạng thái OpenAQ v3 là unavailable. [Quy trình cập nhật](docs/LIVE_UPDATE.md)

## Đọc snapshot

Chạy từ thư mục snapshot để dùng SQL tương đối và nạp đủ các phân vùng.

```python
from pathlib import Path
import duckdb

con = duckdb.connect()
con.execute("SET TimeZone='UTC'")
con.execute(Path("global_air_quality_hourly.sql").read_text())
con.sql("""
    SELECT country, COUNT(*) AS hours, COUNT(pm25) AS observed_hours
    FROM global_air_quality_hourly
    GROUP BY country
    ORDER BY country
""").show()
```

Mỗi snapshot gồm Parquet, mẫu CSV, schema máy đọc được, danh sách trạm, thống kê, manifest và SHA-256. Các file lớn được lưu local. SHA và vị trí snapshot cụ thể ở [báo cáo bàn giao](reports/FINAL_STATUS.md). Mã và tài liệu HCMC-AirBench đã commit được lưu trong [archive](archive/hcmc-airbench/README.md).
