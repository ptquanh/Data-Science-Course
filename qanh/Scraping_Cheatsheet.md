# Bí kíp Code Học Thuộc Lòng (Đề thi Khoa Học Dữ Liệu) 🚀

Tài liệu này được tối ưu hóa bám sát 100% vào 2 câu hỏi trong đề bài của bạn, được viết rút gọn nhất có thể để học thuộc lòng trong 10 phút.

---

## 🎯 CÂU 1: Viết code cào dữ liệu từ link gốc và cào thêm 10 link liên quan

**Mục tiêu:** Mở link gốc $\rightarrow$ Lấy 10 link $\rightarrow$ Vào từng link lấy: Tên công ty, Loại công việc, Kinh nghiệm, Mức lương, Yêu cầu tuyển dụng $\rightarrow$ Lưu CSV.

```python
import time
import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver

# 1. SETUP & TRUY CẬP LINK GỐC
driver = webdriver.Chrome()
root_link = "https://www.linkedin.com/jobs/search?keywords=AI&location=Vietnam"
driver.get(root_link)
time.sleep(3)

# 2. LẤY 10 LINK LIÊN QUAN
soup = BeautifulSoup(driver.page_source, 'html.parser')
links = []
for a in soup.find_all('a', href=True):
    if 'view' in a['href']: # Lọc link công việc
        links.append(a['href'])
        if len(links) == 10: break # Dừng đúng 10 link theo đề bài

# 3. VÀO TỪNG LINK CÀO DỮ LIỆU
data = []
for url in links:
    driver.get(url)
    time.sleep(2)
    soup = BeautifulSoup(driver.page_source, 'html.parser')

    # Hàm con try-except (Bí kíp để không bị sập code)
    def get_text(css_class):
        try: return soup.find(class_=css_class).text.strip()
        except: return "N/A"

    data.append({
        "Tên công ty": get_text('topcard__org-name-link'),
        "Loại công việc": get_text('job-criteria__item--type'), # VD: Full-time
        "Kinh nghiệm": get_text('job-criteria__item--seniority'), # VD: Entry level
        "Mức lương": get_text('salary-compensation'),
        "Yêu cầu tuyển dụng": get_text('show-more-less-html__markup') # Mô tả công việc
    })

# 4. LƯU THÀNH FILE CSV
df = pd.DataFrame(data)
df.to_csv("ThongTinTuyenDung_AI.csv", index=False, encoding='utf-8-sig')
driver.quit()
```

---

## 🎯 CÂU 2: Phân tích dữ liệu thông tin tuyển dụng AI

**Mục tiêu:** Đọc file CSV và tiến hành phân tích các trường dữ liệu: Tên công ty, Loại công việc, Kinh nghiệm, Mức lương và Yêu cầu tuyển dụng.

```python
import pandas as pd
import matplotlib.pyplot as plt

# 1. ĐỌC DỮ LIỆU
df = pd.read_csv("ThongTinTuyenDung_AI.csv")

# ----------------------------------------------------
# 2. PHÂN TÍCH TÊN CÔNG TY (Ai tuyển nhiều nhất?)
# ----------------------------------------------------
print("--- Top công ty tuyển dụng AI ---")
print(df['Tên công ty'].value_counts().head(5))

# ----------------------------------------------------
# 3. PHÂN TÍCH LOẠI CÔNG VIỆC (Full-time vs Part-time)
# ----------------------------------------------------
df['Loại công việc'].value_counts().plot(kind='bar', color='green')
plt.title("Phân bố Loại Công Việc")
plt.show()

# ----------------------------------------------------
# 4. PHÂN TÍCH KINH NGHIỆM (Biểu đồ tròn)
# ----------------------------------------------------
df['Kinh nghiệm'].value_counts().plot(kind='pie', autopct='%1.1f%%')
plt.title("Yêu cầu Kinh Nghiệm (Seniority)")
plt.ylabel('') # Tắt nhãn trục y cho đẹp
plt.show()

# ----------------------------------------------------
# 5. PHÂN TÍCH MỨC LƯƠNG
# ----------------------------------------------------
# Lọc bỏ những công ty không công khai lương ("N/A")
df_salary = df[df['Mức lương'] != "N/A"]
print("\n--- Danh sách mức lương công khai ---")
print(df_salary[['Tên công ty', 'Mức lương']])

# ----------------------------------------------------
# 6. PHÂN TÍCH YÊU CẦU TUYỂN DỤNG (Tìm Keyword Kỹ Năng)
# ----------------------------------------------------
# Đếm xem có bao nhiêu bài tuyển dụng yêu cầu kỹ năng cụ thể
all_requirements = " ".join(df['Yêu cầu tuyển dụng'].astype(str)).lower()

skills_to_check = ['python', 'machine learning', 'deep learning', 'sql', 'pytorch']
print("\n--- Thống kê Kỹ năng được yêu cầu ---")
for skill in skills_to_check:
    count = all_requirements.count(skill)
    print(f"- {skill.capitalize()}: xuất hiện {count} lần")
```

