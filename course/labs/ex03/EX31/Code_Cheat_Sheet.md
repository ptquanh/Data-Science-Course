# EX31 — Code học thuộc: Line chart & Time Series

> Chỉ cần nhớ **7 pattern** dưới đây. Đổi tên cột/năm/window là làm được gần hết bài.

## 0. Khung mở bài

```python
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style='whitegrid')
df = pd.read_csv('data/DailyDelhiClimateTrain.csv')
df['date'] = pd.to_datetime(df['date'])
df = df.sort_values('date')
```

## 1. Kiểm tra + làm sạch

```python
df.info()
print(df.isna().sum())
print(df.duplicated().sum())
df = df.drop_duplicates()

display(df.describe())
median = df['meanpressure'].median()
df.loc[(df['meanpressure'] < 900) | (df['meanpressure'] > 1100), 'meanpressure'] = median
```

## 2. Line chart — câu cơ bản

```python
plt.figure(figsize=(12,5))
sns.lineplot(data=df, x='date', y='meantemp')
plt.title('Title')
plt.xlabel('Date'); plt.ylabel('Value')
plt.show()
```

Matplotlib tương đương:

```python
plt.plot(df['date'], df['meantemp'])
plt.show()
```

## 3. Hai biến, hai trục Y

```python
fig, ax1 = plt.subplots(figsize=(12,5))
ax1.plot(df['date'], df['meantemp'])
ax1.set_ylabel('Temperature')

ax2 = ax1.twinx()
ax2.plot(df['date'], df['humidity'])
ax2.set_ylabel('Humidity')
plt.show()
```

## 4. Lọc theo năm

```python
df_2014 = df[df['date'].dt.year == 2014]
sns.lineplot(data=df_2014, x='date', y='meantemp')
plt.show()
```

## 5. Moving Average — 7/30/365 ngày

```python
df['ma7'] = df['meantemp'].rolling(window=7).mean()
plt.plot(df['date'], df['meantemp'], label='Daily')
plt.plot(df['date'], df['ma7'], label='MA 7')
plt.legend(); plt.show()
```

> Đổi `7` thành `30` hoặc `365`.

## 6. Gom theo tháng

```python
monthly = df.set_index('date').resample('ME').mean().reset_index()
plt.plot(monthly['date'], monthly['meantemp'])
plt.show()
```

## 7. Kiểm tra mùa vụ

```python
df['month'] = df['date'].dt.month
df['year'] = df['date'].dt.year
sns.lineplot(data=df, x='month', y='meantemp', hue='year')
plt.show()
```

## Nhớ theo nhóm câu

- Line chart nhiệt độ/độ ẩm → **Pattern 2**
- So sánh 2 biến → **Pattern 3**
- Một/nhiều năm cụ thể → **Pattern 4**
- Xu hướng ngắn/dài hạn → **Pattern 5**
- Theo tháng → **Pattern 6**
- Seasonal pattern → **Pattern 7**

### Thần chú

`datetime → sort → lineplot → rolling → resample → month/year`
