# Bài 3 — Thị trường việc làm IT tại Việt Nam

Dự án sử dụng VietJobs thông qua Hugging Face Dataset API, sau đó lọc và phân tích toàn bộ hệ sinh thái việc làm IT tại Việt Nam: phát triển phần mềm, Data/AI, Cloud/DevOps, an toàn thông tin, QA, Product/BA, ERP, thiết kế số/game, tư vấn và vận hành.

## Cách chạy

Mở PowerShell tại thư mục `bai-3`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python src/01_collect_vietjobs.py
python src/02_clean_it_jobs.py
python src/03_analyze_it_market.py
```

Ba file tương ứng với ba bước: lấy dữ liệu, làm sạch dữ liệu, sau đó phân tích và
viết insight. File `02_clean_it_jobs.py` chỉ tạo CSV sạch; mọi figure, Excel và báo
cáo được tạo bởi `03_analyze_it_market.py`.

Kết quả chính nằm tại `reports/bao_cao.md` và `data/processed/vietnam_it_job_market.xlsx`.

Các figure trong báo cáo:

- `reports/figures/vietnam_it_job_dashboard.png`: dashboard thị trường IT Việt Nam
- `reports/figures/vietnam_it_job_insights.png`: bốn insight chính
- `reports/figures/vietnam_it_skill_cooccurrence.png`: ma trận kỹ năng

## API được sử dụng

- Nhà cung cấp: VietJobs trên Hugging Face
- API lấy từng dòng: `https://datasets-server.huggingface.co/rows`
- Phương thức: `GET`; không cần API key
- Quy mô nguồn: 48.092 tin, 34 tỉnh/thành, giai đoạn tháng 7–10/2025
- Bài báo dữ liệu: <https://aclanthology.org/2026.lrec-1.501/>

## Quy trình lấy dữ liệu

Code thực hiện hai cách lấy dữ liệu trong cùng một chương trình:

1. Gọi Dataset Server API để lấy 5 dòng JSON minh họa và lưu tại
   `data/raw/vietjobs_api_sample.json`.
2. Tải `VietJobs.csv` đầy đủ để phân tích. API giới hạn tối đa 100 dòng/request,
   nên tải CSV một lần sẽ nhanh và tiết kiệm khoảng 481 request.

Ví dụ request được dùng trong code:

```text
GET https://datasets-server.huggingface.co/rows
    ?dataset=dinhieufam/VietJobs
    &config=default
    &split=train
    &offset=0
    &length=5
```
