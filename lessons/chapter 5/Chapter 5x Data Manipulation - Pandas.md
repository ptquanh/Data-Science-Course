# Chương 5x: Thao tác dữ liệu với Pandas

> Nguồn: `Chapter 5x Data Manipulation - Pandas.pdf`  
> Số trang/slide: 70

---

## Slide 1: Chương 6: Thao tác dữ liệu

---

## Slide 2: Nội dung chính

- Giới thiệu
- Các cấu trúc dữ liệu cơ bản trong pandas
- Các chức năng cơ bản thiết yếu
- Đánh chỉ mục và chọn dữ liệu
- Đánh chỉ mục phân cấp
- Thao tác trên dữ liệu trong Pandas
- Xử lý dữ liệu thiếu
- Kết hợp các tập dữ liệu
- Tổng hợp và phân nhóm dữ liệu
- `pivot()` và `pivot_table()`

---

## Slide 3: Giới thiệu

- Pandas là thư viện Python dùng để làm việc với các tập dữ liệu.
- Pandas cung cấp các chức năng để phân tích, làm sạch, khám phá và thao tác dữ liệu.

```python
import numpy as np
import pandas as pd
```

---

## Slide 4: Các cấu trúc dữ liệu cơ bản trong pandas

Pandas cung cấp hai kiểu lớp chính để xử lý dữ liệu:

- Series: mảng một chiều có nhãn, có thể chứa dữ liệu thuộc nhiều kiểu như số nguyên, chuỗi, đối tượng Python, v.v.
- DataFrame: cấu trúc dữ liệu hai chiều, tổ chức dữ liệu như mảng hai chiều hoặc bảng gồm hàng và cột.

---

## Slide 5: Các cấu trúc dữ liệu cơ bản trong pandas

- Tạo Series bằng cách truyền vào một danh sách giá trị và để pandas tự tạo `RangeIndex` mặc định.

```python
     s = pd.Series([1, 3, 5, np.nan, 6])
```

- Tạo DataFrame bằng cách truyền vào một dictionary, trong đó key là nhãn cột và value là dữ liệu của cột.

```python
     df = pd.DataFrame(                       AAA BBB CCC
    {"AAA": [4, 5, 6, 7, 8, 9],                                                                      1   5 20 50
    "BBB": [10, 20, 30, 40, 50, 60],
                                        2   6 30 -30
    "CCC": [100, 50, -30, -50, -40, -80]}
                                          3   7 40 -50      )
                                          4   8 50 -40
```

5 9 60 -80

---

## Slide 6: Các chức năng cơ bản thiết yếu

---

## Slide 7: Các chức năng cơ bản thiết yếu

```python
Head và tail: xem nhanh một mẫu nhỏ của Series hoặc DataFrame
     s.head() # mặc định lấy 5 mẫu đầu
      df.tail(3)
```

Thuộc tính và dữ liệu nền: dùng để truy cập metadata. `shape` cho biết kích thước các trục của đối tượng, tương tự `ndarray`. Nhãn trục: Series có `index`; DataFrame có `index` (hàng) và `columns` (cột).

```python
     s.shape # (5,)
     print(df.shape) # (6, 3)
     s.index # RangeIndex(start=0, stop=5, step=1)
     df.index # RangeIndex(start=0, stop=6, step=1)
    df.columns # Index(['AAA', 'BBB', 'CCC'], dtype='object')
```

---

## Slide 8: Các chức năng cơ bản thiết yếu

`df.to_numpy()` trả về biểu diễn NumPy của dữ liệu nền. `df.describe()` cung cấp bản tóm tắt nhanh các thống kê mô tả của dữ liệu. [[4 10 100] [ 5 20 50] [ 6 30 -30] [ 7 40 -50] [ 8 50 -40] [ 9 60 -80]] AAA BBB CCC count 6.000000 6.000000 6.000000 mean 6.500000 35.000000 -8.333333 std 1.870829 18.708287 68.532231 min 4.000000 10.000000 -80.000000 25% 5.250000 22.500000 -47.500000 50% 6.500000 35.000000 -35.000000 75% 7.750000 47.500000 30.000000 max 9.000000 60.000000 100.000000

---

## Slide 9: Các chức năng cơ bản thiết yếu

`DataFrame.sort_index()` sắp xếp theo một trục; `DataFrame.sort_values()` sắp xếp theo giá trị. Ví dụ: `df.sort_index(axis=1, ascending=False)` và `df.sort_values(by="BBB")`. CCC BBB AAA 0 100 10 4 1 50 20 5 2 -30 30 6 3 -50 40 7 4 -40 50 8 5 -80 60 9 AAA BBB CCC 0 4 10 100 1 5 20 50 2 6 30 -30 3 7 40 -50 4 8 50 -40 5 9 60 -80

---

## Slide 10: Đánh chỉ mục và chọn dữ liệu

Chọn dữ liệu trong Series; chọn dữ liệu trong DataFrame.

---

## Slide 11: Chọn dữ liệu trong Series

