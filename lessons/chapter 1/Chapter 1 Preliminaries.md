# Chương 1: Kiến thức nền tảng

> Nguồn: `Chapter 1 Preliminaries.pdf`  
> Số trang/slide: 44

---

## Slide 1: Chương 1: Kiến thức nền tảng

---

## Slide 2: Nội dung chính

1. Giới thiệu
2. Ôn tập Đại số tuyến tính
3. Xác suất
4. Thống kê

---

## Slide 3: Giới thiệu

- Khoa học dữ liệu là một lĩnh vực liên ngành sử dụng các phương pháp khoa học, quy trình, thuật toán và hệ thống để trích xuất tri thức và thông tin hữu ích từ dữ liệu có cấu trúc và phi cấu trúc.
- Ngành Khoa học dữ liệu dựa trên ba nguồn kiến thức chính:
  - Toán học & Thống kê
  - Khoa học máy tính & Công nghệ thông tin
  - Kiến thức chuyên ngành

---

## Slide 4: Giới thiệu

- Nhà khoa học dữ liệu là người trích xuất những hiểu biết hữu ích từ dữ liệu lộn xộn.

---

## Slide 5: Ôn tập Đại số tuyến tính

Đại số tuyến tính là nhánh của toán học nghiên cứu các không gian vector.

---

## Slide 6: Vector

Một dãy có thứ tự `(a1, a2, ..., an)` gồm các số được gọi là một bộ n phần tử có thứ tự, hay một vector.

Phép cộng vector

---

## Slide 7: Vector

Phép nhân vector với một số vô hướng

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 8: Ma trận

- Ma trận là một tập hợp hai chiều gồm các số.
- Có thể biểu diễn ma trận bằng danh sách các danh sách, trong đó mỗi danh sách con có cùng kích thước và biểu diễn một hàng của ma trận.

---

## Slide 9: Ma trận

Phép cộng ma trận

- Nếu `A` và `B` là hai ma trận có cùng kích thước, tổng `A + B` là ma trận được tạo bằng cách cộng các phần tử tương ứng.
- Nếu `A = [aij]` và `B = [bij]` thì `A + B = [aij + bij]`.

---

## Slide 10: Ma trận

Phép nhân ma trận với một số vô hướng

- Nếu `A` là một ma trận bất kỳ và `k` là một số bất kỳ, tích vô hướng `kA` là ma trận thu được bằng cách nhân mỗi phần tử của `A` với `k`.
- Nếu `A = [aij]` thì `kA = [kaij]`.

---

## Slide 11: Ma trận

Phép nhân ma trận

Cho `A` là ma trận kích thước `m × n`, `B` là ma trận kích thước `n × k`, khi đó `C = AB`.

---

## Slide 12: Ma trận

Phép nhân ma trận

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 13: Ma trận chuyển vị

Định nghĩa

- Nếu `A` là ma trận `m × n`, ma trận chuyển vị của `A`, ký hiệu `A^T`, là ma trận `n × m` có các hàng chính là các cột của `A` theo cùng thứ tự.

---

## Slide 14: Bài tập

Viết chương trình Python thực hiện các yêu cầu sau:

1. Cộng hai ma trận, nhân một ma trận với một số, nhân hai ma trận.
2. Tính ma trận chuyển vị.

Lưu ý: Mỗi yêu cầu được thực hiện theo hai cách:

1. Viết code trực tiếp dựa trên định nghĩa, định lý và cách xây dựng.
2. Sử dụng các thư viện Python, ví dụ `numpy`.

---

## Slide 15: Ôn tập Xác suất

---

## Slide 16: Không gian mẫu và biến cố

Định nghĩa

- Một thí nghiệm có thể cho ra các kết quả khác nhau dù được lặp lại theo cùng một cách mỗi lần được gọi là **thí nghiệm ngẫu nhiên**.
- Tập hợp tất cả các kết quả có thể xảy ra của một thí nghiệm ngẫu nhiên được gọi là **không gian mẫu**, ký hiệu là `S`.
  - Không gian mẫu là **rời rạc** nếu gồm một tập hữu hạn hoặc vô hạn đếm được các kết quả.
  - Không gian mẫu là **liên tục** nếu chứa một khoảng hữu hạn hoặc vô hạn của các số thực.
- Một **biến cố**, ký hiệu `E`, là một tập con của không gian mẫu của một thí nghiệm ngẫu nhiên.

---

## Slide 17: Không gian mẫu và biến cố

- **Hợp** của hai biến cố là biến cố gồm tất cả các kết quả thuộc ít nhất một trong hai biến cố.
- Hợp được ký hiệu là `E1 ∪ E2` hoặc `E1 + E2`.

---

## Slide 18: Không gian mẫu và biến cố

- **Giao** của hai biến cố là biến cố gồm tất cả các kết quả đồng thời thuộc cả hai biến cố.
- Giao được ký hiệu là `E1 ∩ E2` hoặc `E1E2`.

---

## Slide 19: Không gian mẫu và biến cố

