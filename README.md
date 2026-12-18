# 📊 Khoa Học Dữ Liệu & Đồ Án GlobalAirBench (Data-Science-Course)

> - 🎓 **Học viện Công nghệ Bưu chính Viễn thông cơ sở tại TP. Hồ Chí Minh (PTITHCM)**
> - 📚 **Môn học:** Khoa Học Dữ Liệu (Data Science)
> - 👨‍🏫 **Giảng viên hướng dẫn:** TS. Nguyễn Thị Tuyết Hải

Chào mừng bạn đến với **Data-Science-Course** — kho lưu trữ tổng hợp toàn bộ bài giảng, bài tập thực hành (`Lab 1–10`, `Ensemble Learning`, `Machine Learning`), thuyết trình giữa kỳ (*Cookie Cats A/B Testing*), và đồ án cuối kỳ **GlobalAirBench** (hệ thống thu thập, chuẩn hóa và dự báo chất lượng không khí PM2.5 đa nguồn ở quy mô toàn cầu).

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![DuckDB](https://img.shields.io/badge/DuckDB-1.2%2B-FFF000?style=for-the-badge&logo=duckdb&logoColor=black)](https://duckdb.org/)
[![LightGBM](https://img.shields.io/badge/LightGBM-4.5%2B-2ECC71?style=for-the-badge)](https://lightgbm.readthedocs.io/)
[![Git LFS](https://img.shields.io/badge/Git_LFS-Enabled-F05032?style=for-the-badge&logo=git&logoColor=white)](https://git-lfs.com/)
[![Donate](https://img.shields.io/badge/Donate-Buy_Me_A_Coffee-FFDD00?style=for-the-badge&logo=buy-me-a-coffee&logoColor=black)](#-ủng-hộ--donate)

> [!IMPORTANT]
> Repository được tổ chức gọn thành **8 thư mục gốc** tách bạch giữa phần môn học ([`course/`](./course/)) và phần đồ án cuối kỳ ([`deliverables/`](./deliverables/), [`docs/`](./docs/), [`experiments/`](./experiments/), [`src/`](./src/)).
> Các file snapshot Parquet dung lượng lớn (`data/`, `releases/`) và biến môi trường `.env` được giữ ở local (không đưa lên GitHub). File trình chiếu tổng hợp PowerPoint dùng **Git LFS** (chạy `git lfs pull` sau khi clone).

---

## 📘 Tài Liệu Liên Quan

> [!IMPORTANT]
> Hệ thống đi kèm bộ tài liệu kỹ thuật chi tiết về kiến trúc pipeline thu thập OpenAQ/ERA5, từ điển dữ liệu, quy trình cập nhật live, báo cáo kiểm định chất lượng và hồ sơ bàn giao đồ án.
>
> 👉 **[Cổng Tài Liệu Kỹ Thuật (Docs Index)](./docs/README.md)**
>
> 👉 **[Hồ Sơ Bàn Giao Đồ Án Cuối Kỳ (Deliverables)](./deliverables/README.md)**
>
> 👉 **[Đặc Tả Nguồn Dữ Liệu & Cách Ghép GlobalAirBench V2](./docs/guides/GLOBALAIRBENCH_V2_NGUON_DU_LIEU.md)**
>
> 👉 **[Báo Cáo Trạng Thái Bàn Giao Cuối (Final Status)](./docs/reports/FINAL_STATUS.md)**

---

## 🏆 Nhật ký Bảo vệ & Nhận xét của Giảng viên

Dưới đây là tổng hợp các nhận xét và góp ý từ Giảng viên hướng dẫn (**TS. Nguyễn Thị Tuyết Hải**) sau buổi bảo vệ đồ án **GlobalAirBench**:

- **Mở rộng mô hình:** Nên thử nghiệm thêm các mô hình thuộc họ **CNN** để khai thác sâu hơn đặc trưng chuỗi thời gian / không gian.
- **Đánh giá sai số (RMSE):** Chỉ số **RMSE** còn hơi cao, có thể do mô hình sử dụng còn đơn giản/chưa đủ mạnh nhưng ở mức chấp nhận được.
- **Điểm cộng nổi bật:** Nguồn **dữ liệu uy tín**, **slide đẹp**, cách thực hiện và trình bày **chỉn chu**.
- **Đánh giá chung:** Cô khá hài lòng với kết quả đồ án; nếu muốn đạt điểm tuyệt đối **10/10** cần phát triển thêm thành một bài báo khoa học (**paper**).

---

## 📚 Phân Chia Chương Bài Học & Bài Tập Thực Hành (`course/`)

### 1. Bài giảng theo chương (`course/lessons/`)

- **Chương 1 — Nhập môn Khoa học Dữ liệu:** [Ghi chú (.md)](./course/lessons/chapter-01/Chapter_1_Preliminaries.md) · [Slide (.pdf)](./course/lessons/chapter-01/Chapter_1_Preliminaries.pdf)
- **Chương 2 — Tiền xử lý & Chuẩn bị Dữ liệu:** [Ghi chú (.md)](./course/lessons/chapter-02/Chapter_2_Data_Preparation.md) · [Slide (.pdf)](./course/lessons/chapter-02/Chapter_2_Data_Preparation.pdf)
- **Chương 3 — Trực quan hóa Dữ liệu (Data Visualization):** [Ghi chú (.md)](./course/lessons/chapter-03/Chapter_3_Data_Visualization.md) · [Slide (.pdf)](./course/lessons/chapter-03/Chapter_3_Data_Visualization.pdf) · [iris_histogram.ipynb](./course/lessons/chapter-03/iris_histogram.ipynb)
- **Chương 4 — Học máy (Machine Learning):** [Ghi chú (.md)](./course/lessons/chapter-04/Chapter_4_Machine_Learning.md) · [Slide (.pdf)](./course/lessons/chapter-04/Chapter_4_Machine_Learning.pdf) · [linear_regression.ipynb](./course/lessons/chapter-04/linear_regression.ipynb)
- **Chương 5 — Cơ sở dữ liệu & SQL / Pandas:**
  - Databases & SQL: [Ghi chú (.md)](./course/lessons/chapter-05/Chapter_5_Databases_and_SQL.md) · [Slide (.pdf)](./course/lessons/chapter-05/Chapter_5_Databases_and_SQL.pdf)
  - Pandas Manipulation: [Ghi chú (.md)](./course/lessons/chapter-05/Chapter_5x_Data_Manipulation_Pandas.md) · [Slide (.pdf)](./course/lessons/chapter-05/Chapter_5x_Data_Manipulation_Pandas.pdf)
- **Chương 6 — Hệ thống Gợi ý (Recommendation Systems):** [Ghi chú (.md)](./course/lessons/chapter-06/Chapter_6_Recommendation_Systems.md) · [Slide (.pdf)](./course/lessons/chapter-06/Chapter_6_Recommendation_Systems.pdf)

### 2. Bài tập thực hành (`course/labs/`) & Thuyết trình giữa kỳ (`course/midterm/`)

| Chủ đề | Nội dung chính | Liên kết nhanh |
| :--- | :--- | :--- |
| **EX01 — Data Collection & Scraping** | Thu thập dữ liệu việc làm IT qua Web Scraping & REST API, phân tích phân phối chuẩn | [`course/labs/ex01/`](./course/labs/ex01/) |
| **EX02 — Data Cleaning & Preprocessing** | Làm sạch tập Adult Income & chuẩn bị dữ liệu Student Performance | [EX21](./course/labs/ex02/EX21/EX21_qanh.ipynb) · [EX22](./course/labs/ex02/EX22/EX22_qanh.ipynb) |
| **EX03 — Data Visualization** | Trực quan hóa chuỗi thời gian Delhi Climate, Student Performance, Penguins + Cheat Sheets | [EX31](./course/labs/ex03/EX31/EX31_qanh.ipynb) · [EX32](./course/labs/ex03/EX32/EX32_qanh.ipynb) · [EX33](./course/labs/ex03/EX33/EX33_qanh.ipynb) · [EX34](./course/labs/ex03/EX34/EX34_qanh.ipynb) · [Cheat Sheet](./course/labs/ex03/Visualization_Decision_Cheat_Sheet.md) |
| **EX04 — Linear Regression** | Thực hành hồi quy tuyến tính cơ bản | [EX41](./course/labs/ex04/EX41_qanh.ipynb) |
| **EX06 — Recommendation Systems** | Content-Based (TF-IDF), User-Based CF & Item-Based CF trên MovieLens (`ml-latest-small`) | [EX61](./course/labs/ex06/EX61_qanh.ipynb) |
| **EX10 — Databases & SQL** | Thiết kế lược đồ, nạp dữ liệu mẫu và truy vấn SQL Server trên CSDL `COMPANY` | [`course/labs/ex10/`](./course/labs/ex10/) |
| **Ensemble Learning** | So sánh Bagging, Boosting, SVM & Stacking trên dữ liệu Rice (UCI) và Wine | [`course/labs/ensemble-learning/`](./course/labs/ensemble-learning/) |
| **ML Practice** | Dự báo giá nhà Boston & tối ưu phân loại rủi ro tín dụng HMEQ (TargetEncoder, Stratified CV) | [Boston Housing](./course/labs/ml-practice/boston_housing_linear_regression.ipynb) · [HMEQ Logistic Regression](./course/labs/ml-practice/logistic-regression.ipynb) |
| **Thuyết trình Giữa kỳ** | Thiết kế A/B Testing & phân tích thống kê Bootstrap trên tập dữ liệu *Cookie Cats* | [Notebook EDA](./course/midterm/cookie-cats-ab-testing-eda.ipynb) · [Slide (5 slides)](./course/midterm/AB_Testing_ThietKe_KetQua_5Slides.pptx) |

---

## 🌍 Đồ Án Cuối Kỳ: GlobalAirBench

**GlobalAirBench** là bộ dữ liệu theo giờ UTC cấp trạm phục vụ phân tích EDA toàn cầu và dự báo nồng độ bụi mịn **PM2.5**. Bảng chuẩn `global_air_quality_hourly` ghép quan trắc chất lượng không khí từ **OpenAQ** (AWS S3 + API v3) với dữ liệu khí tượng tái phân tích từ **ERA5** (Open-Meteo & Earthmover lưới gốc `0,25°`) theo khóa duy nhất `(station_id, datetime_utc)`.

### Kiến trúc Pipeline (`src/globalairbench/`)

```mermaid
flowchart LR
    D[AirQualityBench Coordinates & OpenAQ Explorer] --> S[Station Screening]
    S --> A[OpenAQ AWS S3]
    S --> B[OpenAQ API v3]
    S --> W[Open-Meteo ERA5 & ECMWF IFS]
    A --> R[Versioned Raw Cache]
    B --> R
    W --> R
    R --> Q[Unit, Deployment, Timezone & Freshness Checks]
    Q --> H[Unique UTC Station-Hour Table]
    H --> C[Immutable Course & Extended Snapshots]
    H --> L[Rolling Live Dataset]
    L --> F[LightGBM PM2.5 Forecast]
    F --> T[Time-Window Recommendation]
```

### Các phiên bản dữ liệu chính

| Dataset | Quy mô & Vai trò | Tài liệu chi tiết |
| :--- | :--- | :--- |
| **Course Release v1.1** | Bộ train / validation / test đã đóng băng phục vụ benchmark mô hình | [COURSE_V11_FINAL_STATUS.md](./docs/reports/COURSE_V11_FINAL_STATUS.md) |
| **Global Expansion** | Khám phá độ phủ địa lý toàn cầu (**26.715** địa điểm catalog, **465** trạm quan trắc) | [GLOBAL_EXPANSION_20261214.md](./docs/reports/GLOBAL_EXPANSION_20261214.md) |
| **Extended History & V2/V6** | Snapshot lịch sử dài hạn (**457** trạm, **5.824.351** giờ-trạm `01/2020–11/2026`), cửa sổ 1/2/4/6 năm | [EXTENDED_HISTORY_20261214.md](./docs/reports/EXTENDED_HISTORY_20261214.md) · [Nguồn V2](./docs/guides/GLOBALAIRBENCH_V2_NGUON_DU_LIEU.md) |
| **Rolling Dataset** | Cập nhật gần thời gian thực, dự báo PM2.5 và gợi ý khung giờ ít ô nhiễm | [LIVE_UPDATE.md](./docs/guides/LIVE_UPDATE.md) |

### Thực nghiệm Ablation mô hình (`experiments/`) & Sản phẩm nộp (`deliverables/`)

| Hạng mục | Mô tả | Liên kết |
| :--- | :--- | :--- |
| **M1 — PM2.5 History** | Dự báo horizon +24h chỉ dùng lịch sử trễ & trung bình trượt PM2.5 | [Exp_M1_PM25_History_v6_target_24h.ipynb](./experiments/Exp_M1_PM25_History_v6_target_24h.ipynb) |
| **M2 — Plus Temporal** | Bổ sung đặc trưng chu kỳ thời gian địa phương | [Exp_M2_Plus_Temporal_v6_target_24h.ipynb](./experiments/Exp_M2_Plus_Temporal_v6_target_24h.ipynb) |
| **M3 — Plus Meteorology** | Kết hợp thêm các biến khí tượng ERA5 và địa hình (`elevation`) | [Exp_M3_Plus_Meteorology_v6_target_24h.ipynb](./experiments/Exp_M3_Plus_Meteorology_v6_target_24h.ipynb) |
| **M4 — Plus 5 Gases** | Bổ sung 5 khí đồng hành (`pm10`, `no2`, `so2`, `co`, `o3`) | [Exp_M4_Plus_5Gases_v6_target_24h.ipynb](./experiments/Exp_M4_Plus_5Gases_v6_target_24h.ipynb) |
| **M5 — Spatial Ablation** | Đánh giá tổng quát hóa theo không gian cho cả horizon +12h và +24h | [12h](./experiments/Exp_M5_Spatial_Ablation_v6_target_12h.ipynb) · [24h](./experiments/Exp_M5_Spatial_Ablation_v6_target_24h.ipynb) |
| **Báo cáo & Slide Cuối kỳ** | Báo cáo PDF đầy đủ (`GlobalAirBench_Full_Report.pdf`), bộ 38 slide (Git LFS) và tài liệu EDA | [deliverables/README.md](./deliverables/README.md) · [Báo cáo PDF](./deliverables/GlobalAirBench_Full_Report.pdf) |

---

## 🛠️ Công Nghệ Sử Dụng

- **Ngôn ngữ chính:** Python 3.11+
- **Xử lý & Lưu trữ dữ liệu bảng:** DuckDB (`>=1.2`), Pandas (`>=2.2`), PyArrow / Parquet (`>=17`)
- **Học máy & Dự báo:** LightGBM (`>=4.5`), scikit-learn (`>=1.6`), XGBoost / Ensemble Learning (trong phần Lab)
- **Nguồn dữ liệu khí tượng & không khí:** OpenAQ AWS S3 & API v3, Open-Meteo Historical/Forecast API, Earthmover ERA5 (`icechunk`, `xarray`, `zarr`)
- **Trực quan hóa & Thuyết trình:** Matplotlib, Seaborn, PowerPoint COM / `python-pptx`, FFmpeg (render cảnh tiếp cận 3D)
- **Kiểm thử & Quản lý file lớn:** `pytest`, `filelock`, `python-dotenv`, Git LFS

---

## 📂 Kiến Trúc Thư Mục Dự Án

```text
Data-Science-Course
├── pyproject.toml                   # Cấu hình package globalairbench và dependencies
├── README.md                        # Tài liệu tổng quan repository (File này)
├── .env.example                     # Mẫu biến môi trường (OPENAQ_API_KEY)
├── .gitattributes                   # Cấu hình Git LFS cho file trình chiếu .pptx
├── .gitignore                       # Loại trừ data/, releases/, .tmp/, .env, cache
├── configs/                         # Cấu hình thực nghiệm, chiến lược chọn trạm & bằng chứng license
├── course/                          # Toàn bộ nội dung môn học Khoa học Dữ liệu
│   ├── lessons/                     # Bài giảng Chương 1–6 (chapter-01 .. chapter-06)
│   ├── labs/                        # Bài tập thực hành (ex01..ex10, ensemble-learning, ml-practice)
│   └── midterm/                     # Bài thuyết trình & notebook A/B Testing giữa kỳ (Cookie Cats)
├── deliverables/                    # Sản phẩm nộp đồ án cuối kỳ GlobalAirBench
│   ├── README.md                    # Mục lục sản phẩm bàn giao
│   ├── GlobalAirBench_Full_Report.pdf         # Báo cáo đồ án đầy đủ (PDF)
│   ├── GlobalAirBench_Full_Presentation.pptx  # Bản trình chiếu 38 slide (Git LFS)
│   └── eda/                         # Tài liệu bàn giao & tài nguyên dựng slide EDA
├── docs/                            # Toàn bộ tài liệu kỹ thuật & báo cáo kiểm định
│   ├── README.md                    # Cổng chỉ mục tài liệu & báo cáo
│   ├── guides/                      # Kiến trúc, nguồn dữ liệu V2, giao thức thực nghiệm & vận hành
│   └── reports/                     # Báo cáo kiểm định chất lượng, ngân sách API & milestone
├── experiments/                     # 6 notebook thí nghiệm M1–M5 đánh giá trên snapshot V6
├── scripts/
│   ├── update_hourly.ps1            # Tác vụ tự động cập nhật dữ liệu Rolling hàng giờ
│   └── eda/                         # Bộ script dựng biểu đồ, hiệu ứng 3D/Morph & slide EDA
├── src/
│   └── globalairbench/              # Gói Python chính (collect, weather, processing, release, forecast)
└── tests/                           # Bộ unit & integration tests (pytest)
```

---

## 🚀 Hướng Dẫn Cài Đặt & Chạy Dự Án

### 1. Clone repository & Cài đặt thư viện

```powershell
git clone https://github.com/ptquanh/Data-Science-Course.git
cd Data-Science-Course
git lfs pull

python -m pip install -e ".[forecast,test]"
```

### 2. Cấu hình biến môi trường

Sao chép `.env.example` thành `.env` tại thư mục gốc và bổ sung khóa API nếu chạy thu thập OpenAQ v3:

```powershell
Copy-Item .env.example .env
```

*(Khi thiếu `OPENAQ_API_KEY`, lệnh `update` vẫn thu thập bình thường từ các nguồn công khai khả dụng và ghi nhận trạng thái OpenAQ v3 là `unavailable`.)*

### 3. Chạy Pipeline CLI & Kiểm thử (`pytest`)

```powershell
# Thu thập dữ liệu theo cấu hình phân tầng khu vực
globalairbench collect --count 70 --per-region 22

# Đóng gói và kiểm tra tính toàn vẹn snapshot
globalairbench build releases/course-v1
globalairbench verify releases/course-v1.1
globalairbench update releases/course-v1.1 --all-stations

# Chạy toàn bộ bộ kiểm thử tự động
$env:PYTHONPATH="src"; python -m pytest -q
```

### 4. Truy vấn nhanh Snapshot bằng DuckDB

Chạy từ thư mục chứa snapshot (hoặc chỉ định đường dẫn tới `data/global_air_quality_v6_raw.parquet`):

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

---

## 👨‍💻 Đội ngũ phát triển (Contributors)

Repository và Đồ án **GlobalAirBench** được thực hiện bởi nhóm 3 thành viên. Các thành viên phối hợp từ khâu thu thập/kiểm toán dữ liệu thực tế đến trực quan hóa EDA, xây dựng mô hình dự báo và hoàn thiện báo cáo bảo vệ.

| <div align="center"><img src="https://github.com/ptquanh.png" width="100px;" alt="ptquanh"/><br /><sub><b>Phan Tuấn Quốc Anh (Peter Phan)</b></sub><br /><sub><i>Trưởng nhóm</i></sub></div> | <div align="center"><img src="https://github.com/kienle0108.png" width="100px;" alt="kienle0108"/><br /><sub><b>Lê Trung Kiên</b></sub><br /><sub><i>Thành viên</i></sub></div> | <div align="center"><img src="https://github.com/DTTaze.png" width="100px;" alt="DTTaze"/><br /><sub><b>Đặng Thành Tài</b></sub><br /><sub><i>Thành viên</i></sub></div> |
| :---: | :---: | :---: |
| [🔗 GitHub Profile](https://github.com/ptquanh) | [🔗 GitHub Profile](https://github.com/kienle0108) | [🔗 GitHub Profile](https://github.com/DTTaze) |

> _Nếu bạn thấy tài liệu hoặc bộ dữ liệu **GlobalAirBench** hữu ích cho quá trình học tập và nghiên cứu Khoa học Dữ liệu, đừng ngần ngại kết nối với chúng mình qua GitHub hoặc để lại một ⭐ cho repo nhé!_

---

## ☕ Ủng hộ / Donate

Nếu mã nguồn và bộ tài liệu này giúp ích cho bạn trong quá trình học tập hoặc làm đồ án, hãy cân nhắc mời nhóm một ly cà phê nhé! Sự ủng hộ của bạn là động lực rất lớn.

- **Ngân hàng:** MB Bank
- **Chủ tài khoản:** PHAN TUAN QUOC ANH
- **Số tài khoản:** 042055678888
