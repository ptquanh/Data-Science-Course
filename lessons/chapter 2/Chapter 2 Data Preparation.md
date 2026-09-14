# Chương 2: Chuẩn bị dữ liệu

> Nguồn: `Chapter 2 Data Preparation.pdf`  
> Số trang/slide: 54

---

## Slide 1: Chương 2: Chuẩn bị dữ liệu

---

## Slide 2: Nội dung chính

1. Thu thập dữ liệu
2. Làm sạch dữ liệu
3. Chuẩn hóa dữ liệu
4. Giảm dữ liệu

---

## Slide 3: Thu thập dữ liệu

Đưa dữ liệu vào Python và chuyển chúng về đúng định dạng cần thiết.

---

## Slide 4: Thu thập dữ liệu

- Thu thập dữ liệu là quá trình tập hợp tất cả dữ liệu cần thiết từ các nguồn phù hợp.
- Dữ liệu tồn tại ở nhiều nguồn và nhiều định dạng rất khác nhau như hình ảnh, văn bản, video, âm thanh, dữ liệu mạng xã hội, website và các nguồn dữ liệu khác.

---

## Slide 5: Thu thập dữ liệu

Có hai phương pháp thu thập dữ liệu chính:

- **Thu thập dữ liệu sơ cấp:** dữ liệu do nhà nghiên cứu trực tiếp thu thập cho một mục đích cụ thể.
  - Khảo sát & bảng câu hỏi
  - Phỏng vấn
  - Thí nghiệm
  - Quan sát trực tiếp
- **Thu thập dữ liệu thứ cấp:** dữ liệu do người hoặc tổ chức khác thu thập.
  - Báo cáo của cơ quan nhà nước
  - Cơ sở dữ liệu trực tuyến
  - Bài báo & tạp chí nghiên cứu
  - Hồ sơ doanh nghiệp
  - Phân tích mạng xã hội

---

## Slide 6: Web crawler

Web crawler còn được gọi là spider hoặc robot. Tài nguyên trên Web được phân tán trên rất nhiều website ở khắp nơi trên thế giới.

---

## Slide 7: Web crawler

- Hai loại dữ liệu chính trên Web thường được các thuật toán khai phá sử dụng:
  1. **Thông tin nội dung Web:** các tài liệu Web và liên kết do người dùng tạo.
     - **Dữ liệu tài liệu:** trích xuất trực tiếp từ trang Web như văn bản, hình ảnh, đa phương tiện.
     - **Dữ liệu liên kết:** có thể xem Web như một đồ thị lớn, trong đó:
       - Node = trang Web
       - Edge = hyperlink nối các trang
  2. **Dữ liệu sử dụng Web:** các mẫu hành vi của người dùng được ghi lại thông qua ứng dụng Web.
     - Giao dịch Web, đánh giá và phản hồi của người dùng như mua hàng, thích, review.
     - Web log: hành vi duyệt Web được lưu trong log máy chủ, gồm lượt truy cập, click và đường đi điều hướng.

---

## Slide 8: Ứng dụng của Web crawler

Ứng dụng trên Web có thể tập trung vào nội dung hoặc hành vi sử dụng:

- **Ứng dụng tập trung vào nội dung:** tìm kiếm, phân cụm và phân loại.
  - Ứng dụng khai phá dữ liệu
  - Web crawling và khám phá tài nguyên
  - Web search
  - Khai phá liên kết Web
- **Ứng dụng tập trung vào hành vi sử dụng:** khai phá hoạt động của người dùng để suy luận.
  - Hệ gợi ý
  - Phân tích Web log

---

## Slide 9: Thuật toán crawler cơ bản

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 10: Web Scraping

- Web Scraping là quá trình tự động trích xuất dữ liệu từ website.

---

## Slide 11: Web Scraping

- Để lấy dữ liệu từ HTML, có thể dùng thư viện `BeautifulSoup`. Thư viện này xây dựng cây từ các phần tử trên trang Web và cung cấp giao diện đơn giản để truy cập chúng.

---

## Slide 12: Bài tập

Thu thập dữ liệu tuyển sinh từ `https://ptithcm.edu.vn/`:

- Năm 2025
- Các năm khác

---

## Slide 13: Sử dụng API

