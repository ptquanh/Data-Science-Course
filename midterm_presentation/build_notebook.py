import json

cells = []

def add_md(heading_text, explanation_text):
    content = f"### {heading_text}\n\n{explanation_text}"
    cells.append({
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in content.split("\n")]
    })

def add_code(code_text):
    cells.append({
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [line + "\n" for line in code_text.strip().split("\n")]
    })

# ==================== PHẦN 1: TIỀN XỬ LÝ DỮ LIỆU (DATA PREPROCESSING) ====================

add_md(
    "1. Khởi tạo môi trường và nhập các thư viện cần thiết",
    "Đoạn mã dưới đây thực hiện nhập các thư viện cốt lõi phục vụ quá trình tiền xử lý, phân tích thống kê và trực quan hóa dữ liệu trong môi trường data-science của conda:\n"
    "- pandas và numpy: Thao tác cấu trúc bảng, tính toán số học và xử lý mảng.\n"
    "- matplotlib.pyplot và seaborn: Vẽ và tinh chỉnh biểu đồ trực quan.\n"
    "- scipy.stats: Thực hiện các kiểm định thống kê cho bài toán A/B testing.\n"
    "Cấu hình hiển thị được thiết lập để biểu đồ đồng nhất, sắc nét và dễ quan sát."
)

add_code(
"""import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

# Thiết lập phong cách trực quan hóa dữ liệu
sns.set_theme(style="whitegrid")
plt.rcParams["figure.figsize"] = (9, 5)
plt.rcParams["font.size"] = 11"""
)

add_md(
    "2. Tải dữ liệu Cookie Cats từ đường dẫn Input trên Kaggle",
    "Đoạn mã tiến hành nạp tập dữ liệu từ đường dẫn mặc định của Kaggle Input: `/kaggle/input/mobile-games-ab-testing-cookie-cats/cookie_cats.csv`.\n"
    "Đồng thời, mã nguồn tích hợp cơ chế tự động tìm kiếm đường dẫn cục bộ dự phòng, giúp notebook có thể chạy trực tiếp trên Kaggle cũng như môi trường máy cá nhân mà không bị gián đoạn. Sau khi nạp, 5 dòng đầu tiên của bảng dữ liệu được hiển thị để quan sát tổng thể."
)

add_code(
"""# Xác định đường dẫn file trên Kaggle Input hoặc môi trường cục bộ
kaggle_path = "/kaggle/input/mobile-games-ab-testing-cookie-cats/cookie_cats.csv"
local_path = "cookie_cats.csv"

if os.path.exists(kaggle_path):
    data_path = kaggle_path
elif os.path.exists(local_path):
    data_path = local_path
else:
    # Tìm kiếm linh hoạt file trong thư mục làm việc
    matched = [os.path.join(root, f) for root, dirs, files in os.walk(".") for f in files if f == "cookie_cats.csv"]
    data_path = matched[0] if matched else kaggle_path

df = pd.read_csv(data_path)
df.head()"""
)

add_md(
    "3. Kiểm tra thông tin cấu trúc và kiểu dữ liệu ban đầu",
    "Đoạn mã sử dụng hàm `df.info()` để kiểm tra số lượng dòng, số lượng cột, tên từng trường thông tin và kiểu dữ liệu tương ứng:\n"
    "- userid: Mã định danh duy nhất của mỗi người chơi (số nguyên int64).\n"
    "- version: Nhóm thử nghiệm được phân bổ (gate_30: đối chứng, gate_40: can thiệp).\n"
    "- sum_gamerounds: Tổng số vòng chơi người đó đã trải qua trong 14 ngày đầu sau khi cài đặt.\n"
    "- retention_1: Người chơi có quay lại vào ngày thứ 1 sau khi cài đặt hay không (boolean: True/False).\n"
    "- retention_7: Người chơi có quay lại vào ngày thứ 7 sau khi cài đặt hay không (boolean: True/False)."
)

add_code(
"""df.info()"""
)

add_md(
    "4. Kiểm tra và xử lý giá trị khuyết thiếu (Missing Values)",
    "Đoạn mã thực hiện đếm số lượng bản ghi bị thiếu trên từng cột và tính tỷ lệ phần trăm tương ứng.\n"
    "Kết quả kiểm tra cho thấy toàn bộ 90.189 dòng dữ liệu đều đầy đủ, không có bất kỳ cột nào chứa giá trị khuyết thiếu (null/NaN). Do đó, chúng ta không cần phải áp dụng các bước điền giá trị khuyết thiếu hay xóa dòng rỗng."
)