```python
Series như một dictionary                          # data
                                                  a 0.25
                                            b 0.50
import pandas as pd                                                  c 0.75
data = pd.Series([0.25, 0.5, 0.75, 1.0],           d 1.00
                                                     dtype: float64     index=['a', 'b', 'c', 'd'])
print(data)                                            # data['b']
print(data['b'])                                      0.5
print(data.keys())
                                            # data.keys()
print(list(data.items()))                                                             Index(['a', 'b', 'c', 'd'], dtype='object')
```

# list(data.items()) [('a', 0.25), ('b', 0.5), ('c', 0.75), ('d', 1.0)]

---

## Slide 12: Chọn dữ liệu trong Series

# data['a':'c'] Chọn dữ liệu trong Series a 0.25 a 0.25 b 0.50 b 0.50 c 0.75 Series như một mảng một chiều c 0.75 dtype: float64 d 1.00 # cắt theo chỉ mục tường minh # data[0:2] dtype: float64 a 0.25print(data['a':'c']) b 0.50 dtype: float64 # cắt theo chỉ mục số nguyên ngầm định print(data[0:2]) # data[(data > 0.3) & (data < 0.8)] b 0.50 c 0.75 # lọc bằng mặt nạ (masking) dtype: float64 print(data[(data > 0.3) & (data < 0.8)]) # data[['a', 'e']] a 0.25 # đánh chỉ mục nâng cao (fancy indexing) e 1.25 print(data[['a', 'e']]) dtype: float64

---

## Slide 13: Chọn dữ liệu trong Series

Các bộ lập chỉ mục: loc, iloc và ix print(data.loc[1]) 'a'

```python
data = pd.Series(['a', 'b', 'c', 'd'],
                                                          print(data.loc[1:3])
         index=[2, 4, 6, 8])                                            1    a
                                            3   b
# tham chiếu chỉ mục tường minh                      dtype: object
print(data.loc[2])
                                                           print(data.iloc[1])
print(data.loc[2:6])
                                                                             'b'
```

```python
# tham chiếu chỉ mục ngầm định theo kiểu Python,        print(data.iloc[1:3])
bắt đầu từ 0                               3   b
                                            5    cprint(data.iloc[1])
                                                     dtype: objectprint(data.iloc[1:3])
```

---

## Slide 14: Chọn dữ liệu trong DataFrame

```python
                                        # data['area']
DataFrame như một dictionary                     California  423967
                                                Florida    170312
area = pd.Series({'California': 423967, 'Texas':    Illinois   149995
695662, 'New York': 141297, 'Florida': 170312,  New York   141297
'Illinois': 149995})                           Texas    695662
                                     Name: area, dtype: int64pop = pd.Series({'California': 38332521, 'Texas':
26448193, 'New York': 19651127, 'Florida':
                                        # data19552860, 'Illinois': 12882135})
                                                              area    pop       densitydata = pd.DataFrame({'area':area, 'pop':pop})
                                                 California    423967 38332521  90.413926
                                           Texas       695662 26448193  38.018740
data['area']
                                New York    141297 19651127 139.076746
data.area
                                                Florida      170312 19552860 114.806121
data['density'] = data['pop'] / data['area']
                                                        Illinois      149995 12882135  85.883763
```

---

## Slide 15: Chọn dữ liệu trong DataFrame

```text
                                                            area    pop       density
                                               California    423967 38332521  90.413926DataFrame như một mảng hai chiều
                                         Texas       695662 26448193  38.018740data
                              New York    141297 19651127 139.076746
                                              Florida      170312 19552860 114.806121
                                                      Illinois      149995 12882135  85.883763
data.values
                                  [[4.23967000e+05 3.83325210e+07 9.04139261e+01]
                                  [6.95662000e+05 2.64481930e+07 3.80187404e+01]
                                  [1.41297000e+05 1.96511270e+07 1.39076746e+02]
                                  [1.70312000e+05 1.95528600e+07 1.14806121e+02]
                                  [1.49995000e+05 1.28821350e+07 8.58837628e+01]]
data.T
            California     Texas       New York    Florida         Illinois
      area   4.239670e+05 6.956620e+05 1.412970e+05 1.703120e+05 1.499950e+05
     pop   3.833252e+07 2.644819e+07 1.965113e+07 1.955286e+07 1.288214e+07
      density 9.041393e+01 3.801874e+01 1.390767e+02 1.148061e+02 8.588376e+01 15
```

---

## Slide 16: Chọn dữ liệu trong DataFrame

```text
DataFrame như một mảng hai chiều                    area   pop       density
                                             California    423967 38332521  90.413926
                                        Texas       695662 26448193  38.018740
                             New York    141297 19651127 139.076746
                                             Florida      170312 19552860 114.806121
                                                    Illinois      149995 12882135  85.883763
```

```text
data                                                           area     pop
data.iloc[:3, :2]                                              California    423967  38332521
data.loc[:'New York', :'pop']                Texas       695662  26448193
                              New York    141297  19651127
```

---

## Slide 17: Chọn dữ liệu trong DataFrame