- Nhiều website và dịch vụ Web cung cấp **Application Programming Interface (API)**, cho phép yêu cầu dữ liệu trực tiếp ở định dạng có cấu trúc.
- Nếu cần dữ liệu từ một website cụ thể, hãy tìm mục dành cho developer hoặc API trên website đó và tìm kiếm thư viện Python phù hợp, ví dụ theo mẫu `python __ api`.

Bài tập: Lấy dữ liệu bằng Twitter API.

---

## Slide 14: Làm sạch dữ liệu

Làm sạch dữ liệu rất quan trọng vì quá trình thu thập dữ liệu thường phát sinh lỗi. Có nhiều nguyên nhân dẫn đến giá trị thiếu hoặc dữ liệu sai trong quá trình thu thập.

---

## Slide 15: Các khía cạnh quan trọng của làm sạch dữ liệu

- **Xử lý giá trị thiếu:**
  - Nhiều giá trị trong dữ liệu có thể không được biết hoặc bị thiếu.
  - Quá trình ước lượng các giá trị thiếu còn được gọi là **imputation**.
- **Xử lý giá trị sai:**
  - Khi thông tin đến từ nhiều nguồn, dữ liệu có thể không nhất quán.
  - Loại bỏ mâu thuẫn là một phần của quá trình phân tích.
  - Các điểm dữ liệu không phù hợp với phân phối của phần dữ liệu còn lại thường được xem là nhiễu hoặc outlier.

---

## Slide 16: Xử lý giá trị thiếu

1. Phương pháp xóa
2. Phương pháp điền một lần
3. Phương pháp điền nhiều lần
4. Phương pháp dựa trên mô hình / phương pháp nâng cao

---

## Slide 17: Xử lý giá trị thiếu

### 1. Phương pháp xóa

- **Listwise Deletion:** xóa các dòng có giá trị thiếu.
- **Pairwise Deletion:** sử dụng các cặp dữ liệu hiện có; thường dùng trong phân tích tương quan.

|  ID | Math | Science | English |
| --: | ---: | ------: | ------: |
|   1 |   80 |      70 |      90 |
|   2 |   90 |     NaN |      85 |
|   3 |  NaN |      85 |      88 |
|   4 |   75 |      80 |     NaN |

---

## Slide 18: Xử lý giá trị thiếu

### 2. Phương pháp điền một lần

- Điền bằng trung bình / trung vị / mốt (Mean / Median / Mode)
- Hot Deck Imputation: dùng giá trị từ một bản ghi tương tự.
- Cold Deck Imputation: dùng giá trị tham chiếu bên ngoài.
- Regression Imputation: dự đoán giá trị thiếu bằng hồi quy.
- Last Observation Carried Forward (LOCF): dùng cho chuỗi thời gian.

---

## Slide 19: Xử lý giá trị thiếu

### 2. Phương pháp điền một lần — trung bình / trung vị / mốt

Ví dụ: tập điểm sinh viên `[85, 90, NaN, 88, 92]`.

- Trung bình = `(85 + 90 + 88 + 92) / 4 = 88.75`
- Có thể thay `NaN` bằng `88.75` nếu dùng giá trị trung bình.
- Nếu dùng median, thay bằng `89`.
- Nếu là biến phân loại, ví dụ `[red, blue, NaN, red]`, có thể thay bằng mode = `red`.

---

## Slide 20: Xử lý giá trị thiếu

### 2. Phương pháp điền một lần — Hot Deck Imputation

Ví dụ:

| Name | Gender | Age |
| ---- | ------ | --: |
| Anna | Female |  25 |
| Bob  | Male   |  30 |
| Emma | Female | NaN |

Emma là nữ → chọn một bản ghi tương tự là Anna → điền `Age = 25`.

---

## Slide 21: Xử lý giá trị thiếu

### 2. Phương pháp điền một lần — Cold Deck Imputation

Ví dụ: dữ liệu bị thiếu mức lương. Thay vì tính từ chính tập dữ liệu, có thể dùng mức lương trung bình chính thức từ một báo cáo của cơ quan nhà nước để điền các giá trị thiếu.

---

## Slide 22: Xử lý giá trị thiếu

### 2. Phương pháp điền một lần — Regression Imputation

Ví dụ: tập dữ liệu gồm chiều cao và cân nặng:

| Height (cm) | Weight (kg) |
| ----------: | ----------: |
|         170 |          65 |
|         180 |          75 |
|         175 |         NaN |

Xây dựng mô hình hồi quy:

`Weight ≈ a * Height + b`