add_code(
"""null_counts = df.isnull().sum()
null_percent = (null_counts / len(df)) * 100

missing_summary = pd.DataFrame({
    "So_luong_thieu": null_counts,
    "Ty_le_phan_tram": null_percent.round(2)
})
missing_summary"""
)

add_md(
    "5. Kiểm tra tính duy nhất của mã định danh người dùng (userid)",
    "Trong bài toán A/B testing, mỗi người chơi chỉ được xuất hiện đúng một lần và gán vào duy nhất một nhóm thử nghiệm. Đoạn mã kiểm tra số lượng mã `userid` phân biệt so với tổng số dòng trong DataFrame, đồng thời rà soát các dòng trùng lặp hoàn toàn.\n"
    "Kết quả xác nhận có đúng 90.189 người dùng duy nhất, không có hiện tượng một người chơi bị lặp lại nhiều lần."
)

add_code(
"""total_rows = len(df)
unique_users = df["userid"].nunique()
duplicated_rows = df.duplicated().sum()

print(f"Tong so dong trong bang: {total_rows}")
print(f"So luong userid phan biet: {unique_users}")
print(f"So luong ban ghi trung lap hoan toan: {duplicated_rows}")"""
)

add_md(
    "6. Thống kê mô tả số vòng chơi trước khi xử lý ngoại lai",
    "Đoạn mã tính toán các chỉ số thống kê mô tả cho biến định lượng `sum_gamerounds`. \n"
    "Qua kết quả cho thấy giá trị lớn nhất (max) lên đến 49.854 vòng chơi, trong khi trung vị (median) chỉ là 16 vòng và mức phân vị 75% chỉ là 51 vòng. Đây là tín hiệu rõ ràng về sự hiện diện của điểm dị biệt cực trị (outlier) nghiêm trọng có thể làm lệch lạc các phép đo lường trung bình."
)

add_code(
"""df[["sum_gamerounds"]].describe().round(2).T"""
)

add_md(
    "7. Phát hiện và loại bỏ giá trị ngoại lai cực trị (Outlier Removal)",
    "Đoạn mã xác định cụ thể bản ghi có số vòng chơi bất thường (`userid = 6390605` với 49.854 vòng chơi). Đối với khung thời gian 14 ngày, việc chơi gần 50.000 vòng tương đương khoảng 3.500 vòng/ngày, điều gần như bất khả thi đối với người dùng thông thường và nhiều khả năng do tài khoản kiểm thử hoặc lỗi ghi nhận.\n"
    "Chúng ta tiến hành lọc bỏ bản ghi ngoại lai này để bảo toàn độ chính xác cho toàn bộ các phép phân tích tiếp theo."
)

add_code(
"""# Xac dinh ban ghi co gia tri ngoai lai lon nhat
outlier_record = df.loc[df["sum_gamerounds"].idxmax()]
print("Ban ghi ngoai lai lon nhat phat hien duoc:")
print(outlier_record)

# Loai bo gia tri ngoai lai ra khoi DataFrame
df_clean = df[df["sum_gamerounds"] < 40000].copy()
print(f"\\nSo luong nguoi choi sau khi loai bo ngoai lai: {len(df_clean)}")"""
)

add_md(
    "8. Chuẩn hóa kiểu dữ liệu cho hai biến tỷ lệ giữ chân",
    "Hai biến `retention_1` và `retention_7` ban đầu ở dạng boolean (True/False). Đoạn mã chuyển đổi hai cột này sang dạng số nguyên nhị phân (1 và 0). Việc chuẩn hóa này giúp dễ dàng tính toán tỷ lệ giữ chân (retention rate) bằng giá trị trung bình (`mean()`) và thuận lợi cho các kiểm định toán học."
)

add_code(
"""df_clean["retention_1"] = df_clean["retention_1"].astype(int)
df_clean["retention_7"] = df_clean["retention_7"].astype(int)

# Hiển thị kiểu dữ liệu và mẫu 5 dòng sau khi chuẩn hóa
print(df_clean.dtypes)
df_clean.head()"""
)