```text
Data Selection in DataFrame                             area   pop       density
                                             California    423967 38332521  90.413926Các quy ước đánh chỉ mục bổ sung
                                        Texas       695662 26448193  38.018740
                             New York    141297 19651127 139.076746
data
                                             Florida      170312 19552860 114.806121
                                                    Illinois      149995 12882135  85.883763
```

```text
data['Texas':'Florida']                                                   area    pop   density
data[1:4]                                        Texas  695662 26448193  38.018740
                             New York 141297 19651127 139.076746
                                             Florida  170312 19552860 114.806121
```

```text
data[data.density > 100]
                                                    area    pop   density
                              New York 141297 19651127 139.076746
                                             Florida  170312 19552860 114.806121       17
```

---

## Slide 18: Đánh chỉ mục phân cấp

Đối tượng `MultiIndex` thường được dùng để lưu nhãn trục trong các đối tượng pandas.

---

## Slide 19: Tạo MultiIndex

Có thể tạo `MultiIndex` từ danh sách các mảng, mảng các tuple, tích Descartes của các iterable hoặc một DataFrame.

```python
arrays = [["bar", "bar", "foo", "foo"],
             ["one", "two", "one", "two"],]
tuples = list(zip(*arrays))                                          first second
index = pd.MultiIndex.from_tuples(tuples,
                                                  bar  one    0.555879             names=["first", "second"])
                                               two    1.220156iterables = [["bar", "foo"],["one", "two"]]
index=pd.MultiIndex.from_product(iterables,                                                foo  one    0.585259
             names=["first", "second"])
                                               two    0.808811
```

```python
df = pd.DataFrame([["bar", "one"], ["bar", "two"],              dtype: float64
             ["foo", "one"], ["foo", "two"]],
  columns=["first", "second"])
index=pd.MultiIndex.from_frame(df)
```

```python
s = pd.Series(np.random.randn(4), index=index)
```

---

## Slide 20: Tạo MultiIndex

Chỉ cần truyền danh sách gồm từ hai mảng chỉ mục trở lên vào hàm khởi tạo.

```python
arrays = [["bar", "bar", "foo", "foo"],
          ["one", "two", "one", "two"],]
s = pd.Series(np.random.randn(4), index=arrays)
df = pd.DataFrame(np.random.randn(4, 2), index=arrays)
```

```text
 bar one  1.143852
                                                     0    1
    two  -0.047293                                                     bar  one 0.205028 2.215562
 foo one  -0.250895                               two 0.257963 -0.053902
                                                  foo one 1.929341 -0.481944    two  -1.273642
                                                 two -1.784082 -0.995362
 dtype: float64
```

---

## Slide 21: Tạo MultiIndex

- Khi truyền một dictionary có các tuple phù hợp làm key, Pandas sẽ tự nhận diện và dùng `MultiIndex` theo mặc định.

```text
data = {('California', 2000): 33871648,
```

('California', 2010): 37253956,

('Texas', 2000): 20851820,

('Texas', 2010): 25145561,

```python
       ('New York', 2000): 18976457,
                                                         California    2000  33871648
       ('New York', 2010): 19378102}                      2010  37253956
pop = pd.Series(pop)                            Texas       2000  20851820
                                                          2010  25145561 ●  MultiIndex level names
                                     New York    2000  18976457
pop.index.names = ['state', 'year']                 2010  19378102
                                                       dtype: int64                                                                                                                                    21
```

---

## Slide 22: Đánh chỉ mục cơ bản

```sql
Chọn dữ liệu bằng nhãn “một phần” để xác định một nhóm con trong dữ liệu
df = pd.DataFrame(np.random.randn(4, 3), index=index)
print(df)
print(df.loc["bar"])
```

```python
#df
                                            # df.loc["bar"]          0    1    2
                                                    0       1           2first second
                                                secondbar  one  -0.839371 -0.339005 -0.220530
                                              one  -0.839371 -0.339005 -0.220530    two   0.836290 -0.837688 1.231631
                                            two   0.836290 -0.837688 1.231631foo  one  -0.133312 0.388936 0.417612
    two  -2.010114 -0.399452 -1.548661
```

---

## Slide 23: Đánh chỉ mục nâng cao

# df.loc["bar", "one"] 0 -2.344333 df = pd.DataFrame(np.random.randn(4, 3), 1 0.568462 index=index) 2 1.464509 print(df) Name: (bar, one), dtype: float64 print(df.loc["bar", "one"]) print(df.loc["bar":"foo"]) #df.loc["bar":"foo"] 0 1 2 first second 0 1 2 bar one -2.344333 0.568462 1.464509 first second two -1.388778 -0.882005 -1.572366 bar one -2.344333 0.568462 1.464509 foo one -0.269053 -1.288837 1.399942 two -1.388778 -0.882005 -1.572366 two -0.077181 -0.201282 -1.508854 foo one -0.269053 -1.288837 1.399942 two -0.077181 -0.201282 -1.508854

---

## Slide 24: Đánh chỉ mục nâng cao