Dự đoán cân nặng cho chiều cao 175 cm: khoảng 70 kg.

---

## Slide 23: Xử lý giá trị thiếu

### 2. Phương pháp điền một lần — Last Observation Carried Forward (LOCF)

Ý tưởng: thường dùng trong chuỗi thời gian, lấy giá trị gần nhất trước đó để điền vào vị trí thiếu.

Ví dụ:

`[100, 102, NaN, NaN, 105] → [100, 102, 102, 102, 105]`

---

## Slide 24: Xử lý giá trị thiếu

### 3. Phương pháp điền nhiều lần

- **MICE (Multiple Imputation by Chained Equations):** lặp nhiều lần việc điền dữ liệu thiếu cho từng biến bằng các mô hình hồi quy dựa trên các biến còn lại.
- **Bayesian Multiple Imputation**.

|  ID | Math | Science | English |
| --: | ---: | ------: | ------: |
|   1 |   80 |      70 |      90 |
|   2 |   90 |     NaN |      85 |
|   3 |  NaN |      85 |      88 |
|   4 |   75 |      80 |     NaN |

---

## Slide 25: Xử lý giá trị thiếu

### 4. Phương pháp dựa trên mô hình / nâng cao

- **Maximum Likelihood với thuật toán Expectation–Maximization:**
  - Bước 1: xác định likelihood của dữ liệu quan sát được khi có một số giá trị thiếu.
  - Bước 2: lặp cho đến khi hội tụ.
  - **E-step:** ước lượng giá trị thiếu dựa trên các tham số hiện tại.
  - **M-step:** cập nhật tham số dựa trên likelihood của dữ liệu đã được hoàn thiện.
- **Mô hình Machine Learning:**
  - k-Nearest Neighbors
  - Random Forest
  - …

---

## Slide 26: Ví dụ

```python
import pandas as pd
df = pd.read_csv('titanic.csv')
df.info() # check the data information using
df.duplicated() # check the duplicate rows
# Categorical columns
cat_col = [col for col in df.columns if df[col].dtype == 'object']
# Numerical columns
num_col = [col for col in df.columns if df[col].dtype != 'object']
# Check the total number of Unique Values in the Categorical Columns
df[cat_col].nunique()
```

---

## Slide 27: Ví dụ

```python
# Dropping Observations with missing values
df.dropna(subset=[...], axis=0, inplace=True)
```

```python
# Imputing the missing values from past observations
df.fillna(...)
```

Để kiểm tra outlier, thường dùng box plot vì biểu đồ này thể hiện median, quartile và các outlier tiềm năng của một biến.

```python
import matplotlib.pyplot as plt
plt.boxplot(df3['Age'], vert=False)
plt.ylabel('Variable')
plt.xlabel('Age')
plt.title('Box Plot')
plt.show()
```

Code tham khảo: `data_clean.py`

---

## Slide 28: Xử lý giá trị sai

Một số phương pháp chính để xử lý các giá trị sai hoặc không nhất quán:

- Phát hiện sự không nhất quán trong dữ liệu
- Sử dụng kiến thức miền
- Cách tiếp cận tập trung vào dữ liệu

---

## Slide 29: Xử lý giá trị sai

- **Phát hiện sự không nhất quán:** tìm các giá trị vi phạm quy tắc logic, thống kê hoặc định dạng.
  - Kiểm tra miền giá trị: ví dụ `Age = 1500` là vô lý.
  - Kiểm tra định dạng: ví dụ số điện thoại chứa chữ cái.
  - Kiểm tra chéo giữa các trường: ví dụ `EndDate < StartDate` là không nhất quán.
  - Phát hiện thống kê: dùng các phương pháp phát hiện outlier, ví dụ chiều cao = 5 m.

---

## Slide 30: Xử lý giá trị sai

- **Kiến thức miền:** sử dụng hiểu biết chuyên ngành để phát hiện và sửa các giá trị đáng ngờ.
  - Áp dụng các quy tắc xuất phát từ bối cảnh thực tế.
  - Tham khảo chuyên gia để quyết định cách xử lý outlier hoặc dữ liệu không nhất quán.

---

## Slide 31: Xử lý giá trị sai

