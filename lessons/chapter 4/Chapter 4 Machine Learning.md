# Chương 4: Học máy

> Nguồn: `Chapter 4 Machine Learning.pdf`  
> Số trang/slide: 80

---

## Slide 1: Chương 4: Học máy

---

## Slide 2: Các khái niệm cơ bản

---

## Slide 3: Học máy

Trong khoa học dữ liệu, học máy có thể được xem là phương tiện để:

- Xây dựng mô hình nhằm hiểu dữ liệu hiện có.
- Sử dụng các mô hình này để dự đoán dữ liệu chưa từng quan sát.

---

## Slide 4: Các nhóm học máy

- Ở mức cơ bản nhất, học máy có thể được chia thành 4 nhóm chính:
  - Học có giám sát
  - Học không giám sát
  - Học bán giám sát
  - Học tăng cường

---

## Slide 5: Các nhóm học máy

- **Học có giám sát** mô hình hóa mối quan hệ giữa các đặc trưng của dữ liệu và nhãn gắn với dữ liệu. Sau khi học được mô hình, ta có thể dùng mô hình đó để gán nhãn cho dữ liệu mới chưa biết.
  - **Classification:** nhãn là các lớp rời rạc.
  - **Regression:** nhãn là đại lượng liên tục.

---

## Slide 6: Các nhóm học máy

- **Học không giám sát** mô hình hóa cấu trúc của tập dữ liệu mà không cần tham chiếu đến nhãn. Hai tác vụ phổ biến:
  - Thuật toán phân cụm xác định các nhóm dữ liệu khác biệt.
  - Thuật toán giảm chiều tìm cách biểu diễn dữ liệu ngắn gọn hơn.

---

## Slide 7: Các nhóm học máy

- **Học bán giám sát** kết hợp học có giám sát và học không giám sát bằng cách sử dụng cả dữ liệu có nhãn và không có nhãn để xây dựng mô hình.

---

## Slide 8: Học tăng cường

- Agent quan sát trạng thái hiện tại của môi trường.
- Dựa trên policy, agent chọn và thực hiện một hành động.
- Môi trường phản hồi hành động và chuyển sang trạng thái mới.
- Agent nhận reward phản ánh mức độ tốt của trạng thái mới.
- Thông tin reward được dùng để cập nhật policy, khiến agent có xu hướng lặp lại những hành động từng mang lại reward tích cực.

---

## Slide 9: Đánh giá mô hình

- **Holdout set:**
  - Giữ lại một phần dữ liệu, không dùng để train mô hình, sau đó dùng phần này để kiểm tra hiệu năng.
- **Cross-validation:**
  - Khi tập train ban đầu nhỏ, thực hiện nhiều lần fit sao cho từng phần dữ liệu lần lượt được dùng làm tập train và tập validation.

---

## Slide 10: Đánh giá mô hình

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 11: Overfitting và Underfitting

- **Overfitting:** tạo ra mô hình hoạt động tốt trên dữ liệu train nhưng tổng quát hóa kém trên dữ liệu mới.
  - Mô hình có thể quá phức tạp so với lượng dữ liệu.
- Tập dữ liệu nhỏ dễ làm mô hình ghi nhớ dữ liệu huấn luyện.

---

## Slide 12: Overfitting và Underfitting

- **Underfitting:** mô hình hoạt động kém ngay cả trên dữ liệu train. Khi xảy ra trường hợp này, thường cần chọn mô hình có khả năng biểu diễn tốt hơn.

---

## Slide 13: Bias

- **Bias:** sai số giữa giá trị dự đoán trung bình của mô hình và giá trị thực.
- **Bias cao:** mô hình underfit, không nắm bắt được độ phức tạp của dữ liệu.
- **Bias thấp:** mô hình đủ linh hoạt để biểu diễn dữ liệu tốt.

---

## Slide 14: Variance

- **Variance:** đo mức độ dự đoán của mô hình thay đổi nếu train trên các tập dữ liệu khác nhau.
- **Phương sai (variance) cao:** dự đoán dao động mạnh theo tập dữ liệu dùng để huấn luyện.
- **Variance thấp:** dự đoán ổn định giữa các tập train khác nhau.