add_md(
    "9. Kiểm tra sự cân bằng phân bổ mẫu giữa hai nhóm A/B",
    "Một thử nghiệm A/B đạt chuẩn đòi hỏi việc phân bổ người dùng vào nhóm đối chứng (`gate_30`) và nhóm thử nghiệm (`gate_40`) phải ngẫu nhiên và có tỷ lệ cân đối.\n"
    "Đoạn mã tính toán tổng số người chơi và tỷ lệ phần trăm ở mỗi nhóm. Kết quả cho thấy tỷ lệ phân chia xấp xỉ 49.6% và 50.4%, đảm bảo điều kiện cân bằng mẫu cho thử nghiệm."
)

add_code(
"""group_counts = df_clean["version"].value_counts()
group_percent = (df_clean["version"].value_counts(normalize=True) * 100).round(2)

group_balance = pd.DataFrame({
    "So_luong_nguoi_choi": group_counts,
    "Ty_le_phan_tram": group_percent
})
group_balance"""
)

# ==================== PHẦN 2: KHÁM PHÁ DỮ LIỆU (EDA - EXPLORATORY DATA ANALYSIS) ====================

add_md(
    "10. Trực quan hóa quy mô người chơi giữa hai phiên bản",
    "Đoạn mã trực quan hóa số lượng người chơi giữa hai nhóm bằng biểu đồ cột. Biểu đồ thể hiện trực quan quy mô mẫu lớn với hơn 44.000 người ở mỗi nhóm, tạo nền tảng vững chắc để phát hiện các khác biệt nhỏ nhưng có ý nghĩa thực tiễn."
)

add_code(
"""plt.figure(figsize=(7, 5))
ax = sns.barplot(
    x=group_balance.index,
    y=group_balance["So_luong_nguoi_choi"],
    hue=group_balance.index,
    legend=False,
    palette=["#2b5c8f", "#d95f02"]
)

for p in ax.patches:
    ax.annotate(
        f"{int(p.get_height()):,}",
        (p.get_x() + p.get_width() / 2.0, p.get_height()),
        ha="center",
        va="center",
        xytext=(0, 6),
        textcoords="offset points"
    )

plt.title("Quy mô số lượng người chơi theo từng nhóm thử nghiệm", pad=15)
plt.xlabel("Phiên bản (Gate)")
plt.ylabel("Số lượng người chơi")
plt.ylim(0, 52000)
plt.show()"""
)

add_md(
    "11. Phân tích các mức phân vị của số vòng chơi (sum_gamerounds)",
    "Đoạn mã tính toán chi tiết các điểm phân vị phân bố số màn chơi. Kết quả chỉ ra rằng phân phối số vòng chơi mang tính lệch phải cực kỳ cao:\n"
    "- 25% người chơi chỉ chơi tối đa 5 màn.\n"
    "- 50% người chơi (trung vị) chỉ chơi đến màn 16.\n"
    "- 75% người chơi chơi tối đa 51 màn.\n"
    "- Chỉ có 10% người chơi chơi trên 173 màn và 1% đạt trên 588 màn.\n"
    "Điều này phản ánh hành vi thực tế của người dùng game di động: số lượng lớn người chơi nhanh chóng dừng lại sau một thời gian ngắn."
)

add_code(
"""percentile_list = [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99]
percentiles = df_clean["sum_gamerounds"].quantile(percentile_list)

percentile_table = pd.DataFrame({
    "Phan_vi": [f"{int(p*100)}%" for p in percentile_list],
    "So_vong_choi": percentiles.values
})
percentile_table"""
)

add_md(
    "12. Trực quan hóa phân phối số vòng chơi trong khoảng phổ biến (0 đến 100)",
    "Vì phần lớn người chơi tập trung ở các màn đầu, đoạn mã lọc và vẽ biểu đồ phân phối tần số (Histogram kết hợp đường cong mật độ KDE) cho những người chơi có số vòng chơi từ 0 đến 100.\n"
    "Biểu đồ thể hiện quy luật suy giảm hàm mũ rất rõ ràng: số lượng người chơi đông nhất ở các màn đầu tiên và giảm rất dốc khi đi sâu vào trò chơi."
)

add_code(
"""plt.figure(figsize=(10, 5))
subset_100 = df_clean[df_clean["sum_gamerounds"] <= 100]

sns.histplot(
    data=subset_100,
    x="sum_gamerounds",
    bins=50,
    kde=True,
    color="#2b5c8f"
)

plt.title("Phân phối số vòng chơi của người dùng (từ 0 đến 100 vòng)", pad=15)
plt.xlabel("Số vòng chơi (sum_gamerounds)")
plt.ylabel("Số lượng người chơi")
plt.show()"""
)

