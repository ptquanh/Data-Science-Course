# Chương 3: Trực quan hóa dữ liệu

> Nguồn: `Chapter 3 Data Visualization.pdf`  
> Số trang/slide: 55

---

## Slide 1: Chương 3: Trực quan hóa dữ liệu

---

## Slide 2: Trực quan hóa dữ liệu

- Trực quan hóa dữ liệu là việc biểu diễn dữ liệu bằng các hình thức đồ họa phổ biến như biểu đồ, đồ thị, infographic và thậm chí cả hoạt ảnh.
- Các cách hiển thị trực quan này giúp truyền đạt những mối quan hệ phức tạp trong dữ liệu và các insight dựa trên dữ liệu theo cách dễ hiểu.

---

## Slide 3: Nội dung chính

- Một số mẹo chung khi dùng Matplotlib
- Biểu đồ đường đơn giản
- Biểu đồ phân tán đơn giản
- Box plot
- Trực quan hóa sai số
- Biểu đồ mật độ và contour
- Histogram, binning và density

---

## Slide 4: Một số mẹo chung khi dùng Matplotlib

---

## Slide 5: Một số mẹo chung khi dùng Matplotlib

- Trực quan hóa dữ liệu là một phần cơ bản trong bộ công cụ của nhà khoa học dữ liệu.
- Matplotlib là một công cụ trực quan hóa trong Python.
- Import Matplotlib:

```python
     import matplotlib.pyplot as plt
```

https://seaborn.pydata.org/

---

## Slide 6: Một số mẹo chung khi dùng Matplotlib

### Có cần `show()` hay không? Cách hiển thị biểu đồ phụ thuộc vào ngữ cảnh

```python
Plotting from a script
# ------- file: myplot.py ------
import matplotlib.pyplot as plt
import numpy as np
x = np.linspace(0, 10, 100)
plt.plot(x, np.sin(x))
plt.plot(x, np.cos(x))
plt.show()
```

---

## Slide 7: Một số mẹo chung khi dùng Matplotlib

### Có cần `show()` hay không? Cách hiển thị biểu đồ phụ thuộc vào ngữ cảnh

```python
Plotting from an IPython notebook
# ------- file: myplot.py ------
%matplotlib inline
import numpy as np
x = np.linspace(0, 10, 100)
fig = plt.figure()
plt.plot(x, np.sin(x), '-')
plt.plot(x, np.cos(x), '--');
```

---

## Slide 8: Biểu đồ đường đơn giản

Biểu đồ đường là lựa chọn phù hợp khi muốn thể hiện xu hướng.

---

## Slide 9: Biểu đồ đường đơn giản

Tạo một biểu đồ đơn giản cho một hàm `y = f(x)`:

```python
import matplotlib.pyplot as plt
import numpy as np
fig = plt.figure()
x = np.linspace(0, 10, 1000)
plt.plot(x, np.sin(x))
plt.show()
```

---

## Slide 10: Biểu đồ đường đơn giản

Điều chỉnh biểu đồ: màu và kiểu đường.

```python
import numpy as np
import matplotlib.pyplot as plt
fig = plt.figure()
x = np.linspace(0, 10, 1000)
plt.plot(x, np.sin(x),
    color="red", linestyle='solid')
plt.plot(x, np.cos(x),
    color="blue", linestyle='dashed')
plt.show()
```

---

## Slide 11: Biểu đồ đường đơn giản

Điều chỉnh biểu đồ: giới hạn các trục.

```python
import numpy as np
import matplotlib.pyplot as plt
fig = plt.figure()
x = np.linspace(0, 10, 1000)
plt.plot(x, np.sin(x),
     color="red", linestyle='solid')
plt.plot(x, np.cos(x),
     color="blue", linestyle='dashed')
plt.xlim(0, 15)
plt.ylim(-1, 1)
plt.show()
```

---

## Slide 12: Biểu đồ đường đơn giản

Gắn nhãn cho biểu đồ.