---

## Slide 15: Chọn mô hình tốt nhất

### Bias và Variance

- **Bias:** sai số do giả định mô hình không phù hợp, thường vì mô hình quá đơn giản.
- **Variance:** sai số do mô hình quá nhạy với dữ liệu train, thường vì mô hình quá phức tạp.

Chọn mô hình tốt nhất là tìm được điểm cân bằng phù hợp giữa bias và variance.

---

## Slide 16: Chọn mô hình tốt nhất

### Bias–Variance Trade-off

- Khi dữ liệu phức tạp, mô hình đường thẳng không mô tả tập dữ liệu tốt.
- Khi đó mô hình bị **underfit** hoặc có **bias cao**.

---

## Slide 17: Chọn mô hình tốt nhất

### Bias–Variance Trade-off

- Mô hình gần như khớp hoàn hảo với dữ liệu train nhưng hoạt động kém hơn trên tập validation.
- Khi đó mô hình bị **overfit** hoặc có **variance cao**.

`R² score` đo mức độ mô hình hoạt động tốt hơn so với dự đoán đơn giản bằng trung bình của biến mục tiêu.

---

## Slide 18: Chọn mô hình tốt nhất trong thực tế

### Grid Search

Scikit-Learn cung cấp công cụ tự động để kiểm định nhiều tổ hợp siêu tham số, ví dụ `GridSearchCV`.

```python
from sklearn import svm, datasets
```

```python
from sklearn.model_selection import GridSearchCV
```

```text
iris = datasets.load_iris()
```

```text
parameters = {'kernel':('linear', 'rbf'), 'C':[1, 10]}
```

```text
svc = svm.SVC()
```

```text
clf = GridSearchCV(svc, parameters)
```

clf.fit(iris.data, iris.target)

sorted(clf.cv*results*.keys())

---

## Slide 19: Feature Engineering

- Đặc trưng phân loại
- Đặc trưng văn bản
- Đặc trưng hình ảnh
- Đặc trưng dẫn xuất

---

## Slide 20: Feature Engineering

- **Feature engineering:** biến thông tin đã có về bài toán thành các giá trị số có thể dùng để xây dựng ma trận đặc trưng.
- Bốn dạng dữ liệu thường cần feature engineering:
  - Dữ liệu phân loại
  - Dữ liệu văn bản
  - Hình ảnh
  - Dữ liệu dẫn xuất

---

## Slide 21: Đặc trưng phân loại

```text
data = [
           {'price': 850000, 'rooms': 4, 'neighborhood': 'Queen Anne'},
           {'price': 700000, 'rooms': 3, 'neighborhood': 'Fremont'},
           {'price': 650000, 'rooms': 3, 'neighborhood': 'Wallingford'},
           {'price': 600000, 'rooms': 2, 'neighborhood': 'Fremont'}]
```

- Ánh xạ category sang số nguyên một cách trực tiếp thường không phù hợp, vì nhiều mô hình giả định đặc trưng số có ý nghĩa đại số. Ví dụ `{'Queen Anne': 1, 'Fremont': 2, 'Wallingford': 3}` vô tình tạo ra thứ tự và khoảng cách không có thật.

---

## Slide 22: Đặc trưng phân loại

```text
data = [
           {'price': 850000, 'rooms': 4, 'neighborhood': 'Queen Anne'},
           {'price': 700000, 'rooms': 3, 'neighborhood': 'Fremont'},
           {'price': 650000, 'rooms': 3, 'neighborhood': 'Wallingford'},
           {'price': 600000, 'rooms': 2, 'neighborhood': 'Fremont'}]
```

- **One-hot encoding:** tạo thêm các cột biểu diễn sự có mặt hoặc không có mặt của từng category bằng giá trị `1` hoặc `0`.

```python
     from sklearn.feature_extraction import DictVectorizer
     vec = DictVectorizer(sparse=False, dtype=int)
      vec.fit_transform(data)
      array([     [   0,    1,      0, 850000, 4],
                    [   1,    0,      0, 700000, 3],
                    [   0,    0,      1, 650000, 3],
                    [   1,    0,      0, 600000, 2]], dtype=int64)
```

