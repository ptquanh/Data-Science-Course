# GlobalAirBench

GlobalAirBench là bộ dữ liệu theo giờ UTC cấp trạm cho đồ án Khoa học Dữ liệu. Bảng `global_air_quality_hourly` ghép quan trắc OpenAQ với khí tượng Open-Meteo và ERA5 lưới gốc. Khóa là `station_id, datetime_utc`. PM2.5 thiếu được giữ null.

## Bản nộp đồ án

[Báo cáo, slide tổng hợp và lời thoại EDA](final_project/globalairbench/README.md) nằm trong `final_project/globalairbench/`. Các [notebook thí nghiệm v6](experiments/) đọc snapshot cục bộ tại `data/global_air_quality_v6_raw.parquet`.

## Giai đoạn EDA và Machine Learning

| Dataset | Vai trò |
| --- | --- |
| Course Release v1.1 | Huấn luyện và đánh giá ML với các tập train, validation và test đã đóng băng. [Bàn giao v1.1](reports/COURSE_V11_FINAL_STATUS.md) |
| Global Expansion | EDA và visualization toàn cầu. Đây là mốc độ phủ địa lý từ phần lịch sử OpenAQ đã thu thập. Dùng bản hiệu chỉnh tại `releases/global-full/milestone-20261214-geography-metadata-v1/`. [Bàn giao Global Expansion](reports/GLOBAL_EXPANSION_20261214.md) |
| Rolling Dataset | Live forecasting và time recommendation cho các trạm vượt qua kiểm tra dữ liệu và độ mới. [Quy trình cập nhật](docs/LIVE_UPDATE.md) |
| Extended History | Snapshot đồ án của 465 trạm cho EDA theo thời gian và các cửa sổ training 1, 2, 4 và 6 năm. Validation và test đọc từ Course v1.1. [Bàn giao Extended History](reports/EXTENDED_HISTORY_20261214.md#snapshot-cuối-cho-đồ-án) |

Global Expansion có 26.715 địa điểm trong catalog và 465 trạm có quan trắc trong snapshot. Điều kiện benchmark được xác định trong Course v1.1 theo cấu hình và horizon. Điều kiện live được kiểm tra tại thời điểm phát hành dự báo trên Rolling Dataset. Cờ freshness của Global Expansion phản ánh thời điểm snapshot.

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
query_file = Path("views.sql")
if not query_file.is_file():
    query_file = Path("global_air_quality_hourly.sql")
con.execute(query_file.read_text(encoding="utf-8"))
con.sql("""
    SELECT country, COUNT(*) AS hours, COUNT(pm25) AS observed_hours
    FROM global_air_quality_hourly
    GROUP BY country
    ORDER BY country
""").show()
```

Mỗi snapshot gồm Parquet, mẫu CSV, schema máy đọc được, danh sách trạm, thống kê, manifest và SHA-256. Các file lớn được lưu local. SHA và vị trí snapshot cụ thể ở [báo cáo bàn giao](reports/FINAL_STATUS.md). Mã và tài liệu HCMC-AirBench đã commit được lưu trong [archive](archive/hcmc-airbench/README.md).
