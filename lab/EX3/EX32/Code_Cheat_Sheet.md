# EX32 — Code học thuộc: Bar Chart

> Trọng tâm: **value_counts → crosstab → groupby → plot.bar**.

## 0. Khung mở bài

```python
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

df = pd.read_csv('data/student-mat.csv', sep=';')
```

## 1. Kiểm tra nhanh

```python
df.info()
print(df.isna().sum())
print(df.duplicated().sum())
df = df.drop_duplicates()
```

## 2. Đếm 1 biến + bar chart

```python
c = df['sex'].value_counts()
c.plot.bar(rot=0)
plt.ylabel('Count')
plt.show()
print(c)
```

> Dùng cho `sex`, `school`, `age`, `internet`, `higher`, `studytime`, `Mjob`, `failures`...

## 3. Tính phần trăm

```python
pct = df['internet'].value_counts(normalize=True).mul(100)
print(pct.round(2))
```

## 4. So sánh 2 biến — crosstab

```python
ct = pd.crosstab(df['sex'], df['internet'])
ct.plot.bar(rot=0)
plt.show()
print(ct)
```

### Stacked bar

```python
ct.plot.bar(stacked=True, rot=0)
plt.show()
```

### Phần trăm theo hàng

```python
pct = ct.div(ct.sum(axis=1), axis=0).mul(100)
print(pct.round(2))
```

## 5. Trung bình theo nhóm

```python
g = df.groupby('sex')['G3'].mean()
g.plot.bar(rot=0)
plt.ylim(0,20)
plt.show()
print(g)
```

> Đổi `sex` → `studytime`, đổi `G3` → `absences` khi cần.

## 6. Chia điểm thành nhóm

```python
df['grade_cat'] = pd.cut(
    df['G3'],
    bins=[-0.1, 9, 14, 20],
    labels=['Low','Medium','High']
)
print(df['grade_cat'].value_counts())
```

## 7. Top-N + bar ngang

```python
g = df.groupby('Mjob')['G3'].mean().sort_values(ascending=False).head(5)
g.sort_values().plot.barh()
plt.show()
```

## 8. 100% stacked bar

```python
ct = pd.crosstab(df['school'], df['higher'])
pct = ct.div(ct.sum(axis=1), axis=0).mul(100)
pct.plot.bar(stacked=True, rot=0)
plt.ylim(0,100)
plt.show()
```

## Nhớ theo nhóm câu

- Đếm/tần suất 1 cột → **Pattern 2**
- Hỏi tỷ lệ % → **Pattern 3**
- So sánh 2 categorical → **Pattern 4**
- Hỏi điểm/vắng học trung bình theo nhóm → **Pattern 5**
- Low/Medium/High → **Pattern 6**
- Top 5 → **Pattern 7**
- So sánh cơ cấu % → **Pattern 8**

### Thần chú

`value_counts → crosstab → groupby → bar`