```python
import numpy as np
import matplotlib.pyplot as plt
fig = plt.figure()
x = np.linspace(0, 10, 1000)
plt.plot(x, np.sin(x), '-g',
     label='sin(x)')
plt.plot(x, np.cos(x), ':b',
     label='cos(x)')
plt.title("A Sine Cosine Curve")
plt.xlabel("x")
plt.ylabel("y")
plt.legend()
plt.show()
```

---

## Slide 13: Biểu đồ cột

Biểu đồ cột là lựa chọn phù hợp khi muốn thể hiện cách một đại lượng thay đổi giữa các nhóm rời rạc.

---

## Slide 14: Biểu đồ cột

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 15: Biểu đồ cột

```python
import matplotlib.pyplot as plt
movies = ["Annie Hall", "Ben-Hur", "Casablanca", "Gandhi", "West Side


Story"]

num_oscars = [5, 11, 3, 8, 10]
plt.bar(movies, num_oscars)
plt.ylabel("# of Academy Awards" )
plt.title("My Favorite Movies" )
plt.show()
```

---

## Slide 16: Biểu đồ cột - tập dữ liệu Iris trong sklearn

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 17: Biểu đồ cột - tập dữ liệu Iris trong sklearn

```python
import matplotlib.pyplot as plt               # Plot bar chart
from sklearn.datasets import                  plt.figure(figsize=(6, 4))
load_iris                                           plt.bar(target_names, counts,
import numpy as np                                           color=['lightcoral',
                                           'lightyellow', 'lightblue'])
# Load Iris dataset
                                           plt.xlabel("Iris Species" )
iris = load_iris()
                                           plt.ylabel("Number of Samples" )
y = iris.target
                                           plt.title("Bar Chart of Iris
target_names = iris.target_names
                                            Species Counts" )
                                            # plt.grid(axis='y', alpha=0.7)# Count samples per species
                                           plt.show()counts = np.bincount(y)
```

---

## Slide 18: Biểu đồ phân tán đơn giản

Scatter plot phù hợp để trực quan hóa mối quan hệ giữa hai biến, đồng thời hỗ trợ phát hiện xu hướng, cụm hoặc outlier.

---

## Slide 19: Scatter Plot

- Trục `x` biểu diễn biến độc lập.
- Trục `y` biểu diễn biến phụ thuộc.
- Mỗi điểm trên biểu đồ tương ứng với một cặp giá trị `(x, y)`.

---

## Slide 20: Scatter Plot với `plt.plot`

```python
import matplotlib.pyplot as plt
import numpy as np
x = np.linspace(0, 10, 30)
y = np.sin(x)
plt.plot(x, y, 'o', color='black')
plt.show()
```

---

## Slide 21: Scatter Plot với `plt.scatter`

```python
import matplotlib.pyplot as plt
import numpy as np
x = np.linspace(0, 10, 30)
y = np.sin(x)
plt.scatter(x, y, marker='o')
plt.show()
```

---

## Slide 22: Scatter Plot với `plt.scatter`

Khám phá 4 chiều của dữ liệu Iris:

- `(x, y)` tương ứng với chiều dài và chiều rộng đài hoa.
- Màu sắc liên quan đến từng loài hoa cụ thể.

```python
import matplotlib.pyplot as plt
                                 Explore 4 dimensions of the Iris data:
from sklearn.datasets import load_iris
iris = load_iris()              ●  the color is related to the particular species of flower.
X = iris.data[:, :2]   # only sepal length and sepal width
y = iris.target
target_names = iris.target_names
                                                    plt.xlabel("Sepal length (cm)" )
                                                    plt.ylabel("Sepal width (cm)" )# Create scatter plot
                                                    plt.title("Scatter Plot of Iris Sepal Length vsplt.figure(figsize=(7, 5))
                                                    Width")for i, target_name in enumerate(target_names ):
                                                    plt.legend()   plt.scatter(
                                                    plt.grid(True)       X[y == i, 0],  # sepal length
                                                    plt.show()       X[y == i, 1],  # sepal width
       label=target_name ,
       alpha=0.7
   )
```

