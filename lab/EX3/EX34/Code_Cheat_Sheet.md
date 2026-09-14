# EX34 — Code học thuộc: Box Plot & IQR

> Đây là bài **dễ học thuộc nhất**. Chỉ cần nhớ: **boxplot → groupby → IQR**.

## 0. Khung mở bài

```python
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

df = pd.read_csv('data/penguins.csv')
clean = df.dropna().copy()
```

## 1. Box plot 1 biến

```python
sns.boxplot(y=clean['body_mass_g'])
plt.show()
```

> Đổi sang `flipper_length_mm`, `bill_length_mm`, `bill_depth_mm`.

## 2. Công thức IQR + outlier — PHẢI THUỘC

```python
s = clean['body_mass_g']
q1 = s.quantile(.25)
q3 = s.quantile(.75)
iqr = q3 - q1
lo = q1 - 1.5*iqr
hi = q3 + 1.5*iqr
out = s[(s < lo) | (s > hi)]

print('median:', s.median())
print('Q1:', q1, 'Q3:', q3, 'IQR:', iqr)
print('outliers:', out.tolist())
```

## 3. Box plot theo nhóm

```python
sns.boxplot(data=clean, x='species', y='body_mass_g')
plt.show()
print(clean.groupby('species')['body_mass_g'].median())
```

> Đổi `species` → `sex`, `island`; đổi Y theo câu hỏi.

## 4. Hai nhóm cùng lúc — hue

```python
sns.boxplot(data=clean, x='species', y='body_mass_g', hue='sex')
plt.show()
```

## 5. Thống kê theo nhóm

```python
print(clean.groupby('species')['body_mass_g'].agg([
    'mean','median','std','min','max'
]))
```

### IQR từng nhóm

```python
def iqr(s):
    return s.quantile(.75) - s.quantile(.25)

print(clean.groupby('species')['body_mass_g'].agg(iqr))
```

## 6. Lọc một/vài loài

```python
adelie = clean[clean['species'] == 'Adelie']
```

Hai loài:

```python
pair = clean[clean['species'].isin(['Adelie','Chinstrap'])]
```

## 7. Box plot theo từng panel

```python
g = sns.catplot(
    data=clean, x='species', y='body_mass_g',
    col='sex', kind='box'
)
plt.show()
```

## 8. Nhiều box plot

```python
cols = ['bill_length_mm','bill_depth_mm','flipper_length_mm','body_mass_g']
fig, axs = plt.subplots(2,2,figsize=(12,9))
for ax, c in zip(axs.flat, cols):
    sns.boxplot(data=clean, x='species', y=c, ax=ax)
plt.tight_layout(); plt.show()
```

## 9. Box plot vs Histogram

```python
fig, axs = plt.subplots(1,2,figsize=(10,4))
sns.boxplot(y=clean['body_mass_g'], ax=axs[0])
sns.histplot(clean['body_mass_g'], bins=20, kde=True, ax=axs[1])
plt.show()
```

## Nhớ theo nhóm câu

- Phân phối một biến → **Pattern 1**
- Q1/Q3/IQR/outlier → **Pattern 2**
- So sánh species/sex/island → **Pattern 3**
- Species + sex → **Pattern 4**
- Mean/median/std/range → **Pattern 5**
- Chỉ xét Adelie/2 loài → **Pattern 6**
- Nhiều biểu đồ → **Pattern 7–9**

### Thần chú

`boxplot → quantile(.25/.75) → IQR → groupby`
