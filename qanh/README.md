# LinkedIn AI Jobs Scraper cho Khoa Học Dữ Liệu 📊

Dự án này là một công cụ cào dữ liệu (web scraping) bằng Python và Selenium, được thiết kế đặc biệt để thu thập dữ liệu tuyển dụng ngành Trí Tuệ Nhân Tạo (AI) từ LinkedIn. 

Mục tiêu của dự án là cung cấp bộ dữ liệu thô (`.csv`) để phục vụ cho các bài tập, đồ án hoặc nghiên cứu trong môn **Khoa học Dữ liệu**.

## ✨ Tính năng chính

- **Tự động hóa hoàn toàn**: Tự động mở trình duyệt Chrome, truy cập trang tìm kiếm của LinkedIn và cuộn trang để tìm dữ liệu.
- **Trích xuất chi tiết**: Lấy 10 liên kết công việc đầu tiên và vào từng liên kết để bóc tách thông tin.
- **Dữ liệu phong phú**: Cào đầy đủ các trường thông tin cần thiết: Tiêu đề, Tên công ty, Địa điểm, Loại công việc, Yêu cầu kinh nghiệm, Mức lương (nếu có), và toàn bộ nội dung phần Mô tả/Yêu cầu.
- **Dễ dàng phân tích**: Tự động xuất dữ liệu ra file CSV (`AI_Job_Postings.csv`) có cấu trúc gọn gàng, sẵn sàng cho Pandas xử lý. Lỗi phông chữ tiếng Việt cũng được xử lý (utf-8-sig).

## ⚙️ Yêu cầu hệ thống

- Đã cài đặt [Anaconda](https://www.anaconda.com/) hoặc [Miniconda](https://docs.conda.io/en/latest/miniconda.html).
- Trình duyệt Google Chrome đã được cài đặt trên máy.

## 🚀 Hướng dẫn Cài đặt & Sử dụng

### 1. Cài đặt môi trường

Mở terminal (Anaconda Prompt hoặc PowerShell) và chạy lần lượt các lệnh sau:

```bash
# Tạo môi trường conda mới tên là khdl (Khoa Học Dữ Liệu)
conda create -n khdl2026 python=3.10 -y

# Kích hoạt môi trường
conda activate khdl2026

# Cài đặt các thư viện cần thiết
pip install -r requirements.txt
```

### 2. Chạy Script cào dữ liệu

Chạy lệnh sau để khởi động quá trình thu thập dữ liệu:

```bash
python linkedin_ai_scraper.py
```

*Lưu ý: Quá trình này sẽ mở ra một cửa sổ Chrome. Script có tích hợp sẵn các khoảng thời gian nghỉ (sleep) ngẫu nhiên để mô phỏng hành vi của con người, tránh bị LinkedIn chặn (block).*

## 📁 Cấu trúc dữ liệu đầu ra (CSV)

Sau khi chạy xong, file `AI_Job_Postings.csv` sẽ được tạo ra với các cột (columns) sau:

| Tên cột | Ý nghĩa |
| :--- | :--- |
| **Tiêu đề (Job Title)** | Tên vị trí ứng tuyển (vd: AI Engineer, Data Scientist) |
| **Tên công ty (Company)** | Tên công ty tuyển dụng |
| **Địa điểm (Location)** | Nơi làm việc (Hà Nội, TP.HCM, Remote...) |
| **Loại công việc (Type)** | Full-time, Part-time, Contract... |
| **Kinh nghiệm (Seniority)**| Entry level, Associate, Mid-Senior level... |
| **Ngành nghề (Function)** | Engineering, Information Technology... |
| **Mức lương (Salary)** | Khoảng lương (nếu công ty hiển thị công khai) |
| **Thời gian đăng** | Thời gian bài tuyển dụng được đăng tải |
| **Mô tả & Yêu cầu** | Toàn bộ text phần mô tả công việc (Rất tốt cho NLP) |
| **Link gốc (URL)** | Đường link trực tiếp đến trang công việc |

## 💡 Gợi ý Phân tích (Data Analysis Ideas)

Bạn có thể sử dụng file CSV này kết hợp với **Pandas, Matplotlib, Seaborn** hoặc **NLTK/SpaCy** để làm báo cáo Khoa học Dữ liệu:

1. **Phân tích Nhu cầu Kỹ năng (Skill Extraction & Word Cloud):** Trích xuất các từ khóa công nghệ (Python, TensorFlow, PyTorch, SQL) từ cột *Mô tả & Yêu cầu* để xem kỹ năng nào đang "hot" nhất.
2. **Phân bố Vị trí Địa lý (Bar Chart):** Công ty AI tập trung chủ yếu ở thành phố nào?
3. **Phân bố Cấp bậc (Pie Chart/Donut Chart):** Thị trường đang khát nhân sự cấp thấp (Entry-level) hay cấp cao (Senior)?

---
*Disclaimer: Script này được viết với mục đích học thuật. Việc cào dữ liệu ở tần suất lớn có thể vi phạm điều khoản dịch vụ của LinkedIn. Vui lòng sử dụng có chừng mực.*