---

## Slide 23: Scatter Plot với `plt.scatter`

Chỉ dùng chiều dài và chiều rộng đài hoa đã đủ để phân tách Setosa hoàn toàn khỏi hai loài còn lại.

Tuy nhiên, Versicolor và Virginica chồng lấp nhiều nên khó phân tách tốt hai loài này nếu chỉ dùng các kích thước của đài hoa.

---

## Slide 24: Scatter Plot với `plt.scatter`

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 25: Box Plot

Box plot thể hiện phân phối của một tập dữ liệu.

---

## Slide 26: Box Plot

Một box plot điển hình gồm các thành phần:

- **Median (Q2):** đường nằm bên trong hộp.
- **Quartile (Q1 & Q3):** hai cạnh của hộp.
- **Interquartile Range (IQR = Q3 − Q1):** chiều cao hoặc chiều rộng của hộp.
- **Whisker:** phần dữ liệu nằm trong phạm vi `1.5 × IQR`.
- **Outlier:** các điểm nằm ngoài whisker.

---

## Slide 27: Slide 27

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 28: Box Plot

```python
import matplotlib.pyplot as plt                   # Replace numeric target with species name
from sklearn.datasets import load_iris            plt.xticks([1, 2, 3], iris.target_names)
import pandas as pd
                                                  plt.xlabel("Iris Species")


# Load Iris dataset into a DataFrame plt.ylabel("Sepal Length (cm)")

iris = load_iris(as_frame=True)                   plt.title("Box Plot of Sepal Length by Iri
df = iris.frame  # pandas DataFrame               Species")
                                                  plt.show()


# Create box plot for Sepal Length by Species

plt.figure(figsize=(7, 5))
df.boxplot(column="sepal length (cm)",
by="target", grid=False)
```

---

## Slide 29: Trực quan hóa sai số

---

## Slide 30: Error Bar

- Error bar thể hiện độ không chắc chắn hoặc độ biến thiên của dữ liệu.
- Thường được dùng để biểu diễn standard deviation, standard error hoặc confidence interval.
- Chúng là các đoạn thẳng đứng hoặc ngang nhỏ kéo dài từ một điểm dữ liệu trên biểu đồ.

---

## Slide 31: Error Bar cơ bản

```python
import matplotlib.pyplot as plt
import numpy as np
x = np.linspace(0, 10, 50)
y = np.sin(x)
errors = np.linspace(0.05, 0.2, 50)
plt.errorbar(x, y, yerr=error, fmt='o',
capsize=5,  ecolor='red')
plt.xlabel("X-axis")
plt.ylabel("Y-axis")
plt.title("Error Visualization")
plt.grid(True, linestyle="--", alpha=0.6)
plt.show()
```

---

## Slide 32: Error Bar cơ bản

Thay vì các error bar riêng lẻ, có thể dùng một vùng tô bóng, ví dụ confidence interval, bao phủ toàn bộ các giá trị `x`.

---

## Slide 33: Error Bar cơ bản

```python
import matplotlib.pyplot as plt                  # Fill between lower and upper
import numpy as np                                (continuous error)
                                                   plt.fill_between(x, y_lower, y_upper,
                                                   color="blue", alpha=0.2,
x = np.linspace(0, 10, 50)
                                                   label="Uncertainty")
y = np.sin(x)
error = np.linspace(0.05, 0.2, 50)
                                                   plt.xlabel("X-axis")
                                                   plt.ylabel("Y-axis")
# Upper and lower bounds
                                                   plt.title("Error Visualization")
y_upper = y + error
                                                   plt.legend()
y_lower = y - error                                                   plt.grid(True, linestyle="--",
                                                   alpha=0.6)


# Plot mean line plt.show()

plt.plot(x, y, label="Prediction",
color="blue")
```

