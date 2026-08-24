# Tổng quan về Phân phối chuẩn (Normal Distribution / Phân phối Gauss)

---

## 1. Định nghĩa và Khái niệm cốt lõi

- ***Phân phối chuẩn (Normal Distribution)****, còn được gọi là ***phân phối Gauss****, là một hàm phân phối xác suất liên tục có đồ thị dạng hình quả chuông đối xứng hoàn hảo qua giá trị trung bình ($\mu$).

!image.png

### 1.1. Hàm mật độ xác suất (PDF)

Một biến ngẫu nhiên liên tục $X$ tuân theo phân phối chuẩn với kỳ vọng $\mu$ và phương sai $\sigma^2$ (ký hiệu: $X \sim \mathcal{N}(\mu, \sigma^2)$) có hàm mật độ xác suất:

$f(x) = \frac{1}{\sigma \sqrt{2\pi}} e^{-\frac{1}{2}\left(\frac{x - \mu}{\sigma}\right)^2}$

Trong đó:

- $\mu$ (***Mean / Kỳ vọng toán****): Xác định vị trí đỉnh tâm của chuông.
- $\sigma$ (***Standard Deviation / Độ lệch chuẩn****): Xác định độ rộng và độ bẹt của chuông ($\sigma > 0$).
- $\sigma^2$ (***Variance / Phương sai****): Đo lường mức độ phân tán của dữ liệu quanh giá trị trung bình.

### 1.2. Các đặc tính cốt lõi

- ***Tính đối xứng:**** Đồ thị đối xứng qua trục $x = \mu$. Do đó: $\text{Mean} = \text{Median} = \text{Mode} = \mu$.
- ***Tổng diện tích dưới đường cong:**** Bằng đúng $1$ ($\int_{-\infty}^{\infty} f(x)dx = 1$).
- ***Quy tắc thực nghiệm (Empirical Rule / 68–95–99.7):****
    - Khoảng $[\mu - \sigma, \mu + \sigma]$ chứa khoảng ****68.27%**** dữ liệu.
    - Khoảng $[\mu - 2\sigma, \mu + 2\sigma]$ chứa khoảng ****95.45%**** dữ liệu.
    - Khoảng $[\mu - 3\sigma, \mu + 3\sigma]$ chứa khoảng ****99.73%**** dữ liệu.

---

## 2. Các khái niệm liên quan quan trọng

- ***Phân phối chuẩn tắc (Standard Normal Distribution):**** Trường hợp đặc biệt khi $\mu = 0$ và $\sigma = 1$, ký hiệu $Z \sim \mathcal{N}(0, 1)$.
- ***Chuẩn hóa Z-score:**** Công thức chuyển một giá trị $X$ bất kỳ về thang đo chuẩn tắc:

$Z = \frac{X - \mu}{\sigma}$

- ***Hàm phân phối tích lũy (CDF - Cumulative Distribution Function):**** Xác suất để biến ngẫu nhiên $X \le x$, ký hiệu $\Phi(z)$ đối với phân phối chuẩn tắc:

$\Phi(z) = P(Z \le z) = \int_{-\infty}^{z} \frac{1}{\sqrt{2\pi}} e^{-\frac{t^2}{2}} dt$

---

## 3. Nguồn gốc & Giải thích các thành phần trong công thức PDF

Công thức hàm mật độ xác suất:

$f(x) = \frac{1}{\sigma \sqrt{2\pi}} e^{-\frac{1}{2}\left(\frac{x - \mu}{\sigma}\right)^2}$

được cấu tạo từ 3 thành phần logic toán học:

### 3.1. Dạng hình học quả chuông: $e^{-x^2}$

- Luôn dương ($f(x) > 0$).
- Đối xứng qua trục tung ($f(-x) = f(x)$).
- Đạt cực đại tại $x = 0$ và triệt tiêu rất nhanh khi $\|x\| \to \infty$.

### 3.2. Dịch tâm và co giãn tỉ lệ: $\frac{x - \mu}{\sigma}$ cùng số mũ $-\frac{1}{2}$

- ****Tịnh tiến tâm ($\mu$):**** Thay $x$ bằng $(x - \mu)$ để đưa đỉnh chuông về giá trị trung bình $\mu$.
- ****Chuẩn hóa tỉ lệ ($\sigma$):**** Chia cho độ lệch chuẩn $\sigma$ để co/giãn tỉ lệ phân tán.
- ****Hệ số $\frac{1}{2}$:**** Giúp phương sai tính ra đúng bằng $\sigma^2$ và tối ưu cho các phép biến đổi vi tích phân.

### 3.3. Hằng số chuẩn hóa: $\frac{1}{\sigma \sqrt{2\pi}}$

- Để đảm bảo $\int_{-\infty}^{\infty} f(x) dx = 1$.
- Vì tích phân Gaussian:

$\int_{-\infty}^{\infty} e^{-\frac{1}{2}\left(\frac{x - \mu}{\sigma}\right)^2} dx = \sigma \sqrt{2\pi}$

nên cần nhân với $\frac{1}{\sigma \sqrt{2\pi}}$ để diện tích chuẩn hóa về 1.

### Ví dụ thực tế: Điểm thi môn Xác suất Thống kê

Giả sử điểm thi của **1.000 sinh viên** tuân theo phân phối chuẩn với:

- **Điểm trung bình**: $\mu = 70$
- **Độ lệch chuẩn**: $\sigma = 10$
- Ký hiệu: $X \sim \mathcal{N}(70, 10^2)$

#### 1) Ứng dụng quy tắc thực nghiệm (68–95–99.7)

- Trong khoảng $[\mu-\sigma,\ \mu+\sigma] = [60,\ 80]$: khoảng **68.27%** (≈ **683** sinh viên)
- Trong khoảng $[\mu-2\sigma,\ \mu+2\sigma] = [50,\ 90]$: khoảng **95.45%** (≈ **955** sinh viên)
- Trong khoảng $[\mu-3\sigma,\ \mu+3\sigma] = [40,\ 100]$: khoảng **99.73%** (≈ **997** sinh viên)

#### 2) Tính xác suất bằng Z-score

**Câu hỏi:** Tính tỉ lệ sinh viên đạt **từ 85 điểm trở lên** ($P(X \ge 85)$)?

**Bước 1 — Chuẩn hoá về phân phối chuẩn tắc:**

$$
Z=\frac{X-\mu}{\sigma}=\frac{85-70}{10}=1.5
$$

*(85 điểm cao hơn trung bình 1.5 độ lệch chuẩn.)*

**Bước 2 — Tra bảng CDF chuẩn tắc:**

- $\Phi(1.5)=P(Z\le 1.5)\approx 0.9332$

**Bước 3 — Suy ra xác suất cần tìm:**

$$
P(X\ge 85)=1-P(X<85)=1-0.9332=0.0668\approx 6.68\%
$$

**Kết luận:** khoảng **6.68%** (xấp xỉ **67** sinh viên) đạt từ **85** điểm trở lên.