```python
  df = pd.DataFrame(np.random.randn(4, 3),
                                                   0    1    2
           index=index)
                                                              first second
   print(df)                                               bar  one  -2.344333 0.568462 1.464509
   print(df.loc[("bar", "one"):("foo", "one")])                                           two  -1.388778 -0.882005 -1.572366
   print(df.loc[("bar", "one"):"foo"])             foo  one  -0.269053 -1.288837 1.399942
                                                   0    1    2
                                                              first second
          0     1    2                                               bar  one  -2.344333 0.568462 1.464509
first second                                           two  -1.388778 -0.882005 -1.572366
bar  one  -2.344333 0.568462 1.464509                                             foo  one  -0.269053 -1.288837 1.399942
   two  -1.388778 -0.882005 -1.572366                                           two  -0.077181 -0.201282 -1.508854
foo  one  -0.269053 -1.288837 1.399942
   two  -0.077181 -0.201282 -1.508854
```

---

## Slide 25: Thao tác trên dữ liệu trong Pandas

Ufunc: bảo toàn chỉ mục; căn chỉnh chỉ mục; phép toán giữa DataFrame và Series.

---

## Slide 26: Ufunc: Bảo toàn chỉ mục

Khi áp dụng một NumPy ufunc lên Series hoặc DataFrame, kết quả vẫn là một đối tượng Pandas và các chỉ mục được bảo toàn:

```python
df = pd.DataFrame([[6,3,7,4], [6,9,2,6],[7,4,3,7]], columns=['A', 'B', 'C', 'D'])
print(df)
print(np.sum(df/ 4))
```

A B C D 0 6 3 7 4 1 6 9 2 6 2 7 4 3 7

A 4.75 B 4.00 C 3.00 D 4.25 dtype: float64

---

## Slide 27: Ufunc: Căn chỉnh chỉ mục

Với phép toán hai ngôi trên hai Series hoặc DataFrame, Pandas sẽ tự căn chỉnh chỉ mục trong quá trình thực hiện phép toán.

Căn chỉnh chỉ mục trong Series: phần tử nào chỉ tồn tại ở một phía sẽ được đánh dấu `NaN` ở phía còn thiếu.

```python
area = pd.Series({'Alaska': 1723337, 'Texas': 695662,'California': 423967}, name='area')
population = pd.Series({'California': 38332521, 'Texas': 26448193,'New York': 19651127},
name='population')
print(population / area)
```

```text
Alaska      NaN
California  90.413926
New York     NaN
Texas     38.018740
dtype: float64
```

---

## Slide 28: Ufunc: Căn chỉnh chỉ mục

Căn chỉnh chỉ mục trong Series: phần tử nào chỉ tồn tại ở một phía sẽ được đánh dấu `NaN` ở phía còn thiếu.

```python
A = pd.Series([2, 4, 6], index=[0, 1, 2])
B = pd.Series([1, 3, 5], index=[1, 2, 3])
print(A + B)
```

0 NaN 1 5.0 2 9.0 3 NaN dtype: float64

---

## Slide 29: Ufunc: Căn chỉnh chỉ mục

Căn chỉnh chỉ mục trong DataFrame: khi thực hiện phép toán giữa các DataFrame, Pandas căn chỉnh cả cột lẫn chỉ mục hàng.

```python
df1 = pd.DataFrame([[6, 3, 7], [6, 9, 2]], columns=['A', 'B', 'C'])
df2 = pd.DataFrame([[1, 2], [3, 4], [5, 6]], columns=['A', 'B'])
print(df1 + df2)
```

A B C 0 7.0 5.0 NaN 1 9.0 13.0 NaN 2 NaN NaN NaN

---

## Slide 30: Ufunc: Căn chỉnh chỉ mục

```python
df1 = pd.DataFrame([[6, 3, 7], [6, 9, 2]], columns=['A', 'B', 'C'])
df2 = pd.DataFrame([[1, 2], [3, 4], [5, 6]], columns=['A', 'B'])
print(df1 + df2)
df1.add(df2, fill_value=0)
```

---

## Slide 31: Ufunc: Phép toán giữa DataFrame và Series

Khi thực hiện phép toán giữa DataFrame và Series, việc căn chỉnh chỉ mục và cột cũng được duy trì tương tự.

```python
df1 = pd.DataFrame([[6, 3, 7], [6, 9, 2]], index=["00","01"],
```

```text
                  columns=['A', 'B', 'C'])
```

```python
print(df1 - df1.iloc[0])
```

```python
print(df1.subtract(df1.loc['00']))
```

---

## Slide 32: Xử lý dữ liệu thiếu

Dữ liệu thiếu trong Pandas; thao tác với giá trị null.

---

## Slide 33: Dữ liệu thiếu trong Pandas

`None`: biểu diễn dữ liệu thiếu theo kiểu Python trong các mảng chứa đối tượng Python.

```python
    vals1 = np.array([1, None, 3, 4])
```

```python
    print(vals1, vals1.dtype)
```

# [1 None 3 4] object

- Thực hiện các phép tổng hợp như `sum()`, `min()`, … sẽ chậm.
- Tổng hợp trên mảng có giá trị `None` có thể gây lỗi.

---

## Slide 34: Dữ liệu thiếu trong Pandas

`NaN`: dữ liệu số bị thiếu.