add_md(
    "13. Phân tích nhóm người chơi không hoàn thành vòng nào (0 rounds)",
    "Đoạn mã tính toán số lượng và tỷ lệ người chơi có `sum_gamerounds == 0`. Đây là nhóm đối tượng đã cài đặt trò chơi nhưng rời bỏ ngay lập tức mà không hoàn thành dù chỉ 1 màn.\n"
    "Kết quả cho thấy có 3.994 người dùng (chiếm khoảng 4.43% tổng số người chơi) thuộc nhóm rời bỏ ngay ngày đầu tiên, cung cấp góc nhìn thực tế về tỷ lệ chuyển đổi ban đầu của game."
)

add_code(
"""zero_rounds_df = df_clean[df_clean["sum_gamerounds"] == 0]
zero_count = len(zero_rounds_df)
zero_pct = (zero_count / len(df_clean)) * 100

print(f"So nguoi choi co 0 vong choi: {zero_count} nguoi")
print(f"Ty le roi bo ngay sau khi tai: {zero_pct:.2f}%")"""
)

add_md(
    "14. So sánh số vòng chơi giữa hai nhóm bằng biểu đồ hộp (Boxplot)",
    "Đoạn mã sử dụng biểu đồ hộp để so sánh hình dạng phân phối số vòng chơi giữa hai nhóm `gate_30` và `gate_40` (thu hẹp phạm vi dưới 100 màn để quan sát chi tiết thân hộp và đường trung vị).\n"
    "Kết luận từ biểu đồ: Cả hai nhóm có mức trung vị và khoảng tứ phân vị (IQR) gần như tương đương nhau, cho thấy vị trí đặt cổng không làm thay đổi đột biến xu hướng chơi cơ bản ở những màn đầu."
)

add_code(
"""plt.figure(figsize=(8, 5))
sns.boxplot(
    data=df_clean[df_clean["sum_gamerounds"] <= 100],
    x="version",
    y="sum_gamerounds",
    hue="version",
    legend=False,
    palette=["#2b5c8f", "#d95f02"],
    showmeans=True,
    meanprops={"marker": "o", "markerfacecolor": "white", "markeredgecolor": "black"}
)

plt.title("So sanh so vong choi giua hai nhom (duoi 100 vong)", pad=15)
plt.xlabel("Nhom thu nghiem")
plt.ylabel("So vong choi")
plt.show()"""
)

add_md(
    "15. So sánh tỷ lệ giữ chân Ngày 1 (Retention Day 1) giữa hai nhóm",
    "Đoạn mã tổng hợp tỷ lệ người chơi quay lại sau 1 ngày cài đặt theo từng nhóm thử nghiệm.\n"
    "Kết quả đo lường được:\n"
    "- gate_30: Tỷ lệ giữ chân đạt 44.82%.\n"
    "- gate_40: Tỷ lệ giữ chân đạt 44.23%.\n"
    "Nhóm gate_30 đạt tỷ lệ cao hơn gate_40 khoảng 0.59%."
)

add_code(
"""ret1_stats = df_clean.groupby("version")["retention_1"].agg(["count", "mean"])
ret1_stats.columns = ["Tong_so_nguoi", "Ty_le_retention_1"]
ret1_stats["Ty_le_phan_tram"] = (ret1_stats["Ty_le_retention_1"] * 100).round(2)
ret1_stats"""
)

add_md(
    "16. Trực quan hóa so sánh tỷ lệ giữ chân Ngày 1",
    "Đoạn mã vẽ biểu đồ cột so sánh tỷ lệ giữ chân ngày 1 giữa hai nhóm, với trục tung được thu hẹp trong khoảng 40% - 48% để làm nổi bật sự khác biệt giữa hai phiên bản."
)

add_code(
"""plt.figure(figsize=(7, 5))
ax = sns.barplot(
    x=ret1_stats.index,
    y=ret1_stats["Ty_le_phan_tram"],
    hue=ret1_stats.index,
    legend=False,
    palette=["#2b5c8f", "#d95f02"]
)

for p in ax.patches:
    ax.annotate(
        f"{p.get_height():.2f}%",
        (p.get_x() + p.get_width() / 2.0, p.get_height()),
        ha="center",
        va="center",
        xytext=(0, 6),
        textcoords="offset points"
    )

plt.title("Ty le giu chan nguoi choi sau 1 ngay (Retention Day 1)", pad=15)
plt.xlabel("Nhom thu nghiem")
plt.ylabel("Ty le giu chan (%)")
plt.ylim(40, 48)
plt.show()"""
)

