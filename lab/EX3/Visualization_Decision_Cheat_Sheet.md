# CHEAT SHEET — Nhìn bài toán → chọn biểu đồ → code ngay

> Mục tiêu: dùng tại lớp khi **không có mạng**. Không học từng bài; chỉ cần xác định **kiểu biến + câu hỏi** rồi chọn pattern tương ứng.
>
> Tham khảo code chi tiết: `EX31/Code_Cheat_Sheet.md` → line/time series, `EX32/...` → bar, `EX33/...` → scatter/correlation, `EX34/...` → boxplot/IQR.

---

## 1. Quy trình 30 giây trước khi vẽ

```python
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style='whitegrid')
df = pd.read_csv('data/...csv')

print(df.shape)
df.info()
print(df.isna().sum())
print('duplicate:', df.duplicated().sum())
display(df.describe(include='all').T)
```

### Làm sạch tối thiểu

```python
df = df.drop_duplicates()

# Nếu thiếu ít và cần các cột đó để vẽ
clean = df.dropna(subset=['X', 'Y']).copy()

# Hoặc điền nếu hợp lý
# df['num'] = df['num'].fillna(df['num'].median())
# df['cat'] = df['cat'].fillna(df['cat'].mode()[0])
```

**Không tự động xóa outlier.** Trước tiên kiểm tra nó là lỗi dữ liệu hay giá trị thật. Với trực quan hóa, thường **không cần MinMaxScaler/Z-score** vì nên giữ đơn vị gốc dễ diễn giải.

Nếu có thời gian:

```python
# Kiểm tra category
for c in df.select_dtypes(include='object'):
    print(c, df[c].unique())

# Kiểm tra miền giá trị theo đề bài
print(df['age'].min(), df['age'].max())
```

---

# 2. BẢNG QUYẾT ĐỊNH — đọc câu hỏi rồi chọn

| Câu hỏi / dữ liệu                    | Biểu đồ                    | Pattern |
| ------------------------------------ | -------------------------- | ------- |
| Xu hướng theo **thời gian**          | **Line chart**             | A       |
| Đếm/tỷ lệ của **1 biến categorical** | **Bar chart**              | B       |
| So sánh **2 categorical**            | **Grouped/Stacked bar**    | C       |
| So sánh **trung bình** giữa các nhóm | **Bar + groupby mean**     | D       |
| Quan hệ giữa **2 biến số**           | **Scatter plot**           | E       |
| Muốn thấy thêm **đường xu hướng**    | **Regplot**                | F       |
| X là mức rời rạc, Y là số            | **Stripplot** hoặc Boxplot | G       |
| Phân phối của **1 biến số**          | **Histogram/KDE**          | H       |
| Median, Q1, Q3, IQR, outlier         | **Boxplot**                | I       |
| So sánh phân phối số giữa các nhóm   | **Boxplot theo nhóm**      | J       |
| Muốn thêm nhóm thứ 3                 | `hue=`                     | K       |
| Nhiều biểu đồ cần so cạnh nhau       | **Subplots**               | L       |
| Độ không chắc chắn/sai số            | **Error bar**              | M       |

### Nhớ cực ngắn

**Time → Line | Category → Bar | Number + Number → Scatter | Distribution/Outlier → Hist/Box**

---

# 3. CODE PATTERN PHẢI THUỘC

## A. Thời gian → Line chart

```python
df['date'] = pd.to_datetime(df['date'])
df = df.sort_values('date')

sns.lineplot(data=df, x='date', y='value')
plt.title('Title'); plt.show()
```

### Lọc năm / moving average

```python
d = df[df['date'].dt.year == 2014]

df['ma7'] = df['value'].rolling(7).mean()
plt.plot(df['date'], df['value'], label='Daily')
plt.plot(df['date'], df['ma7'], label='MA7')
plt.legend(); plt.show()
```

> Từ EX31: `datetime → sort → lineplot → rolling/resample`.

---

## B. 1 categorical → Bar chart

```python
c = df['sex'].value_counts()
c.plot.bar(rot=0)
plt.ylabel('Count'); plt.show()
print(c)
```

Tỷ lệ %:

```python
print(df['sex'].value_counts(normalize=True).mul(100).round(2))
```

---

## C. 2 categorical → Crosstab + Bar

```python
ct = pd.crosstab(df['sex'], df['internet'])
ct.plot.bar(rot=0)                 # grouped
# ct.plot.bar(stacked=True, rot=0) # stacked
plt.show()
```

Nếu đề hỏi **cơ cấu/tỷ lệ trong từng nhóm**:

```python
pct = ct.div(ct.sum(axis=1), axis=0).mul(100)
pct.plot.bar(stacked=True, rot=0)
plt.ylim(0,100); plt.show()
```

---

## D. Trung bình theo nhóm → Groupby + Bar

```python
g = df.groupby('sex')['G3'].mean()
g.plot.bar(rot=0)
plt.ylabel('Average G3'); plt.show()
print(g)
```

> Bar = so sánh **một giá trị tổng hợp** giữa các nhóm. Nếu muốn thấy **toàn bộ phân phối**, dùng boxplot.

---

## E. 2 biến số → Scatter + correlation

```python
sns.scatterplot(data=df, x='absences', y='G3', alpha=.7)
plt.show()
print('corr =', df['absences'].corr(df['G3']))
```

