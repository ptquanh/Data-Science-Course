# HCMC AirWatch 2026 — Technical Implementation Specification

**Phiên bản:** 1.0 · **Ngôn ngữ:** tiếng Việt · **Đối tượng:** coding agent và nhóm 3 sinh viên Khoa học Dữ liệu

**Đề tài:** Thu thập dữ liệu đa nguồn, phân tích và dự báo chất lượng không khí tại TP.HCM theo không gian và thời gian.

> Đây là đặc tả triển khai, không phải báo cáo kết quả. Các số lượng, ngưỡng và cấu hình dưới đây là đề xuất kỹ thuật ban đầu; không được trình bày chúng như dữ liệu đã kiểm chứng. Agent phải lưu bằng chứng thực nghiệm, công bố hạn chế và ưu tiên hoàn thiện MVP trước khi mở rộng.

## 0. Chỉ dẫn dành cho agent

Bạn là Senior Data Engineer / Data Scientist kiêm ML Engineer. Hãy xây dựng repository hoàn chỉnh có thể tái lập từ dữ liệu đầu vào đến dashboard. Giải thích phương pháp đủ rõ để sinh viên tự bảo vệ được đồ án. Không tự ý thay đổi mục tiêu nghiên cứu, tạo dữ liệu giả để báo cáo như dữ liệu thật, làm đẹp metric bằng cách chọn test set thuận lợi, hay bịa API endpoint, station ID, nguồn dữ liệu, giấy phép hoặc kết quả.

- Kiểm tra repository hiện hữu trước khi sửa; giữ nguyên phần có ích, không ghi đè dữ liệu raw hoặc thay đổi phá vỡ công việc của thành viên khác.
- Triển khai theo từng milestone trong §15. Khi một milestone chưa đạt điều kiện, sửa hoặc ghi blocker có bằng chứng, không đánh dấu hoàn thành giả.
- Dùng tiếng Anh cho code, tên cột, tên file và log; báo cáo, dashboard và hướng dẫn sử dụng ưu tiên tiếng Việt.
- Mọi quyết định khác với đặc tả phải ghi trong `docs/decisions.md`: quyết định, lý do, ảnh hưởng, bằng chứng và ngày.
- Không cần GPU; không dùng LLM, Deep Learning, Kafka, Airflow, Kubernetes hay hệ thống phân tán trong MVP.
- Không scrape trái điều khoản sử dụng; không bypass CAPTCHA, đăng nhập, paywall hay rate limit. Không commit API key, cookie, token hoặc dữ liệu không được phép công bố.
- Khi thiếu credential hoặc nguồn bị chặn, dùng fixture ghi rõ là dữ liệu kiểm thử để hoàn thiện phần mềm; tuyệt đối không đưa fixture vào metric, chart hoặc dataset phát hành. Dừng riêng bước live collection và báo chính xác việc người dùng cần cung cấp.

## 1. Mục tiêu, phạm vi và câu hỏi nghiên cứu

### 1.1 Mục tiêu chính

1. Tái sử dụng dataset nền Kaggle và tham khảo mã thu thập dữ liệu của nhóm DS108 (UIT) trong phạm vi được phép. Tự thu thập thêm dữ liệu, ưu tiên nguồn và trạm có thể xác minh; xây dựng dataset có provenance và cập nhật tăng dần.
2. Phân tích PM2.5 theo thời gian, mùa và điều kiện khí tượng. Nếu đủ nhiều trạm, phân tích khác biệt không gian, không nội suy bản đồ toàn thành phố khi không đủ cơ sở.
3. Dự báo **nồng độ PM2.5 theo giờ (µg/m³) tại các horizon +1h, +6h, +24h**; so sánh với baseline theo thời gian trên test độc lập.
4. Dashboard Streamlit để xem dữ liệu, độ phủ, dự báo, sai số và tùy chọn gợi ý khung giờ có PM2.5 dự báo thấp hơn trong phạm vi lựa chọn.

### 1.2 RQ và thiết kế thực nghiệm

| RQ | Câu hỏi | Kết quả phải bàn giao |
|---|---|---|
| RQ1 | PM2.5 thay đổi theo giờ, ngày, mùa, trạm và khí tượng như thế nào? | EDA, thống kê, effect size/CI, kiểm định có điều kiện, giới hạn suy luận |
| RQ2 | ML có dự báo +1/+6/+24h tốt hơn Persistence và Seasonal Naive không? | Metric theo horizon, trạm, fold; baseline và biểu đồ forecast vs actual |
| RQ3 | Khí tượng và dữ liệu trạm lân cận có tăng giá trị dự báo không? | Ablation trên cùng mẫu đánh giá, báo cáo coverage và chênh lệch MAE |

### 1.3 Phân cấp tính năng

| P0 – bắt buộc | P1 – nếu đủ dữ liệu/thời gian | Ngoài scope |
|---|---|---|
| Crawler ít nhất một nguồn quan trắc hợp lệ, dữ liệu nền, kiểm tra chất lượng, SQLite, Pandas, EDA, 3 horizon, baseline, Linear Regression, Random Forest hoặc Gradient Boosting, backtest, dashboard | 3–6 trạm thật; dự báo khí tượng lưu phiên phát hành; test prospective; gợi ý khung giờ; AQI theo chuẩn đã xác minh; Docker | CF với user giả, dự báo y tế cá nhân, nội suy cấp phường khi thiếu trạm, dự báo toàn Việt Nam, Deep Learning, cam kết metric trước thực nghiệm |

**Fallback:** Nếu chỉ có một trạm đủ tin cậy, hoàn thành dự báo tại trạm đó, đổi mô tả phạm vi thành phân tích chuỗi thời gian tại vị trí quan trắc. Nếu chỉ có dữ liệu mô hình khí quyển, không được gọi là dự báo quan trắc; cần nhóm phê duyệt mục tiêu khác hoặc tìm nguồn quan trắc. Nếu không thu được dữ liệu mới, báo hạn chế và không tuyên bố dataset tự thu thập mới.

## 2. Nguồn dữ liệu và cổng kiểm tra khả thi

### 2.1 Nguồn tham khảo