```python
vals2 = np.array([1, np.nan, 3, 4])
```

```python
print(vals2, vals2.dtype)
```

# [ 1. nan 3. 4.] float64

`NaN` về bản chất là một giá trị dấu phẩy động.

Kết quả của phép toán số học với `NaN` sẽ là `NaN`.

```python
      print(1 + np.nan) # nan
```

```python
     print(vals2.sum(), vals2.min(), vals2.max()) # nan nan nan
```

Một số hàm tổng hợp đặc biệt có thể bỏ qua các giá trị thiếu này.

```python
     print(vals2.sum(), vals2.min(), vals2.max()) # 8.0 1.0 4.0
```

---

## Slide 35: Dữ liệu thiếu trong Pandas

`NaN` và `None` trong Pandas: Pandas tự động chuyển kiểu dữ liệu khi xuất hiện giá trị NA. 0 1.0 1 NaN ser1 = pd.Series([1, np.nan, 2, None]) 2 2.0 print(ser1) 3 NaN dtype: float64

---

## Slide 36: Thao tác với giá trị null

Phát hiện giá trị null: dùng `isnull()` và `notnull()`.

```python
                                                         1  NaN     data = pd.Series([1, np.nan, 'hello', None])
                                                         3  None
     print(data[data.isnull()])                                                                    dtype: object
```

```python
     print(data[data.notnull()])
                                                         0    1
     print(data.dropna())                                                         2   hello
                                                                    dtype: object
```

```text
                                                         0    1
                                                         2   hello
                                                                    dtype: object
```

---

## Slide 37: Thao tác với giá trị null

```python
Loại bỏ giá trị null                               df.dropna()
                                                0  1  2
                                              1 2.0 3.0 5
df = pd.DataFrame([[1, np.nan, 2], [2,
```

```python
3, 5], [np.nan, 4, 6]])                        df.dropna(axis='columns', how='all')
                                                0      1        2print(df.dropna())
                                              0 1.0    NaN     2
print(df.dropna(axis='columns',                                              1 2.0     3.0      5
how='all'))                                 2 NaN    4.0  6
```

```python
print(df.dropna(axis='rows',
                                                        df.dropna(axis='rows', thresh=3)
thresh=3))                                     0      1    2
                                              1 2.0     3.0  5
```

---

## Slide 38: Thao tác với giá trị null

Điền giá trị null.

```python
data = pd.Series([1, np.nan, 2, None, 3],          a  1.0
                                                          b  1.0
                    index=list('abcde'))                                                                  c  2.0
print(data.fillna(0)) # thay NA bằng 0            d  2.0
                                                                  e  3.0
print(data.ffill())                                                                      dtype: float64
print(data.bfill())
                                                                  a  1.0
                                                          b  2.0
                                                                  c  2.0
                                                          d  3.0
                                                                  e  3.0
                                                                      dtype: float64       38
```

---

## Slide 39: Kết hợp các tập dữ liệu

---

## Slide 40: Kết hợp các tập dữ liệu

Nối dữ liệu đơn giản bằng `pd.concat`.

```python
ser1 = pd.Series(['A', 'B', 'C'], index=[1, 2, 3])
```

```python
ser2 = pd.Series(['D', 'E', 'F'], index=[4, 5, 6])
```

```python
print(pd.concat([ser1, ser2]))
```

1 A 2 B 3 C 4 D 5 E 6 F dtype: object

---

## Slide 41: Kết hợp các tập dữ liệu

# df1 A BNối dữ liệu đơn giản bằng pd.concat 1 A1 B1 2 A2 B2df1 = make_df('AB', [1, 2])

```python
df2 = make_df('AB', [3, 4])                                            # df2
print(df1)                        A B
                                            3 A3 B3print(df2)
                                            4 A4 B4
print(pd.concat([df1, df2]))
```

# pd.concat([df1, df2]) A B 1 A1 B1 2 A2 B2 3 A3 B3 41 4 A4 B4

---

## Slide 42: Kết hợp các tập dữ liệu # df1 A B

1 A1 B1 Chỉ mục trùng lặp - pd.concat 2 A2 B2

```python
                                       # df2
df1 = make_df('AB', [1, 2])
                            A B
df2 = make_df('AB', [1, 2])         1 A1 B1
                                       2 A2 B2print(df1)
```

```python
print(df2)                                       # df3
print(pd.concat([df1, df2]))      A B
                                       1 A1 B1
                                       2 A2 B2
                                       1 A1 B1
                                       2 A2 B2
```

---

## Slide 43: Kết hợp các tập dữ liệu # df1

```python
                             A B
Bỏ qua chỉ mục - pd.concat               1 A1 B1
                                        2 A2 B2
df1 = make_df('AB', [1, 2])
```

```python
df2 = make_df('AB', [1, 2])          # df2
                             A Bprint(df1)
                                        1 A1 B1
print(df2)                                        2 A2 B2
print(pd.concat([df1, df2],
                                        # pd.concat([df1, df2], ignore_index=True)
    ignore_index=True))
```

A B 0 A1 B1 1 A2 B2 2 A1 B1 3 A2 B2 43