- **Cách tiếp cận tập trung vào dữ liệu:** tập trung nâng cao chất lượng bản thân dữ liệu.
  - Xây dựng pipeline làm sạch để phát hiện và sửa lỗi có hệ thống.
  - Deduplication: loại bỏ các bản ghi trùng lặp.
  - Standardization: đảm bảo đơn vị nhất quán, ví dụ kg và lbs, USD và EUR.
  - Kiểm tra tính nhất quán giữa các hệ thống.

---

## Slide 32: Chuẩn hóa dữ liệu

---

## Slide 33: Chuẩn hóa dữ liệu

- Normalization là quá trình biến đổi giá trị của các đặc trưng về một miền xác định.
- Hai phương pháp phổ biến:
  - Min-Max normalization
  - Standardization hay Z-Score normalization

---

## Slide 34: Min-Max normalization

Cho `A` là một thuộc tính số có `n` giá trị quan sát `v1, v2, ..., vn`. Min-Max normalization thực hiện một phép biến đổi tuyến tính trên dữ liệu gốc.

- Giả sử `minA` và `maxA` là giá trị nhỏ nhất và lớn nhất của thuộc tính `A`.
- Min-Max normalization ánh xạ một giá trị `vi` của `A` sang `v'i` trong khoảng `[new_minA, new_maxA]` theo công thức trong slide gốc.

---

## Slide 35: Min-Max normalization

Ví dụ: giả sử thuộc tính `income` nằm trong khoảng `$12,000` đến `$98,000`. Khi dùng Min-Max normalization, giá trị `$73,600` được biến đổi thành `0.716` trong khoảng `[0.0, 1.0]`.

---

## Slide 36: Min-Max normalization

```python
from sklearn.preprocessing import MinMaxScaler
data = [[-1, 2], [-0.5, 6], [0, 10], [1, 18]]
scaler = MinMaxScaler()
print(scaler.fit(data))
print(scaler.data_max_)
print(scaler.transform(data))
print(scaler.transform([[2, 2]]))
```

---

## Slide 37: Z-Score normalization

Cho `A` là một thuộc tính số có `n` giá trị quan sát `v1, v2, ..., vn`.

- Trong chuẩn hóa Z-Score hay chuẩn hóa trung bình bằng 0 (zero-mean normalization), các giá trị của thuộc tính `A` được chuẩn hóa dựa trên trung bình và độ lệch chuẩn của `A`.
- Một giá trị `vi` của `A` được chuẩn hóa thành `v'i` theo công thức trong slide gốc.
- Z-Score hữu ích khi giá trị nhỏ nhất/lớn nhất thực sự của `A` chưa biết, hoặc khi outlier làm chi phối Min-Max normalization.

---

## Slide 38: Z-Score normalization

Ví dụ: giả sử trung bình và độ lệch chuẩn của thuộc tính `income` lần lượt là `$54,000` và `$16,000`. Với chuẩn hóa Z-Score, giá trị `$73,600` được biến đổi thành `1.225`.

---

## Slide 39: Z-Score normalization

```python
from sklearn.preprocessing import StandardScaler
data = [[0, 0], [1, 1], [3, 2], [3, 3]]
scaler = StandardScaler()
print(scaler.fit(data))
print(scaler.mean_)
print(scaler.transform(data))
print(scaler.transform([[2, 2]]))
```

---

## Slide 40: Giảm dữ liệu

---

## Slide 41: Giảm dữ liệu

- Giảm dữ liệu là kỹ thuật giảm kích thước tập dữ liệu trong khi vẫn cố gắng giữ lại thông tin quan trọng nhất.
- Kỹ thuật này đặc biệt hữu ích khi tập dữ liệu rất lớn hoặc có số chiều lớn và ta muốn tìm một tập con nhỏ hơn nhưng vẫn giữ phần lớn độ biến thiên của dữ liệu.
- Ba nhóm chiến lược chính:
  - **Numerosity reduction:** thay khối lượng dữ liệu gốc bằng dạng biểu diễn nhỏ hơn.
  - **Sampling**.
  - **Dimensionality reduction:** giảm số lượng biến ngẫu nhiên hoặc thuộc tính được xét.
    - Feature subset selection
    - Wavelet transforms
    - Principal Components Analysis
    - Nén dữ liệu (Data compression)

---

## Slide 42: Giảm dữ liệu

### Numerosity reduction — Sampling

Giả sử tập dữ liệu lớn `D` có `N` bộ (tuple). Một số cách lấy mẫu phổ biến để giảm dữ liệu:

- **Lấy mẫu ngẫu nhiên đơn không hoàn lại (SRSWOR)** kích thước `s`: chọn `s` trong `N` tuple của `D`, với `s < N`.
- **Lấy mẫu ngẫu nhiên đơn có hoàn lại (SRSWR)** kích thước `s`: tương tự SRSWOR, nhưng sau khi một tuple được chọn thì được đưa trở lại `D`, do đó có thể được chọn lại.

---

## Slide 43: Giảm dữ liệu

- Sampling

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 44: Giảm dữ liệu

### Numerosity reduction — Sampling

Giả sử tập dữ liệu `D` có `N` bộ (tuple):

- **Cluster sample:** nếu các tuple trong `D` được chia thành `M` cụm rời nhau hoàn toàn, có thể lấy SRS gồm `s` cụm, với `s < M`.

---

## Slide 45: Giảm dữ liệu

- Numerosity reduction: Sampling

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 46: Giảm dữ liệu

### Numerosity reduction — Sampling

Lấy mẫu (sampling) là chọn một tập con của dữ liệu để làm việc thay vì dùng toàn bộ tập dữ liệu.

- **Stratified sample:** nếu `D` được chia thành các phần rời nhau gọi là **strata**, mẫu phân tầng của `D` được tạo bằng cách lấy một SRS trong từng stratum.
- Ví dụ: với dữ liệu khách hàng, có thể tạo một stratum cho mỗi nhóm tuổi khách hàng.

---

## Slide 47: Giảm dữ liệu

- Numerosity reduction: Sampling

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 48: Giảm dữ liệu

### Dimensionality reduction

Giảm số lượng biến ngẫu nhiên hoặc thuộc tính đang được xem xét.

- **Lựa chọn tập con đặc trưng (feature subset selection):** giảm kích thước tập dữ liệu bằng cách loại các thuộc tính không liên quan hoặc dư thừa. Có thể sử dụng các phương pháp tham lam (heuristic) để chọn tập con thuộc tính.

1. **Stepwise forward selection:**
   - Bắt đầu với một tập thuộc tính rỗng.
   - Xác định thuộc tính tốt nhất trong tập ban đầu và thêm vào tập rút gọn.
2. **Stepwise backward elimination:**
   - Bắt đầu với toàn bộ tập thuộc tính.
   - Ở mỗi bước, loại thuộc tính kém nhất còn lại trong tập.

---

## Slide 49: Giảm dữ liệu

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 50: Giảm dữ liệu

### Dimensionality reduction — Feature subset selection

3. **Kết hợp forward selection và backward elimination:**
   - Hai phương pháp có thể kết hợp để ở mỗi bước vừa chọn thuộc tính tốt nhất vừa loại thuộc tính kém nhất trong các thuộc tính còn lại.

---

## Slide 51: Giảm dữ liệu

### Dimensionality reduction — Feature subset selection

4. Xây dựng một cây từ dữ liệu đã cho. Tất cả thuộc tính không xuất hiện trong cây được xem là không liên quan. Tập các thuộc tính xuất hiện trong cây tạo thành tập thuộc tính rút gọn.

---

## Slide 52: Giảm dữ liệu

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 53: Giảm dữ liệu

### Dimensionality reduction — Principal Components Analysis (PCA)

Giả sử dữ liệu cần giảm gồm các tuple hoặc vector dữ liệu được mô tả bởi `n` thuộc tính hay `n` chiều.

- PCA tìm `k` vector trực giao trong không gian `n` chiều có khả năng biểu diễn dữ liệu tốt nhất, với `k ≤ n`.
- Thuật toán:
  - Chuẩn hóa dữ liệu, đặc biệt quan trọng khi các biến có thang đo khác nhau.
  - Tính ma trận hiệp phương sai hoặc ma trận tương quan.
  - Tìm eigenvalue và eigenvector:
    - Eigenvector = hướng của các principal component.
    - Eigenvalue = lượng phương sai được giải thích bởi mỗi component.
  - Sắp xếp các component theo eigenvalue giảm dần.
- Chọn `k` thành phần (component) đầu để tạo tập dữ liệu rút gọn.

---

## Slide 54: Giảm dữ liệu

```python
from sklearn import datasets, decomposition
```

```text
iris = datasets.load_iris()
X = iris.data
```

```text
pca = decomposition.PCA(n_components=3)
pca.fit(X)
X = pca.transform(X)
```

---
