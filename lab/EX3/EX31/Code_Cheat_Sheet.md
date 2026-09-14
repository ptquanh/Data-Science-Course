# 🚀 Cheat Sheet: Vẽ Biểu Đồ Đường (Line Chart)

Tóm tắt các đoạn code ngắn gọn, dễ nhớ nhất dùng cho bài thi/thực hành môn Khoa học dữ liệu.

## 1. Import Thư Viện & Tiền Xử Lý Dữ Liệu
```python
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# 1. Đọc dữ liệu
df = pd.read_csv('data.csv')

# 2. Chuyển cột chuỗi thành định dạng thời gian (Datetime)
df['date'] = pd.to_datetime(df['date'])

# 3. Sắp xếp dữ liệu theo thời gian (Bắt buộc khi vẽ chuỗi thời gian)
df = df.sort_values('date')
```

---

## 2. Cách 1: Dùng Matplotlib (Trực tiếp, cơ bản)
**Công thức lõi:** `plt.plot(cột_x, cột_y)`

```python
plt.figure(figsize=(12, 5)) # 1. Tạo khung vẽ (Dài 12, Rộng 5)

# 2. Lệnh vẽ chính
plt.plot(df['date'], df['meantemp'], color='coral')

# 3. Gắn nhãn (Trang trí)
plt.title('Tiêu đề biểu đồ')
plt.xlabel('Trục X (Thời gian)')
plt.ylabel('Trục Y (Giá trị)')
plt.grid(True) # Bật đường lưới nền

# 4. Hiển thị
plt.show() 
```

---

## 3. Cách 2: Dùng Seaborn (Đẹp, tự động hoá cao)
**Công thức lõi:** `sns.lineplot(data=..., x='...', y='...')`

```python
plt.figure(figsize=(12, 5)) # 1. Tạo khung vẽ

# 2. (Tuỳ chọn) Chọn style nền cho đẹp
sns.set_theme(style="whitegrid")

# 3. Lệnh vẽ chính (chỉ cần gọi tên DataFrame và tên cột)
sns.lineplot(data=df, x='date', y='meantemp', color='teal')

# 4. Gắn nhãn (Vẫn xài plt giống hệt Matplotlib)
plt.title('Tiêu đề biểu đồ')
plt.xlabel('Trục X (Thời gian)')
plt.ylabel('Trục Y (Giá trị)')

# 5. Hiển thị
plt.show()
```

---

## 💡 4 Mẹo học thuộc nhanh (Thần chú):
1. **Xử lý Time Series:** Cứ thấy cột ngày tháng là phải gõ ngay `pd.to_datetime()` và `sort_values()`.
2. **Kẹp chả:** Code vẽ luôn bị kẹp giữa `plt.figure(...)` (mở) và `plt.show()` (đóng).
3. **Phân biệt lệnh vẽ:**
   - **Matplotlib:** Nhét hẳn cột vào `plt.plot(df['A'], df['B'])`
   - **Seaborn:** Đưa Dataframe vào và gọi tên cột `sns.lineplot(data=df, x='A', y='B')`
4. **Trang trí giống nhau:** Dù dùng cách nào thì Title, Xlabel, Ylabel đều dùng lệnh `plt.` của Matplotlib.