---

## Slide 44: Kết hợp các tập dữ liệu

```python
                                               # pd.concat([df5, df6])
Nối dữ liệu kết hợp join - pd.concat             A B C D
df5 = make_df('ABC', [1, 2])   # df5           1 A1 B1 C1 NaN
                        A B C      2 A2 B2 C2 NaNdf6 = make_df('BCD', [3, 4])
                                 1 A1 B1 C1    3 NaN B3 C3 D3
print(df5)                                 2 A2 B2 C2    4 NaN B4 C4 D4
print(df6)
                                 # df6           # pd.concat([df5, df6], join='inner')print(pd.concat([df5, df6]))
                          B C D      B C
print(pd.concat([df5, df6],                                 3 B3 C3 D3    1 B1 C1
        join='inner'))          4 B4 C4 D4    2 B2 C2
                                               3 B3 C3
                                               4 B4 C4
```

---

## Slide 45: Kết hợp các tập dữ liệu # df1

```python
                                               employee    group
pd.merge(df1, df2)
                                             0   Bob Accounting
                                             1   Jake Engineering
                                             2   Lisa Engineering
# pd.merge(df1, df2)                                             3   Sue    HR
 employee    group        hire_date
0   Bob     Accounting   2008                                             # df2
1   Jake      Engineering  2012                                               employee hire_date
2   Lisa      Engineering  2004                                             0   Lisa    2004
3   Sue    HR         2014                                             1   Bob    2008
                                             2   Jake    2012
                                             3   Sue    2014
```

---

## Slide 46: Kết hợp các tập dữ liệu # df1

```python
                                                     employee    group
Chỉ định khóa để merge                                                   0   Bob Accounting
                                                   1   Jake Engineering
print(pd.merge(df1, df2, on='employee'))     2   Lisa Engineering
                                                   3   Sue    HR
```

```text
                                                   # df2
  employee    group        hire_date                                                     employee hire_date
 0   Bob     Accounting  2008                                                   0   Lisa    2004
 1   Jake      Engineering  2012                                                   1   Bob    2008
 2   Lisa      Engineering  2004                                                   2   Jake    2012
 3   Sue    HR         2014                                                   3   Sue    2014
```

---

## Slide 47: Kết hợp các tập dữ liệu # df1

```python
                                                     employee    group
Merge hai tập dữ liệu có tên cột khác nhau;
                                                   0   Bob Accounting
                                                   1   Jake Engineering
df4 = pd.merge(df1, df3,                        2   Lisa Engineering
                                                   3   Sue    HR        left_on="employee",
```

```text
        right_on="name")                                                   # df2
df4.drop("name", axis=1)                        name salary
                                                   0 Bob 70000
                                                   1 Jake  80000
      employee    group    name     salary          2 Lisa 120000
  0   Bob      Accounting   Bob     70000          3  Sue 90000
  1   Jake      Engineering   Jake     80000
  2   Lisa      Engineering   Lisa     120000
  3   Sue    HR          Sue     90000
```

---

## Slide 48: Kết hợp các tập dữ liệu # df1a

```python
                                                          group
Merge theo chỉ mục                                employee
                                          Bob    Accountingdf1a = df1.set_index('employee')
                                                    Jake   Engineering
df2a = df2.set_index('employee')                                                      Lisa   Engineering
df3a = pd.merge(df1a, df2a,                  Sue      HR
```

```text
        left_index=True, right_index=True)
                                                   #df2a
                                                              hire_date
                                                employee
         group         hire_date
                                                      Lisa      2004
employee
                                          Bob      2008
Bob    Accounting    2008
                                                    Jake      2012
Jake   Engineering    2012
                                              Sue      2014
Lisa   Engineering    2004
Sue      HR      2014
```

---

## Slide 49: Kết hợp các tập dữ liệu # df1a

```text
                                                          group
join(): merge theo chỉ mục                            employee
                                          Bob    Accounting
df3b=df1a.join(df2a)                             Jake   Engineering
                                                      Lisa   Engineering
                                              Sue      HR
```

```text
                                                   #df2a
                                                              hire_date
          group hire_date                         employee
 employee                                            Lisa      2004
 Bob    Accounting    2008                   Bob      2008
 Jake   Engineering    2012                        Jake      2012
 Lisa   Engineering    2004                      Sue      2014
 Sue      HR    2014
```

---

## Slide 50: Kết hợp các tập dữ liệu

#df6 name foodChỉ định phép toán tập hợp cho join 0 Peter fishInner join: mặc định 1 Paul beans 2 Mary bread df67_inner=pd.merge(df6, df7)

#df7 name drink 0 Mary wine 1 Joseph beer

#df67_inner name food drink 0 Mary bread wine

---

## Slide 51: Kết hợp các tập dữ liệu #df6 name food

```python
                                               0 Peter  fish
Chỉ định phép toán tập hợp cho join
                                               1  Paul beans
                                               2 Mary bread
df67_outer=pd.merge(df6, df7, how='outer')
```

#df7 name drink 0 Mary wine 1 Joseph beer

