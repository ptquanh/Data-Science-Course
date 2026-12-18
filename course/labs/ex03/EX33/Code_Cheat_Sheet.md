# EX33 — Code học thuộc: Scatter Plot & Correlation

> Trọng tâm: **scatter/strip → corr → regplot → outlier**.

## 0. Khung mở bài

```python
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

df = pd.read_csv('data/student-mat.csv', sep=';')
```

## 1. Scatter + correlation

```python
sns.scatterplot(data=df, x='absences', y='G3', alpha=.7)
plt.show()
print(df['absences'].corr(df['G3']))
```

> Đổi `absences` thành `age`, `G1`, `G2`, `Medu`, ...

## 2. Biến rời rạc → stripplot

```python
sns.stripplot(data=df, x='studytime', y='G3', jitter=.2, alpha=.6)
plt.show()
print(df.groupby('studytime')['G3'].agg(['mean','std','count']))
```

## 3. Thêm nhóm bằng hue

```python
sns.scatterplot(data=df, x='absences', y='G3', hue='sex', alpha=.7)
plt.show()
```

Hoặc:

```python
sns.stripplot(data=df, x='studytime', y='G3', hue='sex', dodge=True, jitter=.2)
plt.show()
```

## 4. Đường xu hướng tuyến tính

```python
sns.regplot(data=df, x='G2', y='G3', scatter_kws={'alpha':.4})
plt.show()
print(df['G2'].corr(df['G3']))
```

### Xu hướng bậc 2

```python
sns.regplot(data=df, x='failures', y='G3', order=2)
plt.show()
```

## 5. Ma trận correlation — tìm biến mạnh nhất

```python
num = df.select_dtypes(include=np.number)
c = num.corr()['G3'].drop('G3').sort_values(key=np.abs, ascending=False)
print(c.head(10))
```

## 6. Outlier bằng IQR

```python
q1, q3 = df['absences'].quantile([.25,.75])
iqr = q3 - q1
upper = q3 + 1.5*iqr
out = df[df['absences'] > upper]
print(out[['absences','G3']])
```

### So sánh trước/sau bỏ outlier

```python
trimmed = df[df['absences'] <= upper]
print('All:', df['absences'].corr(df['G3']))
print('Trimmed:', trimmed['absences'].corr(trimmed['G3']))
```

## 7. Chia khoảng rồi thống kê

```python
df['absence_band'] = pd.cut(df['absences'], [-1,5,10,20,100])
print(df.groupby('absence_band', observed=True)['G3'].agg(['mean','std','count']))
```

## 8. Nhiều biểu đồ cùng lúc

```python
fig, axs = plt.subplots(1,2,figsize=(10,4))
sns.regplot(data=df, x='G2', y='G3', ax=axs[0])
sns.regplot(data=df, x='absences', y='G3', ax=axs[1])
plt.tight_layout(); plt.show()
```

## Nhớ theo nhóm câu

- Quan hệ giữa 2 biến số → **Pattern 1**
- X rời rạc (studytime, Medu, ...) → **Pattern 2**
- So theo sex/school → **Pattern 3**
- Hỏi trend → **Pattern 4**
- Hỏi biến liên hệ mạnh nhất với G3 → **Pattern 5**
- Hỏi outlier/ảnh hưởng outlier → **Pattern 6**
- Chia nhóm mức độ → **Pattern 7**

### Thần chú

`scatter → corr → regplot → IQR`