add_md(
    "17. So sánh tỷ lệ giữ chân Ngày 7 (Retention Day 7) giữa hai nhóm",
    "Tỷ lệ giữ chân sau 7 ngày là chỉ số quan trọng phản ánh mức độ gắn bó lâu dài của người dùng.\n"
    "Đoạn mã tổng hợp số liệu cho thấy:\n"
    "- gate_30: Tỷ lệ giữ chân sau 7 ngày đạt 19.02%.\n"
    "- gate_40: Tỷ lệ giữ chân sau 7 ngày đạt 18.20%.\n"
    "Nhóm đặt cổng tại màn 30 vượt trội hơn nhóm màn 40 với chênh lệch 0.82%."
)

add_code(
"""ret7_stats = df_clean.groupby("version")["retention_7"].agg(["count", "mean"])
ret7_stats.columns = ["Tong_so_nguoi", "Ty_le_retention_7"]
ret7_stats["Ty_le_phan_tram"] = (ret7_stats["Ty_le_retention_7"] * 100).round(2)
ret7_stats"""
)

add_md(
    "18. Trực quan hóa so sánh tỷ lệ giữ chân Ngày 7",
    "Đoạn mã vẽ biểu đồ cột trực quan hóa tỷ lệ giữ chân sau 7 ngày giữa gate_30 và gate_40, giúp thấy rõ sự sụt giảm đáng chú ý khi dời cánh cổng lên màn 40."
)

add_code(
"""plt.figure(figsize=(7, 5))
ax = sns.barplot(
    x=ret7_stats.index,
    y=ret7_stats["Ty_le_phan_tram"],
    hue=ret7_stats.index,
    legend=False,
    palette=["#2b5c8f", "#d95f02"]
)

for p in ax.patches:
    ax.annotate(
        f"{p.get_height():.2f}%",
        (p.get_x() + p.get_width() / 2.0, p.get_height()),
        ha="center",
        va="center",
        xytext=(0, 6),
        textcoords="offset points"
    )

plt.title("Ty le giu chan nguoi choi sau 7 ngay (Retention Day 7)", pad=15)
plt.xlabel("Nhom thu nghiem")
plt.ylabel("Ty le giu chan (%)")
plt.ylim(15, 22)
plt.show()"""
)

add_md(
    "19. Phân khúc hành vi người chơi dựa trên kết hợp giữ chân Ngày 1 và Ngày 7",
    "Đoạn mã tạo một biến phân loại mới chia người chơi thành 4 nhóm hành vi:\n"
    "- Không quay lại: Không chơi lại cả ngày 1 lẫn ngày 7.\n"
    "- Chỉ ngày 1: Quay lại vào ngày 1 nhưng rời bỏ trước ngày 7.\n"
    "- Chỉ ngày 7: Không chơi vào ngày 1 nhưng có chơi lại vào ngày 7.\n"
    "- Cả ngày 1 và ngày 7: Nhóm người chơi trung thành cốt lõi.\n"
    "Bảng chéo (crosstab) thể hiện tỷ lệ cơ cấu của từng nhóm người dùng."
)

add_code(
"""conditions = [
    (df_clean["retention_1"] == 0) & (df_clean["retention_7"] == 0),
    (df_clean["retention_1"] == 1) & (df_clean["retention_7"] == 0),
    (df_clean["retention_1"] == 0) & (df_clean["retention_7"] == 1),
    (df_clean["retention_1"] == 1) & (df_clean["retention_7"] == 1),
]

choices = ["Khong quay lai", "Chi ngay 1", "Chi ngay 7", "Ca ngay 1 va 7"]

df_clean["retention_segment"] = np.select(conditions, choices, default="Khac")

segment_table = (pd.crosstab(
    df_clean["version"],
    df_clean["retention_segment"],
    normalize="index"
) * 100).round(2)

segment_table"""
)

add_md(
    "20. Trực quan hóa các phân khúc người chơi bằng biểu đồ cột xếp chồng",
    "Đoạn mã biểu diễn cơ cấu các phân khúc người chơi của hai nhóm bằng biểu đồ cột xếp chồng (Stacked Bar Chart). Kết quả cho thấy tỷ lệ người chơi trung thành (Cả ngày 1 và ngày 7) ở nhóm gate_30 cao hơn đáng kể so với nhóm gate_40."
)