# df67_outer name food drink 0 Joseph NaN beer 1 Mary bread wine 2 Paul beans NaN 3 Peter fish NaN

---

## Slide 52: Kết hợp các tập dữ liệu #df6 name food

```python
                                               0 Peter  fish
Chỉ định phép toán tập hợp cho join
                                               1  Paul beans
                                               2 Mary bread
df67_left=pd.merge(df6, df7, how='left')
```

#df7 name drink 0 Mary wine 1 Joseph beer

# df67_left name food drink 0 Peter fish NaN 1 Paul beans NaN 2 Mary bread wine

---

## Slide 53: Kết hợp các tập dữ liệu #df6 name food

0 Peter fish Chỉ định phép toán tập hợp cho join 1 Paul beans 2 Mary bread df67_left=pd.merge(df6, df7, how='right') #df7 name drink 0 Mary wine 1 Joseph beer

# df67_right name food drink 0 Mary bread wine 1 Joseph NaN beer

---

## Slide 54: Tổng hợp và phân nhóm dữ liệu

---

## Slide 55: Dữ liệu hành tinh

Tập dữ liệu `planets` từ seaborn.

```python
import seaborn as sns
```

```python
planets = sns.load_dataset('planets')
```

```python
print(planets.shape)
```

```python
print(planets.head())
```

```text
(1035, 6)                 method    number orbital_period  mass distance year
                    0 Radial Velocity    1     269.300       7.10   77.40 2006
                    1 Radial Velocity    1     874.774       2.21   56.95 2008
                    2 Radial Velocity    1     763.000       2.60   19.84 2011
                    3 Radial Velocity    1     326.030       19.40  110.62 2007
```

---

## Slide 56: Tổng hợp đơn giản trong Pandas

Xem các đặc trưng tổng quát của một tập dữ liệu.

```python
print(planets.dropna().describe())
```

```text
      number      orbital_period    mass  distance     year
 count 498.00000   498.000000 498.000000 498.000000  498.000000
 mean   1.73494   835.778671  2.509320  52.068213 2007.377510
 std   1.17572   1469.128259  3.636274  46.596041   4.167284
 min   1.00000    1.328300  0.003600  1.350000 1989.000000
25%   1.00000    38.272250  0.212500  24.497500 2005.000000
50%   1.00000   357.000000  1.245000  39.940000 2009.000000
75%   2.00000   999.600000  2.867500  59.332500 2011.000000
 max   6.00000  17337.500000  25.000000 354.000000 2014.000000
```

---

## Slide 57: Tổng hợp đơn giản trong Pandas

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 58: GroupBy: Chia nhóm, áp dụng, kết hợp

Biểu diễn trực quan của thao tác `groupby`: chia nhóm, áp dụng phép xử lý rồi kết hợp kết quả.

```python
df = pd.DataFrame({
```

'key':['A', 'B', 'C', 'A', 'B', 'C'],

'data': range(6)},

```text
    columns=['key', 'data'])
```

```python
df.groupby('key').sum()
```

---

## Slide 59: GroupBy: Chia nhóm, áp dụng, kết hợp

Đối tượng `GroupBy` hỗ trợ truy cập cột tương tự DataFrame và trả về một đối tượng GroupBy đã được giới hạn theo cột. Ví dụ: `planets.groupby('method')['orbital_period'].median()`.

```text
    method
     Astrometry                   631.180000
     Eclipse Timing Variations       4343.500000
     Imaging                     27500.000000
     Microlensing                 3300.000000
     Orbital Brightness Modulation    0.342887
     Pulsar Timing                 66.541900
     Pulsation Timing Variations    1170.000000
     Radial Velocity               360.200000
      Transit                       5.714932
      Transit Timing Variations      57.011000
```

---

## Slide 60: GroupBy: Chia nhóm, áp dụng, kết hợp

Đối tượng `GroupBy` hỗ trợ truy cập cột tương tự DataFrame và trả về một đối tượng GroupBy đã được điều chỉnh.

planets.groupby('method')['year'].describe()

---

## Slide 61: GroupBy: Chia nhóm, áp dụng, kết hợp

Các thao tác `aggregate`, `filter`, `transform`, `apply`: `aggregate()` có thể nhận tên hàm dạng chuỗi và tính nhiều phép tổng hợp cùng lúc.

```python
print(df.groupby('key').aggregate(['min', 'median', 'max']))
```

```text
   min median max min median max                #df
key                                             key data1 data2
                                             0 A   0   5A   0  1.5 3  3  4.0  5
                                             1 B   1   0
B    1  2.5  4  0  3.5  7
                                             2 C   2   3
C    2  3.5  5  3  6.0  9                                             3 A   3   3
                                             4 B   4   7
                                             5 C   5   9
```

---

## Slide 62: GroupBy: Chia nhóm, áp dụng, kết hợp

Các thao tác `aggregate`, `filter`, `transform`, `apply`: `aggregate()` có thể nhận tên hàm dạng chuỗi và tính nhiều phép tổng hợp cùng lúc.

```python
print(df.groupby('key').aggregate({'data1': 'min', 'data2': 'max'}))
```