---

## Slide 34: Biểu đồ mật độ và contour

Hiển thị dữ liệu ba chiều trong không gian hai chiều bằng đường contour hoặc các vùng được mã hóa bằng màu.

---

## Slide 35: Density Plot

- Thể hiện mật độ xác suất của dữ liệu trong không gian 2D.
- Vùng càng tối hoặc có cường độ màu càng cao thì điểm dữ liệu càng tập trung.

---

## Slide 36: Density Plot

```python
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.datasets import load_iris

# Load Iris dataset into a DataFrame
iris = load_iris(as_frame=True)
df = iris.frame

# Density plot (2D KDE)
plt.figure(figsize=(7, 5))
sns.kdeplot(
    data=df,
    x="petal length (cm)",
    y="petal width (cm)",
    fill=True,
    cmap="Blues",
    thresh=0.05,
    levels=20,
)
plt.title("2D Density Plot of Iris: Petal Length vs Width")
plt.xlabel("Petal length (cm)")
plt.ylabel("Petal width (cm)")
plt.show()
```

---

## Slide 37: Contour Plot

- Tương tự density plot nhưng dùng các đường contour thay vì vùng màu tô kín.
- Mỗi đường contour nối các điểm có cùng mật độ hoặc cùng giá trị.

```python
                                                 sns.kdeplot(data=df, x="petal length (cm)",
                                                 y="petal width (cm)",
                                                    levels=10, color="blue"  # contour lines
```

)

---

## Slide 38: Histogram, Binning và Density

---

## Slide 39: Histogram

- Histogram chia dữ liệu thành các khoảng, gọi là **bin**, và đếm số quan sát rơi vào từng bin.
- Trục `x`: các khoảng giá trị, tức các bin.
- Trục `y`: số lượng, tần suất hoặc xác suất.

---

## Slide 40: Histogram

```python
import matplotlib.pyplot as plt
from sklearn.datasets import load_iris
iris = load_iris()
X = iris.data[:, 2]  # petal length
plt.hist(X, bins=20, color="skyblue", edgecolor="black")
plt.xlabel("Petal Length (cm)")
plt.ylabel("Frequency")
plt.title("Histogram of Iris Petal Length")
plt.show()
```

---

## Slide 41: Binning

- Binning là quá trình chia dữ liệu liên tục thành các khoảng rời rạc, gọi là các bin.
- Histogram về bản chất là một cách trực quan hóa quá trình binning.
- Số lượng bin ảnh hưởng đến cách nhìn dữ liệu:
  - Quá ít bin → biểu diễn quá đơn giản, mất chi tiết.
  - Quá nhiều bin → biểu đồ nhiễu, khó nhận ra xu hướng.

---

## Slide 42: Density

- Density là phiên bản làm mượt của histogram.
- Thay vì đếm tần suất trong từng bin, density ước lượng một hàm mật độ xác suất liên tục.

---

## Slide 43: Density

```python
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from sklearn.datasets import load_iris
iris = load_iris()
df = pd.DataFrame(iris.data, columns=iris.feature_names)
sns.kdeplot(df["petal length (cm)"], fill=True, color="skyblue")
plt.xlabel("Petal Length (cm)")
plt.ylabel("Density")
plt.title("Density Plot of Iris Petal Length")
plt.show()
```

---

## Slide 44: Nhiều subplot

---

## Slide 45: Nhiều subplot

- Hữu ích khi cần so sánh nhiều góc nhìn khác nhau của dữ liệu cạnh nhau.
- `plt.subplot()` tạo một subplot riêng trong một lưới.

```python
import numpy as np
import matplotlib.pyplot as plt


for i in range(1, 7):

   plt.subplot(2, 3, i)
   plt.text(0.5, 0.5, str((2, 3, i)),
    fontsize=18, ha='center')
plt.show()
```

---

## Slide 46: Nhiều subplot

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 47: Nhiều subplot