| ID | Nguồn | Vai trò / điều kiện |
|---|---|---|
| `kaggle_seed` | [HCMC Air Quality 2022–2026](https://www.kaggle.com/datasets/kienuit/ho-chi-minh-city-air-quality-dataset-2022-2026) | Dataset nền; xác minh file, schema, phiên bản, thời gian, trạm, đơn vị, license, provenance; ưu tiên bản raw, không dùng bản đã impute toàn chuỗi để làm nhãn |
| `ds108_reference` | [Repository DS108 – UIT](https://github.com/NguyenTrunqKien/ds108-hcmc-air-quality-2022-2026) | Tham khảo pipeline và notebook `notebooks/01_data_collection.ipynb`; xác minh quyền sử dụng trước khi sao chép |
| `original_provider` | Xác định từ notebook/metadata đã kiểm chứng | Nguồn cập nhật quan trắc ưu tiên; không hardcode endpoint khi chưa kiểm tra |
| `openaq` | [OpenAQ API v3](https://docs.openaq.org/api) | Tìm vị trí/sensor PM2.5, lấy dữ liệu theo giờ; độ phủ TP.HCM phải khảo sát thực tế |
| `open_meteo_archive` | [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) | Dữ liệu khí tượng reanalysis phục vụ EDA và phân tích hồi cứu, không mặc định có sẵn tại thời điểm dự báo |
| `open_meteo_forecast` | [Forecast API](https://open-meteo.com/en/docs), [Single Runs API](https://open-meteo.com/en/docs/single-runs-api) | Dự báo khí tượng có mốc phát hành/khả dụng để dùng cho vận hành và backtest khi đủ dữ liệu |
| `cams_optional` | [Copernicus Atmosphere Monitoring Service](https://atmosphere.copernicus.eu/) | Nguồn mô hình khí quyển; tách biệt với quan trắc, chỉ mở rộng nếu cần |

Lưu ý: README DS108 xác nhận đường dẫn notebook và pipeline dự báo/phân loại AQI. Nội dung notebook thu thập, license mã nguồn, CSV Kaggle và độ phủ các nguồn bổ sung chưa được kiểm tra trực tiếp khi lập đặc tả. Agent phải kiểm tra ở M0, không giả định dữ liệu Kaggle và GitHub giống hệt nhau.

### 2.2 Data audit trước khi viết pipeline đầy đủ

1. Clone repository tham khảo vào thư mục `references/ds108/` (không commit bản sao); lưu URL, commit SHA, ngày truy cập. Kiểm tra `LICENSE`, README, notebook, các script liên quan và điều khoản của nguồn gốc. Nếu chưa có quyền sao chép code, chỉ tham khảo ý tưởng và tự triển khai độc lập; ghi attribution.
2. Tải dataset Kaggle qua cơ chế được phép (Kaggle CLI hoặc import thủ công). Lưu manifest file, kích thước, SHA-256, dataset version và thời gian tải. Không yêu cầu agent điền credential vào mã nguồn. Không commit archive lớn.
3. Đọc notebook để xác minh nguồn gốc, cơ chế phân trang, khoảng ngày cho mỗi request, timezone, định nghĩa timestamp, đơn vị, trường AQI và giới hạn truy cập. Không chạy toàn bộ notebook không kiểm soát; xem code trước, chạy thử 1–7 ngày.
4. Kiểm tra tối thiểu `head`, `dtypes`, `shape`, min/max timestamp, tần suất, danh sách trạm, chất đo, đơn vị, phần trăm missing, duplicate, các giá trị bất thường, cột đã impute và sự thay đổi thiết bị.
5. Tìm các trạm quan trắc bổ sung trong phạm vi TP.HCM đã thống nhất (nêu rõ phạm vi địa lý và phiên bản ranh giới; không mặc định dùng ranh giới hành chính cũ). Lưu tọa độ, upstream location/sensor ID, nhà cung cấp và giai đoạn hoạt động. Không coi nhiều sensor tại cùng một vị trí là nhiều trạm độc lập.
6. Khảo sát tối đa vài trạm tiềm năng theo mẫu thời gian gồm mùa mưa, mùa khô, giai đoạn mới nhất và khoảng overlap với Kaggle. Tính coverage theo giờ dự kiến trong khoảng hoạt động, longest gap, coverage theo tháng và tỷ lệ PM2.5 hợp lệ. Kiểm tra nguồn gốc của hai nhà cung cấp để tránh đếm đôi cùng một cảm biến.
7. Đối chiếu giá trị trên phần overlap nếu có bằng station mapping có bằng chứng + timestamp + parameter + unit. Báo tỷ lệ khớp và chênh lệch, không ép hai nguồn phải giống nhau. Nếu không có PM2.5 concentration thực, không chuyển AQI thành nồng độ bằng công thức suy đoán.

**Đầu ra M0:** `docs/source_audit.md`, `artifacts/audit/source_inventory.csv`, `station_candidates.csv`, `coverage_by_month.csv`, `schema_report.json`, `licenses.md`, một file raw pilot cho từng nguồn được phép. Ghi rõ `verified`, `unverified`, `blocked`, `not_available` cho mỗi nguồn.

**Ngưỡng khởi đầu đề xuất (không phải quy định môn học):** ưu tiên trạm có ≥ 12 tháng và ≥ 70% giờ PM2.5 hợp lệ trong cửa sổ phân tích; mục tiêu 3–6 trạm, tối thiểu 1 trạm. Điều chỉnh trên dữ liệu phát triển, báo lý do, không hạ ngưỡng sau khi xem kết quả test để chọn model/trạm tốt. Nếu dữ liệu quá ngắn cho backtest, giảm số fold hoặc horizon và công bố thay đổi. Chốt `data_freeze_at`, `scope`, nguồn chính và khoảng thời gian phân tích ở M0.

## 3. Kiến trúc và công nghệ

```mermaid
flowchart TD
    A[Kaggle raw / nguồn quan trắc / OpenAQ] --> R[Raw immutable + manifest]
    W[Open-Meteo] --> R
    R --> N[Normalize timestamps units IDs]
    N --> Q[QA quarantine deduplicate]
    Q --> DB[(SQLite canonical data)]
    DB --> E[EDA + thống kê]
    DB --> F[As-of feature builder]
    F --> S[Chronological split / rolling backtest]
    S --> M[Baselines + ML + ablation]
    M --> O[Metrics predictions model bundles]
    DB --> D[Streamlit dashboard]
    E --> D
    O --> D
```

| Thành phần | Công nghệ đề xuất |
|---|---|
| Runtime | Python 3.11, venv, lockfile hoặc requirements đã pin sau khi kiểm thử |
| Thu thập | `requests`, `tenacity` hoặc retry adapter, `python-dotenv` (chỉ local) |
| ETL & database | Pandas, NumPy, SQLite (`sqlite3`), PyArrow/Parquet cho snapshot |
| Kiểm tra chất lượng | Pydantic hoặc schema validation bằng code + pytest |
| ML | scikit-learn, joblib; chỉ dùng XGBoost/LightGBM nếu có lý do và P0 hoàn thành |
| Thống kê / visualization | SciPy, statsmodels tùy nhu cầu; Matplotlib, Seaborn, Plotly |
| UI | Streamlit, đọc DB/artifact đã tạo; không train trong UI |
| Dev | Git, pytest, Ruff; Docker Compose tùy chọn sau khi MVP chạy local |

### 3.1 Cấu trúc repository đích

```text
hcmc-airwatch/
├── README.md
├── TECHNICAL_SPEC.md              # tài liệu này
├── pyproject.toml / requirements.txt
├── .env.example
├── .gitignore
├── configs/
│   ├── project.yaml              # time range, freeze, split, thresholds
│   ├── sources.yaml              # endpoints đã xác minh, không chứa secret
│   ├── stations.yaml             # mapping và trạm được duyệt
│   └── experiments.yaml          # feature sets, horizons, models, seed
├── data/
│   ├── raw/                      # immutable; partition theo source/run
│   ├── staging/                  # normalize, quarantine
│   ├── processed/                # versioned parquet/csv export
│   └── airwatch.sqlite
├── src/airwatch/
│   ├── __init__.py
│   ├── cli.py
│   ├── settings.py
│   ├── contracts.py
│   ├── ingestion/
│   │   ├── base.py               # SourceAdapter, retry, raw persistence
│   │   ├── kaggle_seed.py
│   │   ├── original_provider.py  # chỉ khi audit xác nhận
│   │   ├── openaq.py
│   │   └── open_meteo.py
│   ├── etl/
│   │   ├── normalize.py
│   │   ├── quality.py
│   │   ├── deduplicate.py
│   │   └── load.py
│   ├── storage/
│   │   ├── schema.sql
│   │   ├── migrations/
│   │   └── queries.py
│   ├── analysis/
│   │   ├── eda.py
│   │   └── statistics.py
│   ├── features/
│   │   ├── build.py
│   │   ├── availability.py
│   │   └── split.py
│   ├── modeling/
│   │   ├── baselines.py
│   │   ├── train.py
│   │   ├── backtest.py
│   │   ├── evaluate.py
│   │   └── predict.py
│   └── recommend.py              # optional
├── notebooks/
│   ├── 01_data_audit.ipynb
│   ├── 02_eda_statistics.ipynb
│   └── 03_experiment_analysis.ipynb
├── app/
│   └── streamlit_app.py
├── tests/
│   ├── fixtures/                 # synthetic/mocked; never used for real metrics
│   ├── unit/
│   ├── integration/
│   └── test_no_leakage.py
├── artifacts/
│   ├── audit/
│   ├── figures/
│   └── runs/<run_id>/
├── docs/
│   ├── source_audit.md
│   ├── data_dictionary.md
│   ├── dataset_card.md
│   ├── model_card.md
│   ├── decisions.md
│   └── licenses.md
└── references/                   # gitignored, trừ ghi chú attribution
```

Không để toàn bộ business logic trong notebook. Notebook phải import các hàm trong `src/airwatch`, tái lập được bằng CLI. Commit source, configs mẫu, tests, báo cáo nhẹ; gitignore `.env`, raw, database, model binary, cache. Chỉ phát hành dữ liệu được phép theo license, hoặc phát hành script + manifest thay thế.

### 3.2 CLI bắt buộc

Các lệnh dưới đây là **giao diện đích phải triển khai**, không phải các lệnh đang tồn tại. Dùng `argparse` hoặc Typer, có `--help`, validate tham số, exit code 0 khi thành công; nonzero khi thất bại; log rõ partial failure.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e '.[dev]'

python -m airwatch.cli init-db
python -m airwatch.cli audit --config configs/project.yaml
python -m airwatch.cli import-seed --path /path/to/downloaded/seed
python -m airwatch.cli discover-stations --source openaq
python -m airwatch.cli collect --source openaq --start 2026-10-01 --end 2026-10-08
python -m airwatch.cli collect --source open_meteo_archive --start 2026-10-01 --end 2026-10-08
python -m airwatch.cli collect --source original_provider --incremental
python -m airwatch.cli etl --run-id <collection_run_id>
python -m airwatch.cli quality-report
python -m airwatch.cli freeze --version v0.1.0 --as-of <UTC_ISO_TIMESTAMP>
python -m airwatch.cli eda --dataset v0.1.0
python -m airwatch.cli build-features --dataset v0.1.0
python -m airwatch.cli backtest --dataset v0.1.0 --config configs/experiments.yaml
python -m airwatch.cli evaluate --run-id <frozen_experiment_id> --split test
python -m airwatch.cli predict --run-id <approved_run_id> --station-id <verified_station_id>
pytest -q
streamlit run app/streamlit_app.py
```

`--start/--end` biểu thị khoảng nửa mở `[start, end)` theo UTC trong nội bộ; API adapter chuyển sang quy ước riêng của nguồn rồi lọc lại. Khoảng ngày chỉ minh họa cú pháp, không khẳng định có dữ liệu. `original_provider` phải báo lỗi rõ nếu chưa cấu hình hoặc không được phép thu thập. `freeze` không sửa snapshot cũ. `evaluate --split test` chỉ mở sau khi khóa cấu hình; không tự chạy trong mỗi vòng tuning.

### 3.3 Cấu hình mẫu

```yaml
# configs/project.yaml
project: hcmc-airwatch
canonical_timezone: UTC
report_timezone: Asia/Ho_Chi_Minh
data:
  start_at: null                 # chốt sau audit; mục tiêu từ 2022 nếu có
  freeze_at: null                # UTC, mandatory trước train
  frequency: 1h
  min_station_coverage: 0.70
  min_station_history_months: 12
  target_station_count: 3        # mục tiêu; không bịa ID để đạt số lượng
collection:
  timeout_seconds: 30
  max_attempts: 5
  max_workers: 2
  chunk_days: 7
  overlap_hours: 48
  # Rate limit phải theo điều khoản nguồn; dùng cấu hình riêng từng nguồn
forecast:
  target: pm25_ugm3
  horizons_hours: [1, 6, 24]
  lags_hours: [1, 3, 6, 12, 24, 48, 168]
  rolling_windows_hours: [3, 6, 24, 168]
  max_ffill_hours: 3
  max_staleness_hours: 3
  split_ratios: [0.70, 0.15, 0.15]
  backtest_folds: 3
  seed: 42
```

```dotenv
# .env.example
OPENAQ_API_KEY=
AIRWATCH_DB_PATH=data/airwatch.sqlite
AIRWATCH_RAW_DIR=data/raw
# Các secret bổ sung chỉ khai báo sau khi audit nguồn gốc
```

## 4. Crawler/API: thiết kế thu thập có thể chạy lại

### 4.1 Hợp đồng adapter

Mỗi nguồn có adapter độc lập, cùng giao diện logic:

```python
class SourceAdapter(Protocol):
    source_id: str
    def discover(self) -> Iterable[StationCandidate]: ...
    def fetch(self, station_ref: str, start: datetime, end: datetime) -> Iterable[RawPage]: ...
    def normalize(self, page: RawPage) -> Iterable[CanonicalRecord]: ...
```

`RawPage` mang payload bytes, request metadata đã loại secret, status, `retrieved_at_utc`, checksum, parser version. `CanonicalRecord` tuân thủ §5. Adapter phân biệt `no_data` (request hợp lệ, không có record) với `failed` (lỗi chưa xử lý), không âm thầm trả danh sách rỗng khi API lỗi.

### 4.2 Kế thừa crawler DS108

- Phân tích input/output của notebook; tách phần request, parsing, mapping và date range thành các hàm có test.
- Giữ nguyên ý nghĩa dữ liệu nguồn, không tự thay `AQI` thành `PM2.5`, không đổi CO thành CO2, không bỏ timezone hoặc đơn vị.
- Nếu source có license rõ cho phép tái sử dụng, ghi nguồn + commit, giữ license notice và mô tả phần sửa trong `docs/licenses.md`. Nếu chưa rõ quyền, không sao chép code vào repo; tự viết adapter từ tài liệu và giao diện hợp pháp.
- Mở rộng cấu hình theo station ID và khoảng thời gian, không hardcode một trạm. Kiểm tra 1–7 ngày, rồi mới backfill theo từng chunk có giới hạn.

### 4.3 OpenAQ v3 (adapter bổ sung)

Theo tài liệu chính thức, API v3 dùng header `X-API-Key`. Các resource cần kiểm tra:

```text
GET https://api.openaq.org/v3/locations
GET https://api.openaq.org/v3/locations/{locations_id}/sensors
GET https://api.openaq.org/v3/sensors/{sensors_id}/hours
```

- Đọc [API docs](https://docs.openaq.org/api) để xác minh tham số lọc địa lý (tọa độ/bounding box), phân trang và limit; không suy đoán station ID. Lưu cả danh sách location, sensor, parameter và tọa độ trả về.
- `hours` cung cấp giá trị trung bình theo giờ; dùng `datetime_from`, `datetime_to`, `page`, `limit` theo schema [endpoint](https://docs.openaq.org/api/operations/sensor_hourly_measurements_get_v3_sensors__sensors_id__hours_get). Xác minh chính xác timestamp đầu/cuối kỳ đo và coverage trong response trước khi normalize.
- Lấy sensor có parameter PM2.5, đơn vị phù hợp. Kiểm tra upstream provider, loại thiết bị (nếu có), cờ dữ liệu, khoảng hoạt động. Không mặc định toàn bộ OpenAQ là dữ liệu chuẩn tham chiếu chính thức.
- Lặp trang đến khi nguồn xác nhận hết dữ liệu; chống page lặp bằng checksum, giới hạn số trang và báo lỗi nếu API trả vòng lặp. Lọc lại theo `[start,end)`.
- `401/403`: dừng, báo credential/quyền; `429`: tôn trọng Retry-After; timeout, 408, 5xx: retry có backoff hữu hạn; 400/404: kiểm tra config/endpoint, không retry vô hạn.
- Nguồn cung cấp có thể quy định khác nhau về tái sử dụng dữ liệu; kiểm tra license và attribution từng provider. Không ghi API key trong raw manifest.

### 4.4 Open-Meteo

Ví dụ endpoint tham khảo (xác minh bằng [docs](https://open-meteo.com/en/docs/historical-weather-api)):

```text
GET https://archive-api.open-meteo.com/v1/archive
latitude=<station_lat>&longitude=<station_lon>
start_date=<YYYY-MM-DD>&end_date=<YYYY-MM-DD>
hourly=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,wind_direction_10m
&timezone=GMT&wind_speed_unit=ms
```

Đọc `hourly.time`, `hourly_units`, response coordinates, UTC offset và các mảng tương ứng. Lưu requested coordinates, returned grid coordinates, product/model, retrieval time, units. Kiểm tra số phần tử trong mọi array. `end_date` của nguồn có thể bao gồm ngày cuối, cắt lại theo khoảng nội bộ. Dữ liệu reanalysis không phải quan trắc trực tiếp tại trạm.

Phân biệt 3 chế độ:

| Chế độ | Cho phép sử dụng |
|---|---|
| Historical reanalysis | EDA/hồi cứu và ablation hồi cứu có nhãn rõ; không mặc định khả dụng real-time, kể cả giá trị ở t |
| Forecast snapshot | Ghi thời điểm thực sự nhận dữ liệu, valid time và model run nếu có; dùng khi `available_at <= forecast_origin` |
| Archived individual runs | Dùng cho backtest nếu xác minh độ phủ và thời điểm khả dụng; init time khác release time, phải cộng độ trễ được chứng minh |

Không dùng chuỗi Historical Forecast được ghép từ nhiều run như bằng chứng rằng dự báo +24h đã có tại t. Nếu chưa có archive run đủ tốt, báo kết quả ablation khí tượng là **retrospective**, đánh giá vận hành P0 bằng pollution-only; trong giai đoạn mới tự lưu forecast snapshot để thử nghiệm prospective. Không dùng reanalysis ngày mai như feature online.

### 4.5 Incremental collection / idempotency

### 4.6 Sơ đồ luồng thu thập dữ liệu

```mermaid
sequenceDiagram
    autonumber
    participant S as Scheduler / CLI
    participant A as Source Adapter
    participant R as Raw Storage
    participant E as ETL
    participant D as SQLite
    participant Q as QC Report

    S->>A: collect(source, start, end, station)
    A->>A: validate config, rate limit, retry
    A->>R: write raw response + manifest
    S->>E: etl(run_id)
    E->>E: normalize timestamps, units, station IDs
    E->>E: deduplicate, quarantine bad rows
    E->>D: upsert canonical tables
    E->>Q: generate quality report
```



1. Đọc watermark thành công gần nhất theo source + station/sensor + parameter. Chọn `start = watermark - overlap_hours` để nhận bản ghi đến muộn; `end = min(requested_end, current_utc)` đối với quan trắc.
2. Chia cửa sổ thành chunk nhỏ, phân trang; giới hạn concurrency/rate theo nguồn. Dùng timeout, retry exponential backoff + jitter, tôn trọng `Retry-After`. Không lấy ngày tương lai cho dữ liệu quan trắc.
3. Ghi payload raw vào file tạm rồi rename nguyên tử; ghi SHA-256, run ID, page, khoảng thời gian, URL không chứa secret, HTTP status. Không sửa raw đã lưu.
4. Parse, normalize, QA; lưu rejected records kèm lý do trong quarantine. Ghi số raw, normalized, invalid, inserted, updated, duplicate, conflicting.
5. Commit dữ liệu và watermark trong cùng transaction logic sau khi **toàn bộ chunk** hoàn tất; nếu trang giữa chừng lỗi, không tiến watermark qua vùng thiếu. Khi chạy lại, dedup bằng natural key.
6. Lưu log `SUCCESS`, `PARTIAL`, `FAILED` và danh sách chunk cần retry. Tránh chạy hai collector cùng source/station bằng lock (file lock hoặc transaction). SQLite một writer, nhiều reader.
7. Sau khi chạy thành công, report độ phủ và ngày quan trắc mới nhất. Không coi crawler chạy OK là dữ liệu đủ mới; báo `stale` khi chưa nhận bản ghi mới.

Có thể dùng cron/Task Scheduler chạy theo giờ/ngày trên máy nhóm sau khi xác minh rate limit. Scheduling không phải yêu cầu P0; một lệnh incremental chạy được và được test là đủ.

## 5. Data contracts và SQLite

### 5.1 Quy ước dữ liệu

- Timestamp lưu ở UTC, ISO 8601 đồng nhất `YYYY-MM-DDTHH:MM:SSZ`; chuyển `Asia/Ho_Chi_Minh` khi tính giờ/ngày địa phương và hiển thị. Timestamp naive chỉ localize nếu tài liệu nguồn xác nhận timezone. DST/offset không được tự suy đoán.
- Dùng `period_start_utc`, `period_end_utc` cho kỳ đo. Quy ước hourly feature dùng **cuối kỳ đo** `event_time_utc = period_end_utc`; nếu nguồn ghi thời gian đầu kỳ, đổi sang cuối kỳ theo tài liệu. Không làm tròn tùy tiện.
- `available_at_utc` là thời điểm số liệu có thể dùng (provider release nếu có bằng chứng; hoặc thời điểm lần đầu hệ thống nhận), khác `retrieved_at_utc`. Với lịch sử tải hồi cứu, nếu thiếu release time, lưu NULL, chỉ dùng quy tắc availability giả định được công bố (xem §8). Không dùng ngày tải hồi cứu làm giả ngày phát hành.
- `pm25`, `pm10` chuẩn hóa µg/m³ nếu đơn vị nguồn xác minh; chuyển mg/m³ bằng ×1000. ppb/ppm sang khối lượng cần thông tin khí, nhiệt độ, áp suất và chuẩn phù hợp; không tự chuyển nếu thiếu. `CO`, `CO2`, `NO2`, `O3` là các đại lượng riêng. AQI/index không phải nồng độ.
- Trạm canonical không được gộp chỉ dựa trên tên hoặc tọa độ gần nhau. ID bền vững, mapping có bằng chứng và version. Hai sensor cùng trạm có thể khác loại thiết bị; giữ sensor ID riêng.
- `quality_flag`: `valid`, `suspect`, `invalid`; lý do chi tiết riêng. `data_kind`: `observation`, `reanalysis`, `forecast`, `simulation`. Không trộn thành một ground truth.
- Missing = NULL/NaN, không phải 0. Không sửa raw hay điền khuyết nhãn. Giá trị quan trắc hợp lệ bằng 0 giữ nguyên nếu phù hợp thiết bị.

### 5.2 Schema SQL đề xuất

Agent có thể thêm cột hoặc bảng nhưng không bỏ provenance, natural key và khả năng phân biệt các revision. Bật `PRAGMA foreign_keys=ON` mỗi kết nối; WAL mode và busy timeout phù hợp máy local. Migration có version.

```sql
CREATE TABLE IF NOT EXISTS sources (
  source_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  homepage TEXT NOT NULL,
  license_url TEXT,
  attribution TEXT,
  terms_checked_at TEXT
);

CREATE TABLE IF NOT EXISTS stations (
  station_id TEXT PRIMARY KEY,
  station_name TEXT NOT NULL,
  latitude REAL CHECK(latitude BETWEEN -90 AND 90),
  longitude REAL CHECK(longitude BETWEEN -180 AND 180),
  station_type TEXT,
  evidence_url TEXT,
  active_from_utc TEXT,
  active_to_utc TEXT
);

CREATE TABLE IF NOT EXISTS station_aliases (
  source_id TEXT NOT NULL REFERENCES sources(source_id),
  source_station_id TEXT NOT NULL,
  station_id TEXT NOT NULL REFERENCES stations(station_id),
  mapping_evidence TEXT NOT NULL,
  mapping_version TEXT NOT NULL,
  PRIMARY KEY(source_id, source_station_id)
);

CREATE TABLE IF NOT EXISTS collection_runs (
  run_id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES sources(source_id),
  started_at_utc TEXT NOT NULL,
  finished_at_utc TEXT,
  status TEXT NOT NULL CHECK(status IN ('RUNNING','SUCCESS','PARTIAL','FAILED')),
  config_hash TEXT NOT NULL,
  raw_count INTEGER DEFAULT 0,
  inserted_count INTEGER DEFAULT 0,
  duplicate_count INTEGER DEFAULT 0,
  rejected_count INTEGER DEFAULT 0,
  error_summary TEXT
);

CREATE TABLE IF NOT EXISTS raw_files (
  raw_id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES collection_runs(run_id),
  relative_path TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  retrieved_at_utc TEXT NOT NULL,
  request_meta_json TEXT NOT NULL,
  parser_version TEXT,
  http_status INTEGER
);

CREATE TABLE IF NOT EXISTS air_observations (
  observation_id INTEGER PRIMARY KEY,
  station_id TEXT NOT NULL REFERENCES stations(station_id),
  source_id TEXT NOT NULL REFERENCES sources(source_id),
  source_sensor_id TEXT NOT NULL,
  parameter TEXT NOT NULL,
  period_start_utc TEXT NOT NULL,
  period_end_utc TEXT NOT NULL,
  value REAL,
  unit TEXT NOT NULL,
  raw_value TEXT,
  raw_unit TEXT,
  available_at_utc TEXT,
  retrieved_at_utc TEXT NOT NULL,
  quality_flag TEXT NOT NULL CHECK(quality_flag IN ('valid','suspect','invalid')),
  quality_reason TEXT,
  raw_id TEXT NOT NULL REFERENCES raw_files(raw_id),
  CHECK(period_end_utc > period_start_utc),
  UNIQUE(source_id, source_sensor_id, parameter, period_start_utc, period_end_utc)
);

CREATE TABLE IF NOT EXISTS observation_revisions (
  revision_id INTEGER PRIMARY KEY,
  observation_id INTEGER NOT NULL REFERENCES air_observations(observation_id),
  old_record_json TEXT NOT NULL,
  replaced_at_utc TEXT NOT NULL,
  replacement_raw_id TEXT NOT NULL REFERENCES raw_files(raw_id)
);

CREATE TABLE IF NOT EXISTS weather (
  weather_id INTEGER PRIMARY KEY,
  station_id TEXT NOT NULL REFERENCES stations(station_id),
  source_id TEXT NOT NULL REFERENCES sources(source_id),
  product_id TEXT NOT NULL,
  data_kind TEXT NOT NULL CHECK(data_kind IN ('observation','reanalysis','forecast','simulation')),
  valid_time_utc TEXT NOT NULL,
  run_key TEXT NOT NULL,  -- non-null: forecast run/snapshot ID or explicit archive version
  model_init_utc TEXT,
  available_at_utc TEXT,
  retrieved_at_utc TEXT NOT NULL,
  temperature_c REAL,
  relative_humidity_pct REAL,
  precipitation_mm REAL,
  wind_speed_ms REAL,
  wind_direction_deg REAL,
  grid_latitude REAL,
  grid_longitude REAL,
  raw_id TEXT NOT NULL REFERENCES raw_files(raw_id),
  UNIQUE(station_id, source_id, product_id, data_kind, valid_time_utc, run_key)
);

CREATE TABLE IF NOT EXISTS watermarks (
  source_id TEXT NOT NULL REFERENCES sources(source_id),
  source_sensor_id TEXT NOT NULL,
  parameter TEXT NOT NULL,
  completed_until_utc TEXT NOT NULL,
  run_id TEXT NOT NULL REFERENCES collection_runs(run_id),
  PRIMARY KEY(source_id, source_sensor_id, parameter)
);

CREATE INDEX IF NOT EXISTS idx_air_station_time
  ON air_observations(station_id, parameter, period_end_utc);
CREATE INDEX IF NOT EXISTS idx_weather_asof
  ON weather(station_id, valid_time_utc, available_at_utc);
```

Nếu sensor ID không tồn tại ở nguồn, tạo ID deterministic theo source + verified station + parameter + measurement stream, ghi rõ quy tắc. Không dùng `NULL` trong natural key. Revision: cùng key, cùng normalized payload thì skip; khác payload thì lưu revision, dùng chính sách chọn phiên bản được mô tả (không thay bừa). Snapshot train phải cố định và có khả năng tái lập; backtest strict as-of phải chọn revision đã có tại origin nếu biết. Nếu không biết, ghi hạn chế revision leakage.

### 5.3 Bảng feature/prediction (Parquet)

| Dataset | Khóa | Trường tối thiểu |
|---|---|---|
| `hourly_panel` | station_id, event_time_utc | pm25_observed, quality_flag, source_id, available_at_utc, raw_id, meteo variables (nếu join hợp lệ), gap indicators |
| `features_h01/h06/h24` | station_id, origin_utc | target_time_utc, y_true, target_is_observed, split, feature columns, max_feature_available_at, availability_mode |
| `predictions` | run_id, fold, model_id, feature_set, station_id, origin_utc, horizon_h | target_time_utc, y_true (nullable), y_pred, baseline predictions, status, issued_at (nếu live), model_version |
| `metrics` | run_id, split, fold, model_id, feature_set, station_id/group, horizon_h | n_expected, n_scored, coverage, MAE, RMSE, bias, baseline_skill |

Parquet snapshot cố định theo `data_version`, checksum + row count + schema + nguồn. Dữ liệu label có thể nằm cùng file feature nhưng `X` phải lấy từ whitelist; không dùng `df.drop('target')` rồi vô tình đưa y_true/target quality vào feature. Export thêm CSV gọn để giảng viên đọc; không xuất key/cookie hoặc raw request chứa secret.

### 5.4 SQL và Pandas phục vụ môn học

### 5.5 Sơ đồ quan hệ dữ liệu (mức logic)

```mermaid
erDiagram
    STATIONS ||--o{ MEASUREMENTS : has
    SOURCES ||--o{ MEASUREMENTS : provides
    PARAMETERS ||--o{ MEASUREMENTS : defines
    STATIONS ||--o{ WEATHER_HOURLY : has
    COLLECTION_RUNS ||--o{ RAW_FILES : produces
    COLLECTION_RUNS ||--o{ ETL_RUNS : triggers
    ETL_RUNS ||--o{ QC_ISSUES : logs
    DATASETS ||--o{ FEATURE_ROWS : contains
    DATASETS ||--o{ PREDICTIONS : contains
    MODEL_RUNS ||--o{ PREDICTIONS : generates

    STATIONS {
        string station_id PK
        string station_name
        float latitude
        float longitude
        string city
    }
    MEASUREMENTS {
        string measurement_id PK
        string station_id FK
        string source_id FK
        string parameter_id FK
        datetime observed_at_utc
        float value
        string unit
    }
    WEATHER_HOURLY {
        string weather_id PK
        string station_id FK
        datetime valid_at_utc
        float temperature_c
        float humidity_pct
        float wind_speed_ms
    }
    MODEL_RUNS {
        string model_run_id PK
        string model_name
        int horizon_h
        string feature_set
    }
```



Tạo `sql` query/view cho coverage, hourly/daily aggregate, missing data, JOIN station metadata, `GROUP BY` theo tháng, subquery tìm trạm đủ dữ liệu, `NOT EXISTS` tìm missing metadata. Ví dụ (chỉ sau khi đã chọn một sensor canonical/trạm):

```sql
SELECT s.station_id, s.station_name,
       COUNT(*) AS n_rows, COUNT(a.value) AS n_values,
       AVG(a.value) AS mean_pm25
FROM stations s
JOIN air_observations a ON a.station_id = s.station_id
WHERE a.parameter = 'pm25' AND a.unit = 'ug/m3'
  AND a.quality_flag = 'valid'
GROUP BY s.station_id, s.station_name;
```

Query ví dụ trên không phải cách đếm số giờ unique nếu có nhiều nguồn/sensor; pipeline thật cần view canonical trước. Pandas dùng `merge(validate=...)`, `groupby`, `pivot_table`, resample, reindex, rolling; kiểm tra số dòng trước/sau JOIN, không nhân bản record do many-to-many. SQLite aggregate ngày UTC khác ngày địa phương; tính `local_date` rõ ràng.

## 6. ETL và Data Quality

### 6.1 Pipeline

- Raw → parse theo schema nguồn → normalize timestamps, units, station mapping → validate → quarantine hoặc canonical → chọn nguồn/sensor primary theo trạm → hourly grid → snapshot.
- Reindex mỗi trạm trên lưới giờ liên tục trong khoảng hoạt động đã biết; không `shift` theo dòng dữ liệu có khoảng trống. Không tạo hàng trước khi trạm hoạt động rồi tính thiếu như outage.
- Tần suất sub-hourly: tổng hợp mean PM2.5 theo giờ chỉ khi đủ số sample/coverage, ngưỡng dựa vào tần suất thiết bị; không tái tổng hợp hourly mean sai trọng số. Với dữ liệu daily không nội suy lên hourly để làm nhãn.
- Đồng bộ khí tượng theo vị trí mapping và valid time có cùng ý nghĩa interval; gió hướng vòng tròn nên encode sin/cos, không lấy trung bình góc trực tiếp. Precipitation là lượng theo kỳ; tránh cộng hoặc shift sai.
- Nếu nhiều source đo cùng sensor, chọn primary theo provenance/coverage trong development và giữ secondary để đối chiếu; không trung bình hai stream khác thiết bị vô điều kiện. Nếu switch sensor theo thời gian, ghi discontinuity và sensitivity analysis.

### 6.2 Quy tắc chất lượng

| Kiểm tra | Hành động |
|---|---|
| Timestamp parse lỗi, kỳ đo ngược, tọa độ ngoài miền | Quarantine; lưu raw và reason |
| PM2.5 âm hoặc non-finite; unit không rõ | Invalid/missing cho phân tích chính; không clamp về 0 |
| Độ ẩm ngoài 0–100%, gió âm, góc không hợp lệ | Flag invalid; xác minh quy ước provider |
| Đỉnh PM2.5 cao, IQR outlier | Flag suspect để kiểm tra context/cảm biến; không tự xóa chỉ vì cao |
| Cảm biến đứng giá trị bất thường nhiều giờ | Flag nghi ngờ dựa trên quy tắc train/audit; phân tích riêng, không sửa raw |
| Duplicate cùng natural key | Nếu cùng nội dung skip; nếu khác revision và có log |
| Thiếu target | Không impute target, không đánh giá trên target đã điền |
| Thiếu feature | Forward-fill ngắn có giới hạn và indicator; median imputation fit train hoặc model có native missing handling; không backward-fill/interpolate hai phía |
| Dữ liệu stale | Báo last valid observation và tuổi dữ liệu; từ chối dự báo nếu vượt giới hạn đã chốt hoặc fallback minh bạch |

Ngưỡng outlier vật lý hoặc drift phải có tài liệu thiết bị/nguồn; không tự đặt ngưỡng để loại sự kiện ô nhiễm thật. Label dùng observation `valid` và không impute; với `suspect`, báo sensitivity nếu có đủ cơ sở. Có cả biểu đồ trước/sau ETL.

### 6.3 Báo cáo QC

`artifacts/audit/quality_summary.json` và CSV theo source/station/month: expected hours, actual unique valid hours, missing ratio, duplicate count, unit conflicts, longest gap, number of rejected records, first/last timestamp, missingness theo cột, stale hours, overlap. Tách coverage raw và sau cleaning; không tăng coverage quan trắc bằng imputation. Báo tỷ lệ dữ liệu mới do nhóm thu thập theo **unique canonical hours ngoài snapshot nền** và tỷ lệ overlap, không dùng số request thay cho dữ liệu mới.

**Data freeze:** snapshot vào `data/processed/<version>/`, bao gồm manifest, `hourly_panel.parquet`, metadata, file QC. Manifest ghi `source_versions`, `raw_hashes`, `etl_commit`, `config_hash`, `created_at`, `freeze_at`, `row_count`, `time_range`, `units`, `station_ids`, `known_limitations`. Giữ tập prospective riêng; không nối vào training của mô hình đã khóa.

## 7. EDA, thống kê và trực quan hóa (RQ1)

### 7.1 Phân tích bắt buộc

- Thống kê mô tả PM2.5 theo trạm, mean/median/std/IQR/quantile 90/95/99, số giờ quan sát; histogram hoặc ECDF để thấy skew; không giả định chuẩn.
- Time-series theo ngày/tuần, boxplot theo giờ địa phương/tháng/mùa; heatmap hour × day-of-week hoặc month; missingness timeline; mỗi chart có đơn vị, trạm, thời gian, số mẫu hoặc coverage.
- Phân nhóm mùa theo quy ước được ghi trước (ví dụ mùa mưa tháng 5–11, mùa khô tháng 12–4, xác nhận theo bối cảnh địa phương); không gán quan hệ nhân quả cho mùa. So sánh cùng trạm, giai đoạn và độ phủ phù hợp.
- Scatter/hexbin PM2.5 với nhiệt độ, độ ẩm, gió, mưa; Spearman hoặc Pearson có lý do; xử lý góc gió theo circular variables, không coi góc 359° và 1° xa nhau.
- Phân tích ngày làm việc/cuối tuần, ngày lễ/Tết nếu có lịch đáng tin cậy; ghi rõ biến gây nhiễu (mùa, khí tượng, thay đổi cảm biến, đô thị hóa). Không kết luận ô nhiễm do giao thông hoặc công nghiệp nếu không đo nguồn phát thải.
- So sánh đa trạm trên thời gian overlap, dữ liệu hợp lệ, cùng đơn vị; ghi nguồn và loại thiết bị. Không vẽ heatmap địa lý liên tục từ một hoặc vài trạm.

### 7.2 Kiểm định

Chọn 1–2 giả thuyết trước khi xem test, ví dụ chênh lệch PM2.5 mùa mưa/khô hoặc giữa giờ cao điểm và ngoài cao điểm. Dữ liệu hourly có tự tương quan, không dùng t-test độc lập trên toàn bộ giờ như thể IID. Có thể tổng hợp daily medians, kiểm tra autocorrelation, dùng block bootstrap theo ngày/tuần hoặc permutation phù hợp cấu trúc thời gian. Ghi phương pháp, block length, sample size, CI 95%, effect size, p-value nếu kiểm định hợp lệ; nếu thử nhiều nhóm, điều chỉnh multiple comparisons hoặc ghi exploratory. Không xem p-value nhỏ là bằng chứng nhân quả.

### 7.3 Figure artifacts

Tối thiểu 6 hình: coverage/missingness, time-series, histogram, boxplot, scatter/correlation, forecast vs actual (sau ML). Bổ sung line plot metric theo horizon, error bars theo fold/block, seasonal heatmap. Export PNG có nhãn trục + dữ liệu CSV nguồn. EDA trên development cho quyết định mô hình; báo cáo test mô tả sau khi khóa mô hình và không đổi pipeline theo đó.

## 8. Định nghĩa dự báo và chống Data Leakage

### 8.1 Bài toán chính

Tại thời điểm phát hành dự báo `t` (UTC, lưới giờ), dự báo trung bình PM2.5 của giờ **kết thúc tại `t+h`**, với `h ∈ {1,6,24}`. Dự báo +1h không được hiểu là phân loại AQI của chính giờ t. Dùng **direct multi-horizon forecasting**: train một model riêng cho mỗi horizon; không dùng nhãn tương lai làm input recursive.

```text
origin_utc = t
horizon_hours = h
target_time_utc = t + h hours
y_true = observed PM2.5 ending at target_time_utc
X(t) = thông tin đã khả dụng tại hoặc trước t
```

Mọi sample có target thiếu/invalid phải giữ status trong coverage report nhưng loại khỏi scored set. Label không điền khuyết, không dùng CAMS/reanalysis làm label quan trắc.

### 8.2 Hai mức đánh giá availability

| Mode | Ý nghĩa |
|---|---|
| `strict_asof` | Dùng release/first-seen time có bằng chứng; chọn record/revision và forecast run với `available_at <= t`. Dùng cho dữ liệu prospective và nguồn có lịch sử phát hành xác minh được |
| `historical_assumed` | Dữ liệu lịch sử không có release time; giả định một độ trễ bảo thủ được ghi rõ theo source, kiểm tra sensitivity, không tuyên bố backtest real-time tuyệt đối |

Chỉ dùng latest PM2.5 khi kỳ đo đã kết thúc và bản ghi đã khả dụng. Nếu dữ liệu được công bố chậm, ví dụ kỳ đo kết thúc ở t nhưng chưa xuất hiện, feature tại t phải dùng giá trị cũ hơn hoặc missing. Không dùng cùng một bản đã sửa trong tương lai để giả lập biết revision trước khi phát hành. Nếu không tái tạo được lịch sử revision, báo giới hạn. Ghi `availability_mode` và coverage theo mode trong metric.

### 8.3 Feature engineering

| Feature set | Thành phần |
|---|---|
| F0 | Lịch địa phương: hour, day-of-week, month, weekend, sin/cos giờ và ngày; có thể dùng target calendar vì đã biết trước |
| F1 (P0) | F0 + PM2.5 mới nhất khả dụng, lags 1/3/6/12/24/48/168h; rolling mean/std/min/max 3/6/24/168h; trend/difference; count/missing fraction, age since last observation |
| F2 (RQ3) | F1 + khí tượng đã có tại origin hoặc archived forecast có thời điểm khả dụng hợp lệ; nếu dùng reanalysis thì label experiment retrospective và không dùng làm bằng chứng online |
| F3 (P1) | F2 + PM2.5 các trạm lân cận có dữ liệu khả dụng trước t; nếu F2 strict không khả thi, so F1 vs F1+neighbor riêng |

Lags phải đúng **elapsed clock hours** trên hourly grid, không lấy dòng thứ k trước đó nếu có gap. Rolling windows chỉ chứa giờ đã kết thúc/khả dụng, nếu cố định lưới và cho phép x(t) thì có thể rolling tới t; nếu x(t) không có, sử dụng cửa sổ kết thúc ở giờ trước/flag missing. Không `center=True`. Nếu dùng `shift(1).rolling(...)`, ghi rõ cửa sổ loại t. Rolling có `min_periods`/valid count, không fill gap dài. Tất cả `groupby(station_id)`; không để giá trị trạm A chảy sang trạm B.

Ví dụ pseudocode cho một nguồn có độ trễ giả định cố định `delay_h` trong backtest, chỉ áp dụng khi giả định đã công bố:

```python
# Panel đã reindex đầy đủ theo giờ cho từng station; x = target sạch, chưa impute
# available(t) = x(t-delay_h). Với availability thay đổi phải dùng as-of lookup thật.
known = x.shift(delay_h)
for lag in [1, 3, 6, 12, 24, 48, 168]:
    # giá trị đúng t-lag; nếu lag < delay, không khả dụng
    feat[f'pm25_lag_{lag}h'] = x.shift(lag) if lag >= delay_h else np.nan
feat['pm25_latest_slot'] = known
feat['pm25_roll_mean_24h'] = known.rolling(24, min_periods=12).mean()
feat['pm25_roll_std_24h'] = known.rolling(24, min_periods=12).std()
feat['y_true'] = x.shift(-h)      # target ONLY; không nằm trong whitelist X
```

Đây chỉ là minh họa; nếu gap hoặc revision, `latest available` phải tìm đúng record hợp lệ, có staleness, không đồng nhất với `latest_slot`. Với weather forecast, JOIN theo `station_id + valid_time`, lọc `available_at <= origin`, chọn run khả dụng mới nhất trong cùng product đã chốt; không dùng `nearest` có thể trỏ tới tương lai. Với neighbor, chỉ chọn station mapping đã xác nhận; tính khoảng cách Haversine; chọn top k theo địa lý và coverage train, không theo test accuracy.

### 8.4 Split và backtest

### 8.5 Sơ đồ chống data leakage

```mermaid
flowchart LR
    A[Observed PM2.5 at time t] --> B[Feature builder]
    W[Weather available as-of t] --> B
    C[Calendar features at t] --> B
    B --> X[Training row indexed by time t]
    X --> Y[Predict target at t+h]

    Z[Observed PM2.5 at t+h]
    Z -. forbidden as feature .-> B
    F[Future weather not yet available at t]
    F -. forbidden unless using archived forecast issued before t .-> B
```



- Chia timeline theo **mốc thời gian chung** cho mọi trạm, không random split theo dòng. Đề xuất 70/15/15 theo thời gian, chốt ngày cụ thể dựa trên coverage/độ dài trước khi xem metric test. Lưu trong `splits.json`.
- Dùng các khoảng `[start, end)` cho train, validation, test. Sample chỉ thuộc split khi **cả `origin_utc` và `target_time_utc` trong cùng khoảng**. Purge các origin cuối train/val mà label vượt biên; horizon lớn nhất 24h có thể dùng làm gap chung để đơn giản. Các mốc lag trước đầu split được phép dùng vì là dữ liệu quá khứ, không phải nhãn tương lai.
- Trong train dùng expanding-window rolling backtest (3 folds nếu đủ dữ liệu), mỗi fold có train prefix, validation block liên tiếp và purge boundary. Không dùng `KFold(shuffle=True)`; nếu `TimeSeriesSplit`, phải group theo unique origin timestamps và purge theo thời gian, không `gap=24 rows` trên panel đa trạm.
- Fit scaler, imputer, encoder, feature selector và model chỉ trên train của fold. Hyperparameter tuning giới hạn (5–12 cấu hình/model là đủ), chọn theo MAE mean trên các fold. Không chọn station, feature, thresholds dựa trên test.
- Sau khi chọn model/feature, có thể refit trên train + validation trước test cutoff với purge tương ứng; ghi model configuration và hash. Test được mở một lần cho báo cáo cuối. Nếu đổi mô hình sau khi xem test, ghi đó là development và cần test mới.
- Nếu thu được dữ liệu sau model freeze: thu thập theo lịch, lưu prediction trước khi target xuất hiện, đánh giá khi target thật có mặt; không tạo "prospective" predictions sau khi biết outcome.

**Ví dụ split:** train đến 2025-10-01T00:00Z (exclusive), validation đến 2026-01-01T00:00Z (exclusive), test từ 2026-01-01T00:00Z. Chỉ minh họa, không giả định dataset đủ đến những ngày này. Với +24h, sample origin 2025-09-30T12:00Z có target sau cutoff nên không thuộc train.

## 9. Modeling và evaluation (RQ2/RQ3)

### 9.1 Baselines bắt buộc

1. **Persistence**: dự báo bằng PM2.5 gần nhất đã khả dụng tại origin, không vượt giới hạn stale; nếu không có, báo không dự báo.
2. **Seasonal Naive**: đối với `h <= 24`, sử dụng PM2.5 tại `target_time - 24h` nếu quan sát đó đã khả dụng ở t. Ví dụ +6h dự báo bằng t−18h, +24h dự báo bằng t nếu đã nhận. Nếu unavailable, dùng cùng giờ của ngày trước nữa (`target_time - 48h`), hoặc fallback đã xác định trước. Ghi coverage/fallback riêng. Không lấy `y(t-24)` cho mọi horizon mà gọi là seasonal naive cùng giờ mục tiêu.
3. Tùy chọn climatology theo station × local hour/day-of-week, median fit train; hữu ích khi thiếu baseline slot.

### 9.2 ML

- `LinearRegression` hoặc Ridge (có imputer/scaler fit train; one-hot station nếu pooled model). Linear Regression là baseline ML đơn giản.
- `RandomForestRegressor` (giới hạn depth/min_samples_leaf, n_estimators vừa phải, random_state cố định) hoặc `HistGradientBoostingRegressor`. Khuyến nghị so cả hai nếu thời gian cho phép, không bắt buộc.
- Một trạm: model riêng theo horizon. Nhiều trạm: pooled model có station metadata/one-hot và lịch; đánh giá theo từng trạm; model riêng từng trạm tùy chọn. Trạm chưa thấy khi train cần xử lý rõ, không tuyên bố khả năng cold-start nếu chưa kiểm thử.
- Không cần deep learning. Dùng CPU, giới hạn n_jobs tùy máy. Không fit trên test hay dùng metric test để early stopping. Với HGB, tắt internal random validation/early stopping nếu không bảo đảm temporal split; tune bên ngoài qua rolling folds.
- Dự báo âm: có thể clip về 0 cho tất cả model theo quy tắc xác định trước, lưu raw prediction và báo số lần clip. Không clip target hoặc đỉnh ô nhiễm cao để đẹp MAE.
- Model bundle: pipeline đã fit, feature whitelist/order, train cutoff, horizon, data version, seed, sklearn version, hyperparameters, station scope, availability mode, metrics validation, commit/config hash. `joblib.load` chỉ với artifact tin cậy do nhóm tạo.

### 9.3 Ma trận thực nghiệm tối thiểu

| Experiment | Horizon | Feature set | Model |
|---|---|---|---|
| E1 | 1/6/24 | Persistence | Baseline |
| E2 | 1/6/24 | Seasonal Naive | Baseline |
| E3 | 1/6/24 | F1 | Linear/Ridge |
| E4 | 1/6/24 | F1 | Random Forest hoặc Gradient Boosting |
| E5 | 1/6/24 | F2 | Cùng model family, cấu hình hợp lý đã chốt trên dev |
| E6 (nếu đủ điều kiện) | 1/6/24 | F3 | Cùng model family, kiểm soát availability |

Ablation chính so F1/F2/F3 trên **cùng tập origin–target–station có nhãn thật**; nếu feature mới làm giảm số sample, báo riêng coverage trên toàn eligible set và metric trên common support. Có thể giữ hyperparameter giống nhau để cô lập feature effect hoặc tune từng feature set với budget tương đương; chọn cách trước. Nếu F2 hồi cứu, không so kết quả hồi cứu với strict as-of rồi kết luận cải thiện online. Nếu không có neighbor, đánh dấu E6 not applicable.

### 9.4 Metrics

### 9.5 Sơ đồ pipeline huấn luyện và đánh giá

```mermaid
flowchart TD
    A[Canonical dataset freeze] --> B[Build as-of features]
    B --> C[Rolling folds]
    C --> D1[Persistence]
    C --> D2[Seasonal Naive]
    C --> D3[Linear Regression]
    C --> D4[Random Forest / Gradient Boosting]
    D1 --> E[Validation metrics]
    D2 --> E
    D3 --> E
    D4 --> E
    E --> F[Model selection on validation only]
    F --> G[Refit on train+validation if policy allows]
    G --> H[Final locked test evaluation]
    H --> I[Artifacts: predictions, metrics, plots, model card]
```



- MAE = mean(|y − ŷ|) là chỉ số chính, đơn vị µg/m³; RMSE = sqrt(mean((y−ŷ)²)) nhạy với đỉnh; mean bias = mean(ŷ−y). R² tùy chọn, có thể âm; không dùng Accuracy cho regression.
- Skill so baseline: `1 - MAE_model / MAE_baseline` trên cùng scored rows; nếu baseline MAE = 0, skill không xác định. Không hứa cải thiện bao nhiêu % trước chạy.
- Báo n_expected origin, n_valid_targets, n_predictions, n_scored; prediction coverage và label coverage riêng. Tất cả model so sánh trên intersection các mẫu valid, đồng thời báo operational coverage để không hưởng lợi do bỏ mẫu khó. Nêu cả micro average và macro average theo station nếu đủ trạm, không chỉ một số tổng hợp.
- Phân tích lỗi theo giờ, mùa, trạm, horizon và PM2.5 cao (ngưỡng percentile 90/95 lấy từ train, hoặc ngưỡng chuyên ngành có nguồn phù hợp). Báo số mẫu và CI; không làm đẹp kết quả bằng cách cắt đỉnh test.
- CI cho chênh lệch MAE so baseline bằng paired block bootstrap theo thời gian; nếu đa trạm giữ cấu trúc phụ thuộc bằng block thời gian chung. Có thể dùng fold variability nếu số mẫu ít, nêu hạn chế. Không bootstrap từng dòng IID một cách máy móc.
- Optional AQI classification chỉ sau xác minh standard (VN/US...), averaging/NowCast, breakpoints, chất ô nhiễm và công thức; không lấy concentration hourly đưa thẳng vào chuẩn yêu cầu 24h mean. Dự báo AQI từ dữ liệu tương lai phải có label tại tương lai. Không dùng PM2.5(t+h) để dự đoán AQI(t+h) trước khi biết nó. Nếu chưa xác minh chuẩn, bỏ AQI khỏi headline.

Bảng kết quả mẫu (KHÔNG điền metric giả):

```csv
run_id,split,fold,station_id,horizon_h,model_id,feature_set,availability_mode,n_expected,n_scored,coverage,mae,rmse,bias,skill_vs_persistence
```

**Điều kiện thành công:** hoàn thành thực nghiệm và giải thích cả kết quả âm. ML không vượt baseline vẫn là kết quả khoa học hợp lệ; nếu baseline tốt hơn, triển khai baseline làm default và báo lý do. Không dùng test để chọn default trong báo cáo đánh giá; quyết định vận hành sau test phải được tách khỏi kết quả đánh giá khóa trước đó.

## 10. Inference, dashboard và gợi ý (tùy chọn)

### 10.1 Inference service nội bộ

`predict(origin_utc, station_id, model_bundle) -> list[ForecastRecord]` gọi đúng feature builder và preprocessing dùng lúc train, không tự tính feature khác trong UI. Kiểm tra snapshot nguồn, staleness, whitelist, missing coverage, station scope và availability. Output cho mỗi horizon: `issued_at_utc`, `origin_utc`, `target_time_utc`, `station_id`, `horizon_hours`, `prediction_pm25`, `unit`, `model_version`, `data_version`, `status`, `last_observation_at`, `availability_mode`, `reason` (nếu không dự báo). Lưu file prediction immutable hoặc DB forecast log; live mode không ghi y_true khi chưa có target.

Nếu dữ liệu stale hoặc thiếu đủ feature: hiển thị cảnh báo và không dự báo, hoặc fallback Persistence khi thỏa quy tắc. Không tự điền số 0. Nếu có prediction interval, hiệu chỉnh bằng residual trên validation (nêu rõ nominal coverage và kiểm tra test); không biến độ lệch chuẩn train thành CI tùy tiện.

### 10.2 Dashboard Streamlit

**Trang Overview:** thông tin dataset/version, số trạm đã xác minh, coverage, last measured/retrieved timestamp, nguồn dữ liệu, trạng thái stale; filter thời gian/trạm. PM2.5 mới nhất và unit, không gắn nhãn sức khỏe nếu không có chuẩn được kiểm chứng.

**Trang Analysis:** time-series, seasonal/hourly charts, boxplot, correlation, data quality; chỉ hiển thị trạm có dữ liệu. Nếu có bản đồ, dùng marker station coordinates, không vẽ trường ô nhiễm liên tục. Nêu rõ điểm là quan trắc tại trạm, không phải nồng độ ở nhà người dùng.

**Trang Forecast:** bảng dự báo đúng 3 horizon, ghi origin và target time, forecast vs actual trên test, baseline comparison, metric theo trạm/horizon, độ phủ và availability mode. Không nối ba điểm +1/+6/+24 thành chuỗi dự báo từng giờ như thể có 24 điểm. Đối với historical demo chọn origin trong file test predictions; ghi "mô phỏng hồi cứu"; live mode dùng run mới thật và chỉ hiện nếu pipeline đủ dữ liệu.

**Trang Data Quality/Methodology:** nguồn, license/attribution, số bản ghi mới tự thu thập, split date, phương pháp label, model version, hạn chế. Dashboard chỉ đọc dữ liệu đã chuẩn bị; cache query theo data version/run ID, không gọi API external liên tục hoặc train mỗi lần người dùng đổi filter.

### 10.3 Gợi ý thời điểm (P1)

### 10.4 Sơ đồ màn hình và luồng dashboard

```mermaid
flowchart LR
    U[Người dùng] --> H[Trang tổng quan]
    H --> A[Coverage & Data Quality]
    H --> B[EDA / xu hướng theo thời gian]
    H --> C[Dự báo theo trạm và horizon]
    H --> D[Sai số mô hình / so sánh baseline]
    H --> E[Gợi ý khung giờ - tùy chọn]
    C --> C1[Chọn trạm]
    C --> C2[Chọn horizon +1h/+6h/+24h]
    C --> C3[Xem forecast vs actual]
    D --> D1[MAE/RMSE theo fold]
    D --> D2[Ablation feature sets]
```



Chương 6 có thể vận dụng dưới dạng **context-aware / content-based hoặc knowledge-based ranking**, không gọi là personalized CF khi thiếu tương tác. User nhập trạm và các mốc thời gian chấp nhận, hệ thống lọc các target đã dự báo thật rồi xếp hạng tăng dần PM2.5 hoặc score kết hợp ưu tiên giờ/điều kiện thời tiết khả dụng. Không sinh rating/user giả. Chỉ gợi ý giữa 3 mốc dự báo thực tế; nếu muốn top khung giờ toàn 24h, cần dự báo đủ hourly horizons hoặc rolling predictions và đánh giá riêng.

Đánh giá offline: trên các origin có nhãn thật cho toàn bộ candidate set, so PM2.5 thực tế của mốc được chọn với mốc lịch cố định đã chốt, regret so oracle `actual_at_selected - min(actual_candidates)`; báo coverage và số origin. Đây là đo quyết định giảm PM2.5 dự báo, không phải ground truth sở thích hay bằng chứng cải thiện sức khỏe. Giao diện ghi "khung giờ có PM2.5 dự báo thấp hơn trong các lựa chọn; không phải khuyến nghị y tế hay bảo đảm an toàn".

## 11. Test plan và kiểm soát leakage tự động

### 11.1 Unit tests

| Test | Điều kiện pass |
|---|---|
| Timestamp offset | `2026-01-01T07:00:00+07:00` = `2026-01-01T00:00:00Z`; naive timestamp bị reject nếu chưa biết timezone |
| Period labeling | Nguồn ghi đầu kỳ 00:00–01:00 thành event time 01:00 theo quy tắc xác minh |
| Unit conversion | 0.025 mg/m³ → 25 µg/m³; AQI/unknown unit không convert |
| Pagination/retry | Mock 429 rồi 200; respect backoff; repeated page báo lỗi; 401 không retry vô hạn |
| Dedup | Cùng natural key + payload nhập 2 lần chỉ một canonical record; conflict lưu revision |
| Gap and lag | Thiếu 1 giờ giữa chuỗi không làm lag 1h trỏ vào 2 giờ trước |
| Station isolation | Lag/rolling của trạm B không sử dụng giá trị trạm A |
| Weather as-of | Future release không được join dù valid time phù hợp; init time không đồng nghĩa release |
| Missing target | Label NaN không biến thành median/zero và không được score |
| Seasonal Naive | +6h lấy t−18h, +24h kiểm tra availability của t |
| Snapshot | Same version/input/config sinh checksum ổn định ở canonical export; không overwrite version cũ |
| UI/inference | Stale station trả status/fallback có reason; không hiển thị fabricated value |

### 11.2 Leakage tests bắt buộc

- **Future mutation invariance:** tạo chuỗi kiểm thử, build X(t), thay đổi mọi record có event/available time sau t (bao gồm weather revision), build lại; X(t) không được đổi. Giữ y ngoài so sánh.
- **Label alignment:** target_time = origin + h; với chuỗi synthetic `x_t = t`, xác minh y đúng index theo giờ kể cả gap; target không thuộc X.
- **Split boundaries:** mọi sample train có target trước cutoff; không origin/target trùng giữa split theo quy tắc; tất cả trạm dùng chung mốc. Không shuffle và không dùng test để fit.
- **Fold fit isolation:** fit preprocessing trên fold train; thay đổi distribution validation/test không đổi imputer median, scaler mean, selected features hoặc train predictions.
- **Availability assertions:** mọi feature value có `max_feature_available_at <= origin` trong strict mode; feature lịch deterministic được whitelist; record lịch sử thiếu release chỉ đi qua assumed mode và có warning.
- **Ground-truth integrity:** metric chỉ tính target có `target_is_observed=True`, quality valid; join prediction–label key unique, 1:1; không đánh giá nhãn synthetic.

### 11.3 Integration tests

Dùng fixture synthetic rất nhỏ (2 trạm, 14 ngày, cố ý có gap, offset, duplicate, late records) và mock response API, chạy `init-db → import → collect mock → etl → freeze → features → backtest smoke → evaluate → predict`. Fixture đánh dấu `synthetic=true`; lệnh phát hành dataset/report thực tế phải reject nếu manifest synthetic. Test rollback khi một page lỗi, watermark không tiến, rerun phục hồi. Smoke UI kiểm tra các page đọc artifact hoặc empty state khi chưa có dữ liệu. Live smoke chạy riêng, opt-in, credential từ env; không phụ thuộc network trong pytest mặc định.

## 12. Reproducibility, logging và bảo mật

- Mỗi run tạo `run_id`, UTC timestamps, git commit, Python/package versions, seed, config hash, dataset checksum, danh sách station, split dates, availability mode, command; lưu `manifest.json`. Lưu metrics per fold, all predictions (nếu license cho phép), model bundle và figure data.
- Log structured (JSON lines hoặc format có timestamp, run/source/chunk/station, severity); redact header, query secret, token; retry summary và stack trace trong local log. Không ghi raw payload chứa bí mật vào console.
- Không lưu key trong config hoặc notebook output. `.env.example` chỉ tên biến, `.env` gitignored. Request không có credential thì fail fast. SQL dùng parameterized query; không nội suy user input vào câu SQL. Dashboard local/read-only mặc định.
- Phân biệt `data_version` (snapshot), `model_version` (run bundle), `schema_version` (migration). Nếu config/feature order thay đổi, cần model version mới.
- Dataset card gồm mục đích, nguồn upstream, thu thập, địa lý, thời gian, tần suất, schema, unit, license, QC, biến đổi, giá trị thiếu, nguồn nào tự thu thập, hạn chế. Model card gồm target/horizon, split, training features, metric, use/non-use, leakage controls, limitations.
- README hướng dẫn Windows/Linux, tải dữ liệu hợp pháp, cách chạy demo offline, cách chạy live collector, biến môi trường và lỗi thường gặp. Nếu release data không được phép, chia sẻ schema + code + checksums/manifest + link nguồn và hướng dẫn tái lập.

## 13. Mapping kiến thức 6 chương và minh chứng khi bảo vệ

| Chương | Vận dụng | Artifact chứng minh |
|---|---|---|
| 1. Preliminaries | Xác suất, thống kê mô tả, phân phối, tương quan, kiểm định/CI | EDA notebook, bảng thống kê, phương pháp block bootstrap |
| 2. Data Preparation | Thu thập API/web, validation, cleaning, missing, normalization, sampling nếu cần | Source adapters, QC report, data dictionary, tests |
| 3. Visualization | Histogram, boxplot, scatter, heatmap, time series, error bars | Figure artifacts, dashboard |
| 4. Machine Learning | Regression, ensemble, feature engineering, temporal holdout, bias/variance | Backtest script, baseline comparison, ablation |
| 5. Databases/SQL & Pandas | Schema, PK/FK, JOIN/subquery/aggregate, indexing, groupby, pivot | schema.sql, queries, ETL, notebook |
| 6. Recommendation Systems | Tùy chọn: gợi ý theo nội dung/ngữ cảnh và ràng buộc | `recommend.py`, offline decision evaluation; không bắt buộc CF |

Giáo trình chính xác: Chương 4 Machine Learning, Chương 5 SQL/Pandas. Mục tiêu môn học là vận dụng đúng phương pháp, không đưa toàn bộ thuật toán vào cho đủ danh sách. Nếu giảng viên yêu cầu CF bắt buộc, nhóm cần xác nhận riêng và chỉ triển khai khi thu được rating/hành vi thực tế, có consent và đánh giá; không tự phát sinh phần này trong P0.

## 14. Phân công, timeline và giao diện giữa thành viên

### 14.1 Sơ đồ phụ thuộc công việc

```mermaid
flowchart TD
    M0[M0: Audit nguồn + license + schema] --> M1[M1: Crawler + ETL + SQLite]
    M1 --> M2[M2: EDA + thống kê]
    M1 --> M3[M3: Feature builder + backtest]
    M3 --> M4[M4: Modeling + evaluation]
    M2 --> M5[M5: Dashboard]
    M4 --> M5
    M5 --> M6[M6: Report + defense artifacts]
```



| Thành viên | Ownership | Đầu ra |
|---|---|---|
| TV1 – Data | Audit, API adapters, mapping station, ETL, SQLite, snapshot | Dataset freeze + schema + QC + provenance |
| TV2 – Modeling | Feature builder, split, baselines, ML, backtest, ablation | Model bundles, predictions, metrics, leakage tests |
| TV3 – Analysis/Product | EDA cùng TV1/TV2, statistics, visualization, Streamlit, tài liệu tích hợp | Figures, report, dashboard, integration smoke tests |

Dùng chung `configs/`, `contracts.py`, UTC và feature whitelist. TV1 giao snapshot frozen + manifest; TV2 không sửa dữ liệu nhãn trong snapshot; TV3 đọc outputs qua contract §5.3. Review chéo: TV2 review data availability, TV1 review split/joins, TV3 review metric/coverage và giao diện. Cả nhóm phải hiểu pipeline, tránh chia notebook độc lập rồi ghép cuối kỳ.

## 15. Milestone và Definition of Done

Kế hoạch 4 tuần là giả định theo đề cương, điều chỉnh theo lịch thật. P0 ưu tiên bắt buộc; không làm P1 trước khi P0 có kết quả đúng.

| Milestone | Việc làm | Acceptance gate |
|---|---|---|
| M0 / Tuần 1 | Kiểm tra Kaggle, notebook/giấy phép, nguồn quan trắc, pilot API, coverage, scope | `source_audit.md` + manifest pilot + station IDs đã xác minh; chốt nguồn, target PM2.5 và fallback; chưa train |
| M1 / Tuần 1–2 | Crawler, raw storage, incremental, retry, ETL, SQLite | Crawler chạy với ít nhất một nguồn thật nếu quyền/độ phủ cho phép; rerun không sinh duplicate; log/QC/mapping đầy đủ; test idempotency pass |
| M2 / Tuần 2 | Freeze dữ liệu, EDA, thống kê, SQL/Pandas | Snapshot v0.1.0 + checksums + QC + data dictionary + ≥ 5 hình EDA; ghi nguồn mới thu thập thật hoặc báo chưa có |
| M3 / Tuần 3 | Feature, split, baseline, ML, rolling backtest, ablation | Leakage tests pass, ≥ 2 baseline + Linear/Ridge + 1 ensemble, 3 horizon hoặc giảm scope có phê duyệt; chọn cấu hình trên development |
| M4 / Tuần 4 | Khóa model, test, dashboard và README | Metrics/test predictions trên nhãn thật, bảng coverage, dashboard demo, README chạy được; artifact hashes; không còn lỗi P0 |
| M5 / Sau P0 | Đa trạm, prospective, forecast weather, gợi ý | Chỉ làm nếu đủ dữ liệu, thời gian và quyền; đánh giá riêng, không thay đổi test đã khóa |

### 15.1 Checklist nghiệm thu cuối

- [ ] Có bằng chứng nguồn gốc dataset nền, giấy phép/attribution và mã nguồn được phép tham khảo hoặc tái sử dụng.
- [ ] Có dữ liệu raw bất biến, canonical dataset versioned, report về số giờ mới thu thập và độ phủ thật; ghi rõ blocker nếu nguồn bị chặn.
- [ ] Crawler chạy lại idempotent, resume sau lỗi, không hardcode secret.
- [ ] SQL có constraints và JOIN không nhân bản dữ liệu; Pandas xử lý đúng lưới giờ và station.
- [ ] EDA có câu hỏi, biểu đồ và diễn giải, không đánh đồng tương quan với nhân quả.
- [ ] Target là PM2.5 quan trắc tương lai; horizon và timestamp rõ; không impute label.
- [ ] Temporal split, backtest, scaler/imputer fit train, availability/revision có kiểm soát và test.
- [ ] So baseline công bằng, có MAE/RMSE/coverage/skill, ablation và phân tích failure; không bịa điểm số.
- [ ] Dashboard có provenance, thời điểm cập nhật, dự báo và giới hạn; không làm giả live data hay bản đồ toàn TP.HCM.
- [ ] README tái lập được, dataset/model card, tests, `.env.example`, dependencies được pin.

## 16. Yêu cầu agent trả kết quả sau mỗi milestone

```text
Milestone: Mx
Status: PASS / PARTIAL / BLOCKED
Changed files: ...
Commands actually executed: ...
Tests: actual pass/fail counts (or not run + reason)
Evidence/artifact paths: ...
Measured data: actual source coverage / rows / date range (if available)
Risks and assumptions: ...
Next concrete tasks: ...
```

Agent không được nói đã hoàn thành nếu chỉ tạo scaffold. Không ghi số test pass, row count, metric hoặc số lượng trạm khi chưa đo. Khi hết tài nguyên, bàn giao phần chạy được và các blocker cụ thể. Ưu tiên thực hiện M0 trước; tuyệt đối không huấn luyện mô hình để tạo kết quả giả khi chưa có dữ liệu quan trắc hợp lệ.

## 17. Tài liệu tham khảo và nguồn gốc đặc tả

- Đề cương nhóm: `HCMC_AirWatch_2026_De_cuong.docx` (3 trang; mục tiêu PM2.5 +1/+6/+24h, 3–6 trạm có điều kiện, 4 tuần, 3 thành viên).
- Giáo trình môn học: Chapter 0 Course Info; Chapter 1 Preliminaries; Chapter 2 Data Preparation; Chapter 3 Data Visualization; Chapter 4 Machine Learning; Chapter 5 Databases and SQL; Chapter 5x Data Manipulation – Pandas; Chapter 6 Recommendation Systems.
- Dataset nền: https://www.kaggle.com/datasets/kienuit/ho-chi-minh-city-air-quality-dataset-2022-2026
- Repository tham khảo: https://github.com/NguyenTrunqKien/ds108-hcmc-air-quality-2022-2026
- OpenAQ API: https://docs.openaq.org/api ; hourly data: https://docs.openaq.org/resources/measurements ; endpoint: https://docs.openaq.org/api/operations/sensor_hourly_measurements_get_v3_sensors__sensors_id__hours_get
- Open-Meteo: https://open-meteo.com/en/docs/historical-weather-api ; https://open-meteo.com/en/docs ; https://open-meteo.com/en/docs/historical-forecast-api ; https://open-meteo.com/en/docs/single-runs-api
- Copernicus CAMS (tùy chọn): https://atmosphere.copernicus.eu/

**Kết luận:** Điểm mạnh của AirWatch là tự thu thập và quản trị dữ liệu đáng tin cậy, dự báo đúng định nghĩa thời gian và kiểm chứng bằng dữ liệu thật. Không đặt thành công của đồ án phụ thuộc vào một thuật toán phức tạp hay số điểm giả định. Hoàn thành một pipeline có thể tái lập, ngay cả một trạm, tốt hơn mở rộng không gian nhưng thiếu bằng chứng.