---

## Slide 23: Đặc trưng văn bản

- **Word count:** với mỗi đoạn văn bản, đếm số lần xuất hiện của từng từ rồi đưa kết quả vào bảng.
  - Kết quả thường là một ma trận thưa lưu số lần xuất hiện của từng từ.

```python
from sklearn.feature_extraction.text import CountVectorizer
import pandas as pd
sample = ['problem of evil', 'evil queen', 'horizon problem']
vec = CountVectorizer()
X = vec.fit_transform(sample)
pd.DataFrame(X.toarray(), columns=vec.get_feature_names())
```

---

## Slide 24: Đặc trưng văn bản

- **TF–IDF (Term Frequency–Inverse Document Frequency):** gán trọng số cho từ dựa trên tần suất xuất hiện của từ trong tài liệu và mức độ phổ biến của từ trên toàn bộ tập tài liệu.

```python
    from sklearn.feature_extraction.text import TfidfVectorizer vec = TfidfVectorizer()
   X = vec.fit_transform(sample)
     pd.DataFrame(X.toarray(), columns=vec.get_feature_names())
```

---

## Slide 25: Đặc trưng hình ảnh

1. **Đặc trưng mức thấp (hand-crafted):**
   - Trích xuất trực tiếp từ giá trị pixel.
2. **Đặc trưng mức cao (deep learning):**
   - Được mạng neural, ví dụ CNN, tự động học.

---

## Slide 26: Đặc trưng dẫn xuất

Một loại đặc trưng hữu ích khác là đặc trưng được suy ra bằng phép biến đổi toán học từ các đặc trưng đầu vào.

Ví dụ: từ đặc trưng đầu vào `x`, có thể tạo các đặc trưng dẫn xuất đơn giản như `x²`, `x³`.

---

## Slide 27: Học có giám sát

- Phân loại Naive Bayes
- Hồi quy tuyến tính
- Máy vector hỗ trợ (SVM)
- Cây quyết định
- Học tổ hợp (Ensemble Learning)

---

## Slide 28: Phân loại Naive Bayes

Các bộ phân loại Naive Bayes dựa trên định lý Bayes. Ta tìm xác suất của nhãn khi đã quan sát một số đặc trưng: `P(L|features)`.

---

## Slide 29: Phân loại Naive Bayes

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 30: Ví dụ phân tích cảm xúc

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 31: Ví dụ phân tích cảm xúc với Add-1 Smoothing

1. Xác suất tiên nghiệm từ dữ liệu train:
   - `P(-) = 3/5`
   - `P(+) = 2/5`
2. Bỏ từ `with`.
3. Tính likelihood từ dữ liệu train.
4. Tính điểm cho tập test.

---

## Slide 32: Phân loại Naive Bayes

Ưu điểm:

- Train và dự đoán rất nhanh.
- Cho dự đoán xác suất một cách trực tiếp.
- Thường dễ giải thích.
- Có rất ít tham số cần tinh chỉnh, vì vậy phù hợp làm baseline ban đầu cho bài toán phân loại.

---

## Slide 33: Học có giám sát

- Phân loại Naive Bayes
- Hồi quy tuyến tính
- Máy vector hỗ trợ (SVM)
- Cây quyết định
- Học tổ hợp (Ensemble Learning)

---

## Slide 34: Hồi quy tuyến tính

- Hồi quy tuyến tính đơn
- Hồi quy hàm cơ sở (Basis Function Regression)
- Chính quy hóa (Regularization)

---

## Slide 35: Hồi quy tuyến tính đơn

- Đây là dạng hồi quy tuyến tính quen thuộc nhất: khớp một đường thẳng vào dữ liệu.
- Mô hình có dạng `y = βx + α`, trong đó `β` là hệ số góc và `α` là hệ số chặn.
- Mục tiêu: ước lượng `β` và `α`.

---

## Slide 36: Hồi quy tuyến tính đơn

Giả sử đã xác định được `alpha` và `beta`, dự đoán có thể thực hiện bằng:

`predict(alpha, beta, x_i) = beta * x_i + alpha`

Sai số cho từng cặp:

`error(alpha, beta, x_i, y_i) = y_i - predict(alpha, beta, x_i)`

Sau đó cộng bình phương sai số. Nghiệm bình phương tối thiểu chọn `alpha` và `beta` sao cho tổng bình phương sai số nhỏ nhất.

```text
def least_squares_fit(x, y):
      beta = correlation(x, y) * standard_deviation(y) / standard_deviation(x)
      alpha = mean(y) - beta * mean(x)
      return alpha, beta
```

---

## Slide 37: Hồi quy tuyến tính đơn

Đánh giá mức độ mô hình khớp dữ liệu:

```text
def de_mean(xs):
    x_bar = mean(xs)
     return [x - x_bar for x in xs]
```

`R²` càng cao thì mô hình càng giải thích dữ liệu tốt hơn.

---

## Slide 38: Hồi quy tuyến tính đơn

```python
Data for linear regression
rng = np.random.RandomState(1)
x = 10 * rng.rand(50)
y = 2*x-5+rng.randn(50)
plt.scatter(x, y)
```

```python
Scikit-Learn’s LinearRegression estimator is used to fit this data and construct the best-fit
line
from sklearn.linear_model import LinearRegression
model = LinearRegression(fit_intercept=True)
model.fit(x[:, np.newaxis], y)
xfit = np.linspace(0, 10, 1000)
yfit = model.predict(xfit[:, np.newaxis])
plt.scatter(x, y)
plt.plot(xfit, yfit)
```

---

## Slide 39: Hồi quy tuyến tính đơn

- `LinearRegression` có thể xử lý mô hình tuyến tính nhiều chiều dạng:

```text
y = a0 + a1x1 + a2x2 + ⋯
```

- Khi có nhiều biến `x`, bài toán tương tự việc khớp một mặt phẳng trong không gian 3 chiều hoặc một siêu phẳng trong không gian nhiều chiều hơn.

---

## Slide 40: Hồi quy tuyến tính

- Hồi quy tuyến tính đơn
- Hồi quy hàm cơ sở (Basis Function Regression)
- Chính quy hóa (Regularization)

---

## Slide 41: Hồi quy hàm cơ sở

Tăng độ phức tạp của mô hình bằng cách xét các đặc trưng phi tuyến được tạo từ dữ liệu đầu vào.

- Ví dụ: các hàm cơ sở đa thức (polynomial basis functions).

---

## Slide 42: Hồi quy hàm cơ sở

Với polynomial features, các đặc trưng của `X` có thể được biến đổi từ `(X1, X2)` thành `(1, X1, X2, X1², X1X2, X2²)`.

```python
import numpy as np
from sklearn.preprocessing import PolynomialFeatures
X = np.arange(6).reshape(3, 2)
poly = PolynomialFeatures(2)
poly.fit_transform(X)
```

---

## Slide 43: Hồi quy tuyến tính

- Hồi quy tuyến tính đơn
- Hồi quy hàm cơ sở (Basis Function Regression)
- Chính quy hóa (Regularization)

---

## Slide 44: Regularization

Regularization phạt các giá trị tham số mô hình quá lớn.

- **Ridge Regression (L2):** phạt tổng bình phương các hệ số mô hình.
- `α` là tham số điều khiển độ mạnh của penalty.
- **Lasso Regularization (L1):** phạt tổng giá trị tuyệt đối của các hệ số hồi quy.

---

## Slide 45: Học có giám sát

- Phân loại Naive Bayes
- Hồi quy tuyến tính
- Máy vector hỗ trợ (SVM)
- Cây quyết định
- Học tổ hợp (Ensemble Learning)

---

## Slide 46: Support Vector Machine

- Một bộ phân loại tuyến tính cố gắng vẽ một đường thẳng phân tách hai tập dữ liệu để tạo mô hình phân loại.
- Vấn đề: có thể tồn tại nhiều đường phân chia khác nhau đều phân loại hoàn hảo hai lớp.

---

## Slide 47: Support Vector Machine

- Thay vì chỉ vẽ một đường có độ rộng bằng 0 giữa hai lớp, SVM tạo một **margin** xung quanh đường phân chia đến các điểm gần nhất.
- Đường làm cực đại margin được chọn làm mô hình tối ưu.