- **Biến cố bù** của một biến cố trong không gian mẫu là tập hợp các kết quả thuộc không gian mẫu nhưng không thuộc biến cố đó.
- Biến cố bù của `E` được ký hiệu là `E′`.

---

## Slide 20: Không gian mẫu và biến cố

- Hai biến cố `E1` và `E2` thỏa `E1 ∩ E2 = ∅` được gọi là **xung khắc** hay **loại trừ lẫn nhau**.

---

## Slide 21: Quy tắc cộng xác suất

- Với hai biến cố bất kỳ `E1, E2`:
  `P(E1 ∪ E2) = P(E1) + P(E2) − P(E1 ∩ E2)`.
- Với ba biến cố `E1, E2, E3`:
  `P(E1 ∪ E2 ∪ E3) = P(E1) + P(E2) + P(E3) − P(E1 ∩ E2) − P(E1 ∩ E3) − P(E2 ∩ E3) + P(E1 ∩ E2 ∩ E3)`.

---

## Slide 22: Quy tắc cộng xác suất

- Nếu `A` và `B` là hai biến cố xung khắc thì `P(E1 ∪ E2) = P(E1) + P(E2)`.
- Một tập các biến cố `E1, E2, ..., Ek` được gọi là xung khắc từng đôi nếu với mọi cặp `Ei ∩ Ej = ∅`.
- Với một tập các biến cố xung khắc:
  `P(E1 ∪ E2 ∪ … ∪ Ek) = P(E1) + P(E2) + … + P(Ek)`.

---

## Slide 23: Xác suất có điều kiện

- Xác suất của biến cố `B` khi biết kết quả thuộc biến cố `A` được ký hiệu là `P(B|A)` và được gọi là **xác suất có điều kiện của B khi biết A**.

---

## Slide 24: Quy tắc nhân và quy tắc xác suất toàn phần

- **Quy tắc nhân** với hai biến cố `A` và `B`:
  `P(A∩B)=P(B|A)P(A)=P(A|B)P(B)`.
- **Quy tắc xác suất toàn phần** với hai biến cố `A` và `B`:
  `P(B) = P(B∩A) + P(B∩A′) = P(B|A)P(A) + P(B|A′)P(A′)`.
- Giả sử `E1, E2, ..., Ek` là `k` tập xung khắc và đầy đủ. Khi đó:
  `P(B) = P(B∩E1) + P(B∩E2) + ··· + P(B∩Ek) = P(B|E1)P(E1) + P(B|E2)P(E2) + ··· + P(B|Ek)P(Ek)`.

---

## Slide 25: Tính độc lập

- Hai biến cố là độc lập nếu một trong các phát biểu tương đương sau đúng:
  - `P(A|B) = P(A)`
  - `P(B|A) = P(B)`
  - `P(A∩B) = P(A)P(B)`

---

## Slide 26: Định lý Bayes

Nếu `A`, `B` là hai biến cố bất kỳ:

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 27: Định lý Bayes

Nếu `A`, `B` là hai biến cố bất kỳ:

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 28: Biến ngẫu nhiên

Định nghĩa

- **Biến ngẫu nhiên** là một biến mà các giá trị có thể nhận được gắn với một phân phối xác suất.
- **Biến ngẫu nhiên rời rạc** là biến ngẫu nhiên có miền giá trị hữu hạn hoặc vô hạn đếm được.
- **Biến ngẫu nhiên liên tục** là biến ngẫu nhiên có miền giá trị là một khoảng hữu hạn hoặc vô hạn của các số thực.

---

## Slide 29: Phân phối xác suất và hàm mật độ xác suất

Với biến ngẫu nhiên liên tục `X`, hàm mật độ xác suất là một hàm thỏa các điều kiện:

- Xác suất không thể âm.
- Tổng xác suất trên tất cả các giá trị có thể bằng 1.

Đường cong thể hiện cách xác suất được phân bố trên các giá trị của `x`. Tổng diện tích dưới đường cong bằng 1.

---

## Slide 30: Kỳ vọng và phương sai

`X` là một biến ngẫu nhiên liên tục có hàm mật độ xác suất `f(x)`.

- Trung bình hay kỳ vọng của `X`, ký hiệu `μ` hoặc `E(X)`.
- Phương sai của `X`, ký hiệu `V(X)` hoặc `σ²`.
- Độ lệch chuẩn của `X` là căn bậc hai của phương sai.

---

## Slide 31: Phân phối đều liên tục

- Biến ngẫu nhiên liên tục `X` có hàm mật độ xác suất `f(x) = 1/(b−a), a ≤ x ≤ b` được gọi là biến ngẫu nhiên đều liên tục.
- Nếu `X` là biến ngẫu nhiên đều liên tục trên đoạn `a ≤ x ≤ b` thì các đại lượng đặc trưng được xác định theo các công thức tương ứng trong slide gốc.

---

## Slide 32: Phân phối đều liên tục