```python
import matplotlib.pyplot as plt
from sklearn.datasets import load_iris            # Loop through features and draw


histogram

# Load Iris dataset for i, feature in enumerate(features):

iris = load_iris(as_frame=True)                       print(i)
df = iris.frame                                       axes[i].hist(df[feature], bins=20,
features = df.columns[:4]  # 4 features           color="skyblue", edgecolor="black")
print(features)                                       axes[i].set_title(feature)


axes[i].set_xlabel("Value")

# Create a 2x2 grid of subplots axes[i].set_ylabel("Frequency")

fig, axes = plt.subplots(2, 2,

figsize=(10, 8))                                   plt.tight_layout()
axes = axes.ravel()  # flatten 2D array           plt.show()
```

of axes to 1D for easy iteration

---

## Slide 48: Văn bản và chú thích

---

## Slide 49: Văn bản và chú thích

- `plt.text(x, y, "label")` → ghi văn bản trực tiếp tại tọa độ `(x, y)`.
- `plt.annotate("text", xy=(..), xytext=(..), arrowprops=...)` → thêm văn bản kèm mũi tên trỏ tới một điểm dữ liệu được chọn.

---

## Slide 50: Văn bản và chú thích

```python
import matplotlib.pyplot as plt                                         # Add simple text near a point
                                         plt.text(3, 6, "This is (3,6)", fontsize=10,
# Sample data                           color="red")
x = [1, 2, 3, 4, 5]
y = [2, 4, 6, 8, 10]                    # Add annotation with an arrow pointing to the
                                         highest point
                                         plt.annotate("Highest Point",plt.figure(figsize=(7,5))
                                                     xy=(1, 2), xycoords="data",     #plt.scatter(x, y, color="blue")
                                         arrow points to this point
                                                     xytext=(2, 2.5), textcoords="data",
# Add title and axis labels
                                         # text placed here
plt.title("Text and Annotation in
                                                     arrowprops=dict(arrowstyle="->",
Pyplot")
                                         color="green"),
plt.xlabel("X values")                                                     fontsize=10, color="green")
plt.ylabel("Y values")
                                         plt.show()
```

---

## Slide 51: Slide 51

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 52: Vẽ biểu đồ ba chiều

---

## Slide 53: Vẽ biểu đồ ba chiều

Điểm và đường trong không gian ba chiều.

```python
import numpy as np
import matplotlib.pyplot as plt
fig = plt.figure()
ax = plt.axes(projection='3d')
zline = np.linspace(0, 15, 1000)
xline = np.sin(zline)
yline = np.cos(zline)


ax.plot3D(xline, yline, zline, 'gray')

xdata = np.sin(zline) + 0.1 * np.random.randn(1000)
ydata = np.cos(zline) + 0.1 * np.random.randn(1000)


ax.scatter3D(xdata, ydata, zline, c=zline)

plt.show()
```

---

## Slide 54: Vẽ biểu đồ ba chiều

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 55: Vẽ biểu đồ ba chiều

```python
                                              # Plot each species in different colors
from sklearn.datasets import load_iris
                                              colors = ['red', 'green', 'blue']
import matplotlib.pyplot as plt
                                              for target, color in zip(range(3), colors):


ax.scatter3D( X[y==target, 2], # Petal length # Load iris dataset X[y==target, 3], # Petal width

iris = load_iris()                                        X[y==target, 0],  # Sepal length
X = iris.data                                              label=target_names [target], c=color)
y = iris.target
                                              # Axis labelstarget_names = iris.target_names
                                              ax.set_xlabel("Petal length (cm)" )
                                              ax.set_ylabel("Petal width (cm)" )
# Create 3D scatter plot
                                              ax.set_zlabel( "Sepal length (cm)" )
fig = plt.figure(figsize=(8,6))
                                             ax.set_title("3D Scatter Plot of Iris Dataset (Petal +
ax = plt.axes(projection='3d')
                                             Sepal)")
                                             ax.legend()
                                             plt.show()
```

---