**Đọc nhanh corr:** gần `+1` dương mạnh, gần `-1` âm mạnh, gần `0` ít quan hệ tuyến tính.

---

## F. Muốn nhìn trend → Regplot

```python
sns.regplot(data=df, x='G2', y='G3',
            scatter_kws={'alpha':.4})
plt.show()
```

Chỉ dùng đường trend để mô tả **mối liên hệ**, không kết luận nhân quả.

---

## G. X rời rạc nhưng Y là số → Stripplot

```python
sns.stripplot(data=df, x='studytime', y='G3',
              jitter=.2, alpha=.6)
plt.show()
print(df.groupby('studytime')['G3'].agg(['mean','std','count']))
```

Nếu cần median/IQR/phân phối rõ hơn → chuyển sang **boxplot**.

---

## H. Phân phối 1 biến số → Histogram / KDE

```python
sns.histplot(data=df, x='G3', bins=15, kde=True)
plt.show()
```

- Histogram: nhìn tần suất, lệch trái/phải, nhiều đỉnh.
- KDE: phiên bản làm mượt của phân phối.

---

## I. Boxplot + IQR + outlier

```python
s = df['value'].dropna()
q1 = s.quantile(.25)
q3 = s.quantile(.75)
iqr = q3 - q1
lo = q1 - 1.5*iqr
hi = q3 + 1.5*iqr
out = s[(s < lo) | (s > hi)]

sns.boxplot(y=s)
plt.show()
print('median=', s.median(), 'IQR=', iqr)
print('outliers=', out.tolist())
```

> Boxplot dùng khi đề nhắc: **median, quartile, spread, IQR, outlier**.

---

## J. So sánh phân phối giữa các nhóm → Boxplot theo nhóm

```python
sns.boxplot(data=df, x='species', y='body_mass_g')
plt.show()
print(df.groupby('species')['body_mass_g'].median())
```

Thêm nhóm thứ 3:

```python
sns.boxplot(data=df, x='species', y='body_mass_g', hue='sex')
plt.show()
```

---

## K. Thêm biến categorical thứ 3 → `hue`

```python
sns.scatterplot(data=df, x='absences', y='G3', hue='sex')
plt.show()
```

> `hue` = tô màu theo nhóm. Dùng khi legend không quá nhiều nhóm.

---

## L. Nhiều biểu đồ → Subplots

```python
fig, axs = plt.subplots(1,2,figsize=(10,4))
sns.scatterplot(data=df, x='X1', y='Y', ax=axs[0])
sns.boxplot(data=df, x='group', y='Y', ax=axs[1])
plt.tight_layout(); plt.show()
```

---

## M. Có mean ± error/độ không chắc chắn → Error bar

```python
plt.errorbar(x, y, yerr=err, fmt='o-', capsize=4)
plt.show()
```

---

# 4. Nếu cô hỏi "nên dùng biểu đồ nào?"

1. **Có cột date/time?** → Line.
2. **Chỉ categorical?** → Bar / crosstab.
3. **Hai biến đều numeric?** → Scatter; cần trend → regplot.
4. **Một categorical + một numeric?**
   - hỏi **mean** → Bar + groupby.
   - hỏi **phân phối/median/outlier** → Boxplot.
5. **Một numeric duy nhất?**
   - hỏi hình dạng phân phối → Histogram/KDE.
   - hỏi IQR/outlier → Boxplot.
6. **Có biến nhóm thứ 3?** → `hue=` hoặc subplot.

---

# 5. Câu phân tích sau khi vẽ — công thức nói nhanh

### Line

> Giá trị có xu hướng **tăng/giảm/dao động**, có/không có **mùa vụ**, và xuất hiện đỉnh/đáy tại ...

### Bar

> Nhóm **A cao nhất**, nhóm **B thấp nhất**; chênh lệch giữa các nhóm là ...

### Scatter

> Hai biến có quan hệ **dương/âm/yếu/mạnh**; `corr = ...`; có/không có outlier. **Không suy ra nhân quả**.

### Histogram

> Phân phối **đối xứng/lệch trái/lệch phải**, tập trung quanh ..., có thể có ... đỉnh.

### Boxplot

> So sánh **median → IQR → phạm vi → outlier**. Median cao hơn không có nghĩa mọi quan sát đều cao hơn.

---

# 6. Những lỗi dễ mất điểm

- Vẽ ngay mà **không kiểm tra missing/duplicate/giá trị sai**.
- Dùng line chart cho category không có thứ tự thời gian.
- Chỉ nhìn mean rồi kết luận về cả phân phối.
- Xóa outlier chỉ vì boxplot đánh dấu nó.
- Dùng correlation để kết luận **nguyên nhân–kết quả**.
- Quá nhiều category trong một bar chart → sort + `head()` hoặc bar ngang.
- Quên `pd.to_datetime()` và `sort_values()` khi làm time series.

---

# 7. 4 thần chú từ các lab

```text
EX31: datetime → sort → lineplot → rolling/resample
EX32: value_counts → crosstab → groupby → bar
EX33: scatter → corr → regplot → IQR
EX34: boxplot → quantile(.25/.75) → IQR → groupby
```

**Nếu bí:** xác định `X` là gì, `Y` là gì, numeric hay categorical, có time hay không → quay lại bảng quyết định ở đầu file.
