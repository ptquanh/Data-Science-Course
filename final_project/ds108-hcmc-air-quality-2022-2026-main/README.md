# 🌫️ Thu Thập và Xây Dựng Bộ Dữ Liệu Chất Lượng Không Khí tại TP.HCM giai đoạn 2022–2026

> Dự án thu thập, xử lý và phân tích dữ liệu chất lượng không khí tại Thành phố Hồ Chí Minh trong giai đoạn 2022–2026, bao gồm các chỉ số AQI, PM2.5, PM10, CO₂, NO₂, O₃ và các thông số liên quan. 

---

## 🔬 Tổng Quan Dự Án

Mục tiêu của project là xây dựng một bộ dữ liệu chất lượng không khí đáng tin cậy tại TP.HCM, phục vụ cho việc phân tích xu hướng ô nhiễm và huấn luyện mô hình dự đoán chỉ số AQI. 

Báo cáo chi tiết và phân tích chuyên sâu có sẵn tại: [Xem Báo Cáo Đầy Đủ (PDF)](https://drive.google.com/file/d/1aOglYCp-elCD07dLIXf_m43huRlI18x0/view?usp=drive_link) (bạn có thể cần tải về máy)"

## 📁 Cấu Trúc Thư Mục

```
ds108/
├── data/
│   ├── raw/                  # Dữ liệu thô thu thập từ nguồn gốc
│   └── processed/            # Dữ liệu đã qua xử lý
├── notebooks/
│   ├── 01_data_collection.ipynb
│   ├── 02_time_normalization_and_temporal_split.ipynb
│   ├── 03_exploratory_data_analysis_raw.ipynb
│   ├── 04_data_cleaning.ipynb
│   ├── 05_data_imputation.ipynb
│   ├── 06_model_phase1.ipynb
│   ├── 07_model_phase2_FE.ipynb
│   └── 08_exploratory_data_analysis_processed.ipynb
├── src/
│   └── dashboard.py          # Dashboard trực quan hóa dữ liệu
└── requirements.txt          # Các thư viện cần thiết
```

---

## ⚙️ Yêu Cầu Hệ Thống

- Python **3.8+**
- pip hoặc conda
- Jupyter Notebook / JupyterLab
- Kết nối internet (cho bước thu thập dữ liệu)

---

## 🚀 Hướng Dẫn Cài Đặt và Chạy Từ A đến Z

### Bước 1 — Clone hoặc Tải Về Project

```bash
# Nếu dùng Git
git clone <repository_url>
cd DS108

# Hoặc giải nén file ZIP đã tải về
```

### Bước 2 — Tạo Môi Trường Ảo (Khuyến Nghị)

```bash
# Tạo môi trường ảo
python -m venv venv

# Kích hoạt môi trường ảo
# Trên Windows:
venv\Scripts\activate

# Trên macOS/Linux:
source venv/bin/activate
```

### Bước 3 — Cài Đặt Các Thư Viện

```bash
pip install -r requirements.txt
```

### Bước 4 — Khởi Động Jupyter Notebook

```bash
jupyter notebook
```

Trình duyệt sẽ tự động mở tại `http://localhost:8888`. Điều hướng vào thư mục `notebooks/`.

---

## 📓 Thứ Tự Chạy Các Notebook

> ⚠️ **Quan trọng:** Chạy các notebook **theo đúng thứ tự số** từ `01` đến `08` để đảm bảo dữ liệu được xử lý tuần tự và chính xác.

---

## 📈 Chạy Dashboard Trực Quan Hóa

Dashboard hỗ trợ so sánh, kiểm chứng chất lượng xử lý dữ liệu, phát hiện sự khác biệt giữa dataset thô và sau xử lý

Sau khi hoàn thành tất cả các notebook, khởi chạy dashboard tương tác:

```bash
# Di chuyển vào thư mục src
cd src

# Chạy dashboard (Streamlit)
streamlit run dashboard.py

# Hoặc nếu dùng Dash/Plotly
python dashboard.py
```

Dashboard sẽ mở tại `http://localhost:8501` (Streamlit) hoặc `http://localhost:8050` (Dash), hiển thị:

- Tổng quan dữ liệu — Xem thông tin cơ bản, shape, cột và thống kê mô tả
- Phân phối dữ liệu — Biểu đồ histogram so sánh phân bố của từng biến
- Box Plot — Ngoại lai — Phát hiện giá trị bất thường và so sánh độ lệch
- Tương quan dữ liệu — Heatmap ma trận tương quan để hiểu mối liên hệ giữa các biến
- Chuỗi thời gian — Biểu đồ xu hướng theo thời gian để theo dõi biến động
- Missing Values — Phân tích và so sánh các giá trị khuyết trong hai dataset

Để chạy dashboard với Docker, tất cả hướng dẫn chi tiết và code có sẵn tại: [Xem tại đây](https://github.com/dangloc623-blip/aqi_dashboard_ds108.git) (bạn có thể cần clone repo này)

---

## 🔄 Tóm Tắt Luồng Chạy

```
Thu thập dữ liệu       →  01_data_collection
        ↓
Chuẩn hóa thời gian    →  02_time_normalization_and_temporal_split
        ↓
EDA dữ liệu thô        →  03_exploratory_data_analysis_raw
        ↓
Làm sạch dữ liệu       →  04_data_cleaning
        ↓
Điền khuyết            →  05_data_imputation
        ↓
Mô hình baseline       →  06_model_phase1
        ↓
Mô hình nâng cao (FE)  →  07_model_phase2_FE
        ↓
EDA dữ liệu đã xử lý   →  08_exploratory_data_analysis_processed
```

---

## 📋 Kết Quả Thực Nghiệm 


Nhằm đảm bảo tính khách quan và ngăn chặn tuyệt đối hiện tượng rò rỉ dữ liệu (Data Leakage) trên dữ liệu chuỗi thời gian, toàn bộ thực nghiệm được đánh giá trên chiến lược chia tập dữ liệu theo tuần tự thời gian nguyên bản với tỷ lệ **8:1:1 (Train : Validation : Test)**. 

Quá trình mô hình hóa được chia làm hai giai đoạn để kiểm chứng sức mạnh của kỹ thuật trích xuất đặc trưng (Feature Engineering):

### 1. Giai đoạn 1: Không gian đặc trưng thô (Baseline)
Sử dụng 17 biến gốc bao gồm các thông số khí tượng và nồng độ chất ô nhiễm tại một thời điểm đơn lẻ.

| Mô hình | Accuracy | Precision | Recall | F1-Weighted | F1-Macro |
|:---|:---:|:---:|:---:|:---:|:---:|
| **Random Forest** | 0.777 | 0.772 | 0.774 | 0.770 | 0.604 |
| **Extra Trees** | 0.719 | 0.716 | 0.719 | 0.707 | 0.519 |
| **XGBoost** | 0.680 | 0.758 | 0.680 | 0.619 | 0.543 |


### 2. Giai đoạn 2: Không gian đặc trưng mở rộng (117 biến)
Tích hợp thêm các đặc trưng động lực học như biến trễ (lag 1-3h), trung bình/độ lệch chuẩn trượt (cửa sổ 3h, 6h), sai phân và mã hóa tuần hoàn (sine/cosine) cho mốc thời gian.

| Mô hình | Accuracy | Precision | Recall | F1-Weighted | F1-Macro |
|:---|:---:|:---:|:---:|:---:|:---:|
| **Extra Trees** | **0.800** | **0.795** | **0.800** | **0.795** | **0.651** |
| **Random Forest** | 0.774 | 0.787 | 0.774 | 0.776 | 0.643 |
| **XGBoost** | 0.710 | 0.770 | 0.711 | 0.725 | 0.560 |


> **💡 Đánh giá chuyên sâu:**
> * **Giới hạn của dữ liệu thô:** Tại Giai đoạn 1, F1-Macro của cả 3 mô hình đều rất thấp (chỉ từ 0.519 đến 0.604). Việc thiếu thông tin quá khứ khiến mô hình gần như "mù" trước các pha ô nhiễm cực đoan (thiểu số).
> * **Giải pháp thay thế SMOTE:** Khước từ việc dùng SMOTE (nhằm bảo vệ tính liên tục của chuỗi thời gian) là một quyết định đúng đắn. Các biến động lực học (lag, rolling) đã đóng vai trò là "trí nhớ ngắn hạn", giúp cải thiện rõ rệt năng lực nhận diện các lớp thiểu số.
> * **Sự bứt phá của Extra Trees:** Trong không gian 117 biến có độ đa cộng tuyến cao, cơ chế chọn ngưỡng phân chia ngẫu nhiên cực đoan của Extra Trees đã phát huy sức mạnh tối đa, vươn lên dẫn đầu với **Accuracy 80.0%** và **F1-Macro tăng vọt +12.81%** (lên 65.1%).
---

## 🧭 Tự Đánh Giá Dự Án

### 👍 Điểm Mạnh

- **Phương pháp luận tiền xử lý chặt chẽ:** Hệ thống phân biệt rõ ràng giữa lỗi thiết bị do sai số kỹ thuật và biến động môi trường thực tế thông qua việc áp dụng bộ lọc Ontology vật lý, Spike Filter và Freeze Filter.
- **Feature engineering có hệ thống:** Dự án chẩn đoán chính xác ba cơ chế khuyết thiếu (MCAR, MAR, MNAR) và áp dụng linh hoạt các chiến lược nội suy phù hợp, bao gồm IterativeImputer HGB để phục hồi các block dữ liệu bị khuyết dài.
- **Feature Engineering hiệu quả cao:** Không gian đặc trưng được mở rộng mạnh mẽ từ 14 lên 117 biến bằng cách trích xuất các biến động lực học như biến trễ (lag), trung bình trượt và sai phân, giúp cải thiện vượt trội hiệu năng nhận diện của các mô hình.  
- **Bảo toàn chuỗi thời gian gốc:** Tuyệt đối không sử dụng các kỹ thuật sinh mẫu nhân tạo (như SMOTE) để xử lý mất cân bằng lớp, nhằm giữ nguyên tính liên tục của dữ liệu và triệt tiêu rủi ro rò rỉ dữ liệu (data leakage).
### 👎 Hạn Chế

- **Giới hạn về phạm vi không gian:** Toàn bộ dữ liệu được khai thác từ một trạm quan trắc duy nhất, làm giảm đáng kể khả năng tổng quát hóa kết quả sang các khu vực có đặc điểm giao thông hoặc vi khí hậu khác tại TP. Hồ Chí Minh.
- **Thách thức với cơ chế khuyết MNAR:** Việc phục hồi thuộc tính O3 gặp nhiều khó khăn, mô hình nội suy hiện tại có thể dẫn đến việc đánh giá thấp biên độ cực đại (có thể O3 quá cao dẫn đến missing) thực tế của chất ô nhiễm này.
- **Hiệu suất trên các lớp thiểu số:** Sự phân bổ nhãn aqi_label mất cân bằng khiến các mô hình học máy nhóm cây quyết định chưa nhận diện thực sự xuất sắc các mức độ ô nhiễm cực đoan như "Kém" và "Nguy hại".
---

## 🚀 Hướng Phát Triển Tiếp Theo

- Mở rộng nguồn thu thập đa trạm từ các mạng lưới quan trắc để thiết lập bản đồ ô nhiễm không gian toàn thành phố.  
- Nghiên cứu ứng dụng các phương pháp chuyên biệt như mô hình Tobit, hồi quy kiểm duyệt (censored regression), hoặc các mạng sinh dữ liệu (VAE, GAIN) để điền khuyết thuộc tính O3 sát với phân phối thực tế hơn.
- Thử nghiệm các kiến trúc học sâu (Deep Learning) sinh ra dành riêng cho chuỗi thời gian như LSTM, Temporal Fusion Transformer (TFT) hoặc TimesNet để tối ưu hóa khả năng nắm bắt phụ thuộc dài hạn.
- Áp dụng các hướng tiếp cận cost-sensitive learning (hàm mất mát nhạy cảm với chi phí) hoặc học tập dưới phân phối dịch chuyển để giải quyết dứt điểm rào cản mất cân bằng lớp.        

---

## 👥 Thành Viên Nhóm

Nguyễn Trung Kiên - 24520888@gm.uit.edu.vn 

Đặng Đức Lộc - 24520976@gm.uit.edu.vn

---
Dưới sự hướng dẫn của TS. Nguyễn Gia Tuấn Anh và CN. Trần Quốc Khánh.
## 📄 Giấy Phép

Dự án được phát triển phục vụ mục đích học thuật trong khuôn khổ môn học **DS108 — Đại học Công nghệ Thông tin, ĐHQG TP.HCM**.