```text
                                                   #df
    data1 data2                                   key data1 data2
 key                                          0 A   0   5
A    0   5                                  1 B   1   0
 B    1   7                                  2 C   2   3
 C    2   9                                  3 A   3   3
                                             4 B   4   7
                                             5 C   5   9
```

---

## Slide 63: GroupBy: Chia nhóm, áp dụng, kết hợp

```python
Aggregate, filter, transform, apply                         #df
     Filtering: loại dữ liệu theo điều kiện lọc            key data1 data2
                                                  0 A   0   5
def filter_func(x):                              1 B   1   0
   return x['data2'].std() > 4                  2 C   2   3
                                                  3 A   3   3
                                                  4 B   4   7print(df.groupby('key').std())
                                                  5 C   5   9
print(df.groupby('key').filter(filter_func))
```

```text
    data1   data2                                         key data1 data2
key                                       1 B   1   0
A  2.12132 1.414214                                       2 C   2   3
B  2.12132 4.949747                                       4 B   4   7
C  2.12132 4.242641                                       5 C   5   9                                          63
```

---

## Slide 64: GroupBy: Chia nhóm, áp dụng, kết hợp

Với `transform`, mỗi nhóm được biến đổi nhưng kết quả cuối cùng vẫn có cùng kích thước (shape) với dữ liệu đầu vào.

```python
print(df.groupby('key').transform(lambda x: x - x.mean()))
```

#df data1 data2 key data1 data2 0 -1.5 1.0 0 A 0 5 1 -1.5 -3.5 1 B 1 0 2 -1.5 -3.0 2 C 2 3 3 1.5 -1.0 3 A 3 3 4 1.5 3.5 4 B 4 7 5 1.5 3.0 64 5 C 5 9

---

## Slide 65: pivot() and pivot_table()

---

## Slide 66: pivot()

```text
Dữ liệu thường được lưu ở dạng “stacked” hoặc “record”: mỗi đối tượng tương ứng một hàng.
Một cách biểu diễn khác:                                              # định dạng stacked
     các cột là những biến duy nhất               value variable    date
    Index xác định từng quan sát riêng lẻ        0    0   A  2020-01-03
                                              1    1   A  2020-01-04
                                              2    2   A  2020-01-05
                                              3    3   B  2020-01-03
                                              4    4   B  2020-01-04  # cách biểu diễn khác
                                              5    5   B  2020-01-05   variable A B C D
                                              6    6   C  2020-01-03   date
                                              7    7   C  2020-01-04   2020-01-03 0 3 6  9
                                              8    8   C  2020-01-05   2020-01-04 1 4 7 10
                                              9    9   D  2020-01-03   2020-01-05 2 5 8 11
                                              10  10  D  2020-01-04
                                                11   11  D 2020-01-05                                                                                                                                    66
```

---

## Slide 67: pivot()

```text
data = {
```

"value": range(12),

"variable": ["A"] _ 3 + ["B"] _ 3 + ["C"] _ 3 + ["D"] _ 3,

"date": pd.to_datetime(["2020-01-03", "2020-01-04", "2020-01-05"] \* 4)

}

```python
df = pd.DataFrame(data)
```

```python
pivoted = df.pivot(index="date", columns="variable", values="value")
```

---

## Slide 68: pivot_table()

- `pivot()` chỉ xử lý được các hàng duy nhất được xác định bởi `index` và `columns`.
- Nếu dữ liệu có phần tử trùng lặp, hãy dùng `pivot_table()`.
- `pivot_table()`: thực hiện pivot đồng thời tổng hợp dữ liệu số.

---

## Slide 69: pivot_table()

A B C D E F 0 one aa foo -0.105748 -0.775077 2013-01-01 1 two bb foo 0.930743 1.181313 2013-02-01 2 three aa bar 0.422704 -1.049518 2013-03-01 3 one bb foo -0.223289 -2.514550 2013-01-15 4 two aa foo 0.723952 -0.401466 2013-02-15 5 three bb bar -0.037316 0.545797 2013-03-15

```python
pd.pivot_table(df, values="D", index=["B"], columns=["C"])
```

C bar foo B aa 0.422704 0.309102 bb -0.037316 0.353727

---

## Slide 70: pivot_table()

A B C D E F 0 one aa foo -0.105748 -0.775077 2013-01-01 1 two bb foo 0.930743 1.181313 2013-02-01 2 three aa bar 0.422704 -1.049518 2013-03-01 3 one bb foo -0.223289 -2.514550 2013-01-15 4 two aa foo 0.723952 -0.401466 2013-02-15 5 three bb bar -0.037316 0.545797 2013-03-15

```python
pd.pivot_table(df, values=["D", "E"], index=["B"],
```

```text
             columns=["A", "C"], aggfunc="sum",)
```

```text
    D            E
A    one   three    two    one   three    two
C     foo    bar    foo    foo    bar    foo
B
aa -0.105748 0.422704 0.723952 -0.775077 -1.049518 -0.401466
bb -0.223289 -0.037316 0.930743 -2.514550 0.545797 1.181313
```

---