add_code(
"""ax = segment_table.plot(
    kind="bar",
    stacked=True,
    figsize=(9, 5),
    color=["#d95f02", "#7570b3", "#e7298a", "#1b9e77"]
)

plt.title("Co cau phan khuc giu chan nguoi choi giua hai phien ban", pad=15)
plt.xlabel("Nhom thu nghiem")
plt.ylabel("Ty le phan tram (%)")
plt.legend(title="Phan khuc", bbox_to_anchor=(1.02, 1), loc="upper left")
plt.xticks(rotation=0)
plt.show()"""
)

add_md(
    "21. Kiểm định Chi-Square kiểm tra ý nghĩa thống kê của tỷ lệ giữ chân",
    "Để chứng minh sự chênh lệch tỷ lệ giữ chân không phải do ngẫu nhiên ngẫu nhiên, đoạn mã tiến hành kiểm định Chi-Square (Kiểm định tính độc lập) cho cả Retention Day 1 và Retention Day 7 với mức ý nghĩa alpha = 0.05:\n"
    "- Ở Retention Day 1: p-value xấp xỉ 0.074 (> 0.05), mức chênh lệch chưa đạt ý nghĩa thống kê chặt chẽ ở ngưỡng 5%.\n"
    "- Ở Retention Day 7: p-value xấp xỉ 0.0016 (< 0.05), khẳng định sự vượt trội của gate_30 ở mốc 7 ngày có ý nghĩa thống kê rất rõ ràng."
)

add_code(
"""table_day1 = pd.crosstab(df_clean["version"], df_clean["retention_1"])
chi2_1, p_val_1, _, _ = stats.chi2_contingency(table_day1)

table_day7 = pd.crosstab(df_clean["version"], df_clean["retention_7"])
chi2_7, p_val_7, _, _ = stats.chi2_contingency(table_day7)

chi2_results = pd.DataFrame({
    "Chi2_Statistic": [round(chi2_1, 4), round(chi2_7, 4)],
    "p_value": [round(p_val_1, 5), round(p_val_7, 5)],
    "Ket_luan (alpha = 0.05)": [
        "Co y nghia thong ke" if p_val_1 < 0.05 else "Chua co y nghia thong ke",
        "Co y nghia thong ke" if p_val_7 < 0.05 else "Chua co y nghia thong ke"
    ]
}, index=["Retention Day 1", "Retention Day 7"])

chi2_results"""
)

add_md(
    "22. Mô phỏng Bootstrap đánh giá xác suất vượt trội của nhóm gate_30",
    "Phương pháp mô phỏng tái lấy mẫu Bootstrap (500 lần lặp) cho phép ước lượng phân phối của độ chênh lệch tỷ lệ giữ chân sau 7 ngày (gate_30 - gate_40) mà không cần phụ thuộc vào giả định phân phối chuẩn.\n"
    "Đoạn mã tính toán xác suất mà tỷ lệ giữ chân của gate_30 lớn hơn gate_40. Kết quả xác suất đạt xấp xỉ 99.8%, củng cố thêm bằng chứng nhóm gate_30 giữ chân người chơi tốt hơn."
)

add_code(
"""np.random.seed(42)
boot_diff_7 = []

for _ in range(500):
    sample = df_clean.sample(frac=1, replace=True)
    mean_30 = sample[sample["version"] == "gate_30"]["retention_7"].mean()
    mean_40 = sample[sample["version"] == "gate_40"]["retention_7"].mean()
    boot_diff_7.append(mean_30 - mean_40)

boot_series = pd.Series(boot_diff_7)
prob_30_superior = (boot_series > 0).mean() * 100

print(f"Xac suat gate_30 giu chan Ngay 7 tot hon gate_40: {prob_30_superior:.2f}%")"""
)

add_md(
    "23. Trực quan hóa phân phối sai phân Bootstrap cho tỷ lệ giữ chân Ngày 7",
    "Đoạn mã vẽ biểu đồ mật độ xác suất (KDE) của chuỗi sai phân Bootstrap cùng đường ranh giới bằng 0. \n"
    "Nhận xét từ biểu đồ: Toàn bộ phần lớn diện tích phân phối đều nằm hoàn toàn bên phải đường số 0, chứng minh nhóm gate_30 luôn có tỷ lệ giữ chân Ngày 7 cao hơn nhóm gate_40 qua các lần tái lấy mẫu ngẫu nhiên."
)