- Hàm phân phối tích lũy của một biến ngẫu nhiên đều liên tục cho biết xác suất để biến ngẫu nhiên nhỏ hơn hoặc bằng một giá trị xác định.

---

## Slide 33: Phân phối chuẩn

Phân phối chuẩn còn được gọi là **phân phối Gaussian**.

- Một biến ngẫu nhiên liên tục `X` tuân theo phân phối chuẩn với trung bình `μ` và độ lệch chuẩn `σ` nếu hàm mật độ xác suất của nó có dạng như trong slide.
- Phân phối chuẩn có dạng đường cong hình chuông và được xác định hoàn toàn bởi hai tham số:
  - `μ`: xác định vị trí tâm của đường cong.
  - `σ`: xác định độ rộng của đường cong.

---

## Slide 34: Phân phối chuẩn

Phân phối chuẩn tắc

- Một biến ngẫu nhiên chuẩn có `μ = 0` và `σ² = 1` được gọi là **biến ngẫu nhiên chuẩn tắc** và được ký hiệu là `Z`.
- Nếu `X` là biến ngẫu nhiên chuẩn với `E(X) = μ` và `V(X) = σ²`, có thể chuẩn hóa `X` thành biến ngẫu nhiên chuẩn tắc theo công thức trong slide.

---

## Slide 35: Phân phối xác suất và hàm mật độ xác suất

Hàm phân phối tích lũy của biến ngẫu nhiên liên tục `X` được xác định theo công thức trong slide gốc.

---

## Slide 36: Định lý giới hạn trung tâm

- Đặc biệt, nếu `x1, ..., xn` là các biến ngẫu nhiên có trung bình `μ` và độ lệch chuẩn `σ`, và `n` đủ lớn, thì trung bình mẫu xấp xỉ phân phối chuẩn với trung bình `μ` và độ lệch chuẩn `σ/√n`.

---

## Slide 37: Thống kê

Thống kê đề cập đến các công cụ toán học và kỹ thuật giúp chúng ta hiểu dữ liệu.

---

## Slide 38: Mô tả một tập dữ liệu đơn

- Đo lường xu hướng trung tâm
- Đo lường độ phân tán của dữ liệu

---

## Slide 39: Mô tả một tập dữ liệu đơn

Đo lường xu hướng trung tâm

- **Mean (trung bình):** tổng các giá trị chia cho số lượng quan sát.
- **Median (trung vị):** giá trị ở giữa; 50% dữ liệu có giá trị nhỏ hơn hoặc bằng trung vị.
  - Sắp xếp tất cả các điểm dữ liệu.
  - Chọn giá trị ở giữa; nếu có hai giá trị giữa thì lấy trung bình của hai giá trị đó.
- **Mode (mốt):** giá trị xuất hiện thường xuyên nhất.

---

## Slide 40: Mô tả một tập dữ liệu đơn

- **Lệch phải (positively skewed):** mốt xuất hiện ở giá trị nhỏ hơn trung vị.
- **Lệch trái (negatively skewed):** mốt xuất hiện ở giá trị lớn hơn trung vị.

---

## Slide 41: Mô tả một tập dữ liệu đơn

Đo lường độ phân tán của dữ liệu: cho biết dữ liệu trải rộng đến mức nào.

- **Khoảng biến thiên (range):** hiệu giữa giá trị lớn nhất `max()` và nhỏ nhất `min()`.
- **Phân vị (quantile):** chia phân phối dữ liệu thành các phần liên tiếp có kích thước bằng nhau; các điểm chia được gọi là các phân vị.
  - **2-quantile:** điểm chia dữ liệu thành nửa dưới và nửa trên; tương ứng với trung vị.
  - **4-quantile (quartile):** ba điểm chia phân phối thành bốn phần bằng nhau; mỗi phần chiếm một phần tư dữ liệu.
  - **100-quantile (percentile):** 99 điểm chia phân phối thành 100 phần liên tiếp có kích thước bằng nhau.

---

## Slide 42: Mô tả một tập dữ liệu đơn

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 43: Mô tả một tập dữ liệu đơn

- **Phương sai (`σ²`):** đo mức độ mỗi giá trị trong tập dữ liệu lệch khỏi trung bình của tập dữ liệu.
- **Độ lệch chuẩn (`σ`):** căn bậc hai của phương sai.

---

## Slide 44: Kiểm định giả thuyết thống kê

- Chúng ta thường muốn kiểm tra xem một giả thuyết nào đó có khả năng đúng hay không.
- **Giả thuyết không `H0`** biểu diễn quan điểm mặc định, chẳng hạn “không có khác biệt” hoặc “không có tác động”; **giả thuyết đối `H1`** là giả thuyết dùng để so sánh với `H0`.
- Sử dụng dữ liệu mẫu và các kiểm định thống kê để tính **p-value**, tức xác suất quan sát được kết quả như vậy khi giả sử `H0` đúng.
- Nếu `p-value` nhỏ hơn mức ý nghĩa 5%, bác bỏ `H0`; ngược lại, chưa có đủ bằng chứng để bác bỏ `H0`.

---