---

## Slide 48: Support Vector Machine

SVM tìm đường phân chia làm cực đại khoảng cách giữa hai tập điểm. Một số điểm train nằm sát biên margin được gọi là **support vector**.

---

## Slide 49: Support Vector Machine

```python
from sklearn import svm
from sklearn.datasets import make_blobs

# we create 40 separable points
X, y = make_blobs(n_samples=40, centers=2, random_state=6)

# fit the model, don't regularize for illustration purposes
clf = svm.SVC(kernel="linear", C=1000)
clf.fit(X, y)

# get support vectors
print(clf.support_vectors_)

# get indices of support vectors
print(clf.support_)

# get number of support vectors for each class
print(clf.n_support_)
```

---

## Slide 50: Support Vector Machine

### Vượt ra ngoài biên tuyến tính: Kernel Transformation

Xét dữ liệu không thể phân tách tuyến tính. Khi đó không có đường thẳng nào có thể phân chia hoàn toàn các lớp.

---

## Slide 51: Support Vector Machine

### Vượt ra ngoài biên tuyến tính: Kernel Transformation

- Có thể chiếu dữ liệu lên không gian chiều cao hơn để một bộ phân tách tuyến tính trở nên đủ dùng.
- Ví dụ hàm cơ sở xuyên tâm (radial basis function): `r = np.exp(-(X ** 2).sum(1))`.
- Khi thêm chiều này, dữ liệu có thể trở nên phân tách tuyến tính dễ dàng.

---

## Slide 52: Support Vector Machine

```python
from sklearn import svm
from sklearn.datasets import make_circles

# we create 40 separable points
X, y = make_circles(100, factor=.1, noise=.1)

# fit the model, don't regularize for illustration purposes
clf = svm.SVC(kernel="rbf", C=1000)
clf.fit(X, y)
```

---

## Slide 53: Support Vector Machine

### Tinh chỉnh SVM: làm mềm margin

Nếu dữ liệu có mức độ chồng lấp nhất định, cần cho phép một số điểm nằm trong margin thay vì ép phân tách cứng hoàn toàn.

---

## Slide 54: Support Vector Machine

### Tinh chỉnh SVM: làm mềm margin

- SVM có thể “làm mềm” margin, tức cho phép một số điểm đi vào vùng margin nếu điều này giúp mô hình khớp dữ liệu tốt hơn.
- Độ cứng của margin được điều khiển bằng tham số `C`.
  - `C` rất lớn → margin cứng, ít chấp nhận điểm vi phạm.
  - `C` nhỏ hơn → margin mềm hơn và có thể bao phủ một số điểm.

---

## Slide 55: Support Vector Machine

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 56: Support Vector Machine

Ưu điểm:

- Mô hình gọn, tốn ít bộ nhớ.
- Sau khi train, giai đoạn dự đoán rất nhanh.
- Hoạt động tốt với dữ liệu nhiều chiều.
- Kết hợp kernel giúp thích nghi với nhiều dạng dữ liệu.

---

## Slide 57: Support Vector Machine

Nhược điểm:

- Với số lượng mẫu train lớn, chi phí tính toán có thể rất cao.
- Kết quả phụ thuộc mạnh vào việc chọn tham số `C` phù hợp.
- Kết quả không có diễn giải xác suất trực tiếp; có thể ước lượng bằng cross-validation nội bộ nhưng tốn thêm chi phí.

---

## Slide 58: Học có giám sát

- Phân loại Naive Bayes
- Hồi quy tuyến tính
- Máy vector hỗ trợ (SVM)
- Cây quyết định
- Học tổ hợp (Ensemble Learning)

---

## Slide 59: Decision Tree và Random Forest

### Decision Tree

- Decision tree dùng cấu trúc cây để biểu diễn nhiều đường ra quyết định và kết quả tương ứng.
- Khi xây dựng cây, cần quyết định câu hỏi nào được hỏi và theo thứ tự nào.
- Lý tưởng là chọn những câu hỏi mà câu trả lời cung cấp nhiều thông tin cho việc dự đoán.
- Khái niệm “lượng thông tin” này có thể được biểu diễn bằng **entropy**.