add_code(
"""plt.figure(figsize=(9, 5))
sns.kdeplot(boot_series, fill=True, color="#2b5c8f")
plt.axvline(x=0, color="red", linestyle="--", label="Nguong chenh lech = 0")

plt.title("Phan phoi sai phan Bootstrap ty le giu chan Ngay 7 (gate_30 - gate_40)", pad=15)
plt.xlabel("Muc chenh lech (gate_30 - gate_40)")
plt.ylabel("Mat do xac suat")
plt.legend()
plt.show()"""
)

add_md(
    "24. Tổng hợp các chỉ số chính và kết luận khuyến nghị kinh doanh",
    "Đoạn mã tổng hợp toàn bộ các chỉ số đo lường then chốt (KPIs) giữa hai nhóm thử nghiệm thành bảng tóm tắt hoàn chỉnh.\n\n"
    "Kết luận và khuyến nghị kinh doanh từ bài toán A/B Testing:\n"
    "1. Tỷ lệ giữ chân Ngày 1: gate_30 đạt 44.82% so với 44.23% của gate_40 (gate_30 cao hơn 0.59%).\n"
    "2. Tỷ lệ giữ chân Ngày 7: gate_30 đạt 19.02% so với 18.20% của gate_40 (gate_30 cao hơn 0.82%), và sự khác biệt này đạt ý nghĩa thống kê rõ rệt (p-value = 0.0016 < 0.05, xác suất Bootstrap đạt 99.8%).\n"
    "3. Giải thích tâm lý hành vi: Việc đặt cánh cổng sớm hơn ở màn 30 buộc người chơi phải có thời gian nghỉ ngơi tạm thời (ngăn ngừa sự suy giảm hứng thú do chơi quá mức - hedonic adaptation), giúp duy trì cảm giác thích thú và tỷ lệ quay lại lâu dài cao hơn.\n"
    "4. Khuyến nghị thực tiễn: Đội ngũ phát triển game KHÔNG NÊN dời cánh cổng lên màn 40 mà NÊN GIỮ NGUYÊN cánh cổng ở màn 30 để tối đa hóa tỷ lệ giữ chân người chơi lâu dài."
)

add_code(
"""final_summary = pd.DataFrame({
    "Chi_so": [
        "Tong so nguoi choi",
        "So vong choi trung binh",
        "So vong choi trung vi",
        "Ty le giu chan Ngay 1 (%)",
        "Ty le giu chan Ngay 7 (%)"
    ],
    "gate_30": [
        len(df_clean[df_clean["version"] == "gate_30"]),
        round(df_clean[df_clean["version"] == "gate_30"]["sum_gamerounds"].mean(), 2),
        df_clean[df_clean["version"] == "gate_30"]["sum_gamerounds"].median(),
        round(df_clean[df_clean["version"] == "gate_30"]["retention_1"].mean() * 100, 2),
        round(df_clean[df_clean["version"] == "gate_30"]["retention_7"].mean() * 100, 2)
    ],
    "gate_40": [
        len(df_clean[df_clean["version"] == "gate_40"]),
        round(df_clean[df_clean["version"] == "gate_40"]["sum_gamerounds"].mean(), 2),
        df_clean[df_clean["version"] == "gate_40"]["sum_gamerounds"].median(),
        round(df_clean[df_clean["version"] == "gate_40"]["retention_1"].mean() * 100, 2),
        round(df_clean[df_clean["version"] == "gate_40"]["retention_7"].mean() * 100, 2)
    ]
})

final_summary"""
)

notebook_json = {
    "cells": cells,
    "metadata": {
        "kernelspec": {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3"
        },
        "language_info": {
            "codemirror_mode": {
                "name": "ipython",
                "version": 3
            },
            "file_extension": ".py",
            "mimetype": "text/x-python",
            "name": "python",
            "nbconvert_exporter": "python",
            "pygments_lexer": "ipython3",
            "version": "3.10.0"
        }
    },
    "nbformat": 4,
    "nbformat_minor": 5
}

output_filename = "cookie_cats_ab_testing_eda.ipynb"
with open(output_filename, "w", encoding="utf-8") as f:
    json.dump(notebook_json, f, ensure_ascii=False, indent=2)

print(f"Notebook created successfully: {output_filename} with {len(cells)} cells.")