---

## 💡 CÁCH NHỚ NHANH NHẤT KHI VÀO PHÒNG THI

1. **Câu 1 (Cào dữ liệu):** Nhớ biến `data = []`. Dùng hàm con `get_text()` chứa `try..except` $\rightarrow$ Gọi hàm này 5 lần cho 5 trường dữ liệu đề yêu cầu (Công ty, Loại, Kinh nghiệm, Lương, Yêu cầu). Xong thả vào `pd.DataFrame()`.
2. **Câu 2 (Phân tích):** Chỉ cần nhớ thần chú **`df['Tên cột'].value_counts().plot()`**.
   - Thích hình cột thì `.plot(kind='bar')`.
   - Thích hình tròn thì `.plot(kind='pie')`.
3. - Phân tích mô tả (NLP chữ): Gộp tất cả chữ thành 1 chuỗi dài `.join()`, chuyển về chữ thường `.lower()`, rồi dùng lệnh `.count('từ khóa')` để đếm. Đơn giản, cực dễ nhớ mà giám khảo rất thích!

---

## 🎯 CÂU 3: Crawl dữ liệu bằng API (JSON API)

**Mục tiêu:** Sử dụng thư viện `requests` để gọi một public API (giao diện lập trình ứng dụng mở), lấy dữ liệu thô dạng JSON, chuyển thành bảng và lưu ra file. Đây là cách thu thập dữ liệu "sạch", chuẩn và tốc độ nhanh nhất.

**Ví dụ:** Sử dụng API miễn phí của JSONPlaceholder (bạn có thể thay thế bằng link API thực tế trong đề thi).

```python
import requests
import pandas as pd

# 1. KHAI BÁO URL CỦA API
api_url = "https://jsonplaceholder.typicode.com/users"

# 2. GỬI YÊU CẦU LẤY DỮ LIỆU (GET REQUEST)
response = requests.get(api_url)

# Kiểm tra xem web có trả về thành công không (Mã 200 là OK)
if response.status_code == 200:
    # 3. ÉP KIỂU DỮ LIỆU SANG JSON
    json_data = response.json()

    # 4. CHUYỂN JSON THÀNH BẢNG (DATAFRAME) VÀ LƯU CSV
    # Nhờ thư viện Pandas, list json sẽ tự động biến thành bảng
    df = pd.DataFrame(json_data)

    # Rút gọn bảng: Chỉ lấy một vài cột quan trọng (Tuỳ chọn)
    df_short = df[['name', 'email', 'phone', 'website']]

    # Lưu ra file CSV
    df_short.to_csv("API_Data.csv", index=False, encoding='utf-8-sig')
    print("✅ Đã crawl API và lưu thành công!")

else:
    print(f"❌ Lỗi truy cập API. Mã lỗi: {response.status_code}")
```

**🧠 Cách nhớ nhanh:**
Chỉ cần nhớ 4 lệnh nối tiếp nhau: `requests.get(url)` $\rightarrow$ `.json()` $\rightarrow$ `pd.DataFrame()` $\rightarrow$ `.to_csv()`.