---

## Slide 60: Decision Tree và Random Forest

### Thuật toán ID3

1. Chọn thuộc tính `A` tốt nhất cho node tiếp theo dựa trên entropy.
2. Gán `A` làm thuộc tính quyết định của node.
3. Với mỗi giá trị của `A`, tạo một node con mới.
4. Chia các mẫu train vào node lá theo giá trị của `A`.
5. Nếu các mẫu train ở node được phân loại hoàn toàn giống nhau thì dừng; nếu không, tiếp tục lặp trên các node lá mới.

---

## Slide 61: Decision Tree và Random Forest

```python
from sklearn.datasets import load_iris
from sklearn.tree import DecisionTreeClassifier
```

```text
iris = load_iris()
X= iris.data
y = iris.target
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3)
```

```text
clf = DecisionTreeClassifier(random_state=0)
clf = clf.fit(X_train,y_train)
y_pred = clf.predict(X_test)
```

---

## Slide 62: Học có giám sát

- Phân loại Naive Bayes
- Hồi quy tuyến tính
- Máy vector hỗ trợ (SVM)
- Cây quyết định
- Học tổ hợp (Ensemble Learning)

---

## Slide 63: Ensemble Learning

- Ensemble learning kết hợp một tập các mô hình phân loại và tổng hợp dự đoán của chúng để đưa ra kết quả cuối cùng.
- Ba phương pháp phổ biến:
  - Bagging
  - Stacking
  - Boosting

---

## Slide 64: Ensemble Learning - Bagging

- **Dữ liệu:** dùng các mẫu bootstrap.
  - Lấy ngẫu nhiên mẫu từ tập train có hoàn lại.
- **Train:**
  - Sau khi tạo nhiều mẫu dữ liệu, các mô hình được train độc lập.
  - Tùy bài toán, lấy trung bình hoặc bỏ phiếu đa số các dự đoán để tạo kết quả cuối.

---

## Slide 65: Ensemble Learning - Bagging

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 66: Ensemble Learning - Bagging

```python
from sklearn.svm import SVC
from sklearn.ensemble import BaggingClassifier
from sklearn.datasets import make_classification
X, y = make_classification(n_samples=100, n_features=4,
               n_informative=2, n_redundant=0,
               random_state=0, shuffle=False)
clf = BaggingClassifier(estimator=SVC(),
              n_estimators=10, random_state=0).fit(X, y)
clf.predict([[0, 0, 0, 0]])
```

---

## Slide 67: Ensemble Learning - Bagging

- **Random Forest** là phần mở rộng của bagging.
- **Dữ liệu:**
  - Từ tập train, lấy ngẫu nhiên các mẫu có hoàn lại để tạo từng tập train con.
  - Một phần dữ liệu không được chọn trong bootstrap được gọi là **out-of-bag (OOB)** và có thể dùng để đánh giá.
- **Feature bagging:**
  - Tạo ngẫu nhiên các tập con đặc trưng.
- **Train:**
  - Các mô hình được train độc lập trên các mẫu dữ liệu và tập đặc trưng ngẫu nhiên.
  - Với regression: lấy trung bình dự đoán của các cây.
  - Với classification: dùng bỏ phiếu đa số.
  - OOB sample có thể dùng để đánh giá chéo mô hình.

---

## Slide 68: Ensemble Learning - Bagging

```python
from sklearn import datasets
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier

iris = datasets.load_iris()
X= iris.data
y = iris.target

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3) # 70% training and 30% test

clf=RandomForestClassifier(n_estimators=100, max_depth=15, )
clf.fit(X_train,y_train)
y_pred=clf.predict(X_test)
```

---

## Slide 69: Ensemble Learning - Stacking

- Stacking huấn luyện nhiều mô hình cơ sở (base learner) trên cùng một tập dữ liệu nhưng có thể dùng thuật toán khác nhau cho từng mô hình.
- Mỗi base learner tạo dự đoán trên dữ liệu chưa thấy.
- Các dự đoán này được tổng hợp và dùng làm đầu vào để train mô hình cuối, gọi là **meta-model**.

---

## Slide 70: Ensemble Learning - Stacking

```python
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier, StackingClassifier
from sklearn.svm import LinearSVC
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

X, y = load_iris(return_X_y=True)
estimators = [
    ('rf', RandomForestClassifier(n_estimators=10, random_state=42)),
   ('svr', make_pipeline(StandardScaler(),
              LinearSVC(random_state=42)))
]
clf = StackingClassifier(
  estimators=estimators, final_estimator=LogisticRegression()
)
from sklearn.model_selection import train_test_split
X_train, X_test, y_train, y_test = train_test_split(
  X, y, stratify=y, random_state=42
)
clf.fit(X_train, y_train).score(X_test, y_test)
```

---

## Slide 71: Ensemble Learning - Boosting

- **Dữ liệu:**
  - Tập train của mỗi classifier được chọn dựa trên hiệu năng của các classifier trước đó.
  - Các mẫu bị dự đoán sai thường được ưu tiên nhiều hơn các mẫu đã dự đoán đúng.
- **Train:**
  - Các weak learner được train tuần tự.
  - Mỗi learner mới cố gắng cải thiện các trường hợp mà ensemble hiện tại còn dự đoán kém.

---

## Slide 72: Ensemble Learning - Boosting

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 73: Ensemble Learning - Boosting

Hai phương pháp boosting phổ biến:

- **AdaBoost:** khi tạo vòng lặp mới, tăng trọng số cho các mẫu mà learner trước phân loại sai, khiến learner tiếp theo tập trung hơn vào các mẫu khó.
- **Gradient Boosting:** dùng residual error của mô hình trước làm mục tiêu để mô hình tiếp theo tiếp tục sửa sai.

---

## Slide 74: Ensemble Learning - Boosting

```python
from sklearn.ensemble import AdaBoostClassifier
from sklearn.datasets import make_classification
X, y = make_classification(n_samples=1000, n_features=4,
               n_informative=2, n_redundant=0,
               random_state=0, shuffle=False)
clf = AdaBoostClassifier(n_estimators=100, algorithm="SAMME", random_state=0)
clf.fit(X, y)
clf.predict([[0, 0, 0, 0]])
```

---

## Slide 75: Ensemble Learning - Boosting

```python
from sklearn import datasets
from sklearn.model_selection import train_test_split
from sklearn.ensemble import GradientBoostingClassifier

iris = datasets.load_iris()
X= iris.data
y = iris.target

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3)

clf=GradientBoostingClassifier()
clf.fit(X_train,y_train)
y_pred=clf.predict(X_test)
```

---

## Slide 76: Học không giám sát

- Principal Component Analysis
- k-Means Clustering

---

## Slide 77: Principal Component Analysis

PCA là một phương pháp học không giám sát nhanh và linh hoạt để giảm chiều dữ liệu.

Giả sử dữ liệu gồm các tuple hoặc vector được mô tả bởi `n` thuộc tính hay `n` chiều:

- PCA tìm `k` vector trực giao trong không gian `n` chiều có khả năng biểu diễn dữ liệu tốt nhất, với `k ≤ n`.
- PCA “kết hợp” thông tin từ các thuộc tính để tạo một tập biến thay thế nhỏ hơn.

---

## Slide 78: Principal Component Analysis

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

## Slide 79: Phân cụm k-Means

Thuật toán k-means tìm một số cụm được xác định trước trong tập dữ liệu nhiều chiều không có nhãn. Hai giả định chính:

- **Tâm cụm** là trung bình cộng của tất cả điểm thuộc cụm.
- Mỗi điểm gần tâm cụm của chính nó hơn so với các tâm cụm khác.

---

## Slide 80: Phân cụm k-Means

K-means sử dụng quy trình lặp trực quan theo tinh thần expectation–maximization:

1. Khởi tạo một số tâm cụm.
2. Lặp đến khi hội tụ:
   - **E-step:** gán mỗi điểm vào tâm cụm gần nhất.
   - **M-step:** cập nhật tâm cụm thành trung bình của các điểm trong cụm.

Trong điều kiện thông thường, mỗi vòng E-step và M-step sẽ cải thiện ước lượng về cấu trúc cụm.

---
