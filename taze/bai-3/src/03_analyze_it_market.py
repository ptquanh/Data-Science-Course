"""Bước 3: phân tích dữ liệu sạch, vẽ biểu đồ và viết insight."""

from collections import Counter
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
INPUT_FILE = ROOT / "data" / "processed" / "vietnam_it_jobs_clean.csv"
EXCEL_FILE = ROOT / "data" / "processed" / "vietnam_it_job_market.xlsx"
FIGURE_DIR = ROOT / "reports" / "figures"
REPORT_FILE = ROOT / "reports" / "bao_cao.md"

BG, TEXT, MUTED = "#F8FAFC", "#0F172A", "#64748B"
BLUE, VIOLET, CYAN, GREEN = "#2563EB", "#7C3AED", "#06B6D4", "#10B981"


def skill_list(value: str) -> list[str]:
    return [skill.strip() for skill in str(value).split(";") if skill.strip() != "Không xác định"]


def count_skills(data: pd.DataFrame) -> Counter:
    return Counter(skill for value in data["skills"] for skill in skill_list(value))


def count_skill_pairs(data: pd.DataFrame) -> Counter:
    pairs = Counter()
    for value in data["skills"]:
        pairs.update(combinations(sorted(set(skill_list(value))), 2))
    return pairs


def style_axis(axis, grid="x") -> None:
    axis.set_facecolor(BG)
    axis.grid(axis=grid, color="#E2E8F0")
    axis.set_axisbelow(True)
    axis.spines[["top", "right", "left"]].set_visible(False)


def horizontal_bar(axis, series: pd.Series, title: str, color: str, limit=10) -> None:
    values = series.head(limit).sort_values()
    bars = axis.barh(values.index, values.values, color=color)
    axis.bar_label(bars, padding=4)
    axis.set_title(title, loc="left", fontsize=14)
    style_axis(axis)


def draw_dashboard(data: pd.DataFrame, skills: Counter) -> None:
    figure, axes = plt.subplots(2, 2, figsize=(16, 11), facecolor=BG)
    figure.suptitle("TOÀN CẢNH THỊ TRƯỜNG VIỆC LÀM IT VIỆT NAM", fontsize=21, weight="bold", color=TEXT)

    horizontal_bar(axes[0, 0], data["role_group"].value_counts(), "Nhóm nghề IT (phân loại theo chức danh)", VIOLET, 15)
    horizontal_bar(axes[0, 1], data["location_clean"].value_counts(), "Địa điểm tuyển dụng", BLUE, 8)
    horizontal_bar(axes[1, 0], pd.Series(dict(skills.most_common(10))), "Kỹ năng nổi bật", CYAN, 10)

    contracts = data["contract_group"].value_counts()
    bars = axes[1, 1].bar(contracts.index, contracts.values, color=[BLUE, VIOLET, CYAN, MUTED])
    axes[1, 1].bar_label(bars, padding=4, weight="bold")
    axes[1, 1].set_title("Loại hình công việc", loc="left", fontsize=14)
    style_axis(axes[1, 1], "y")

    salary = data["salary_mid_million"].dropna()
    subtitle = (
        f"{len(data):,} tin IT  •  {data['location_clean'].nunique()} địa điểm  •  "
        f"{len(salary) / len(data):.0%} công khai lương  •  Trung vị {salary.median():.0f} triệu/tháng"
    )
    figure.text(0.5, 0.925, subtitle, ha="center", color=MUTED, fontsize=11)
    figure.subplots_adjust(top=0.87, hspace=0.4, wspace=0.4)
    figure.savefig(FIGURE_DIR / "vietnam_it_job_dashboard.png", dpi=200, bbox_inches="tight", facecolor=BG)
    plt.close(figure)


def draw_insights(data: pd.DataFrame, pairs: Counter) -> None:
    figure, axes = plt.subplots(2, 2, figsize=(16, 11), facecolor=BG)
    figure.suptitle("4 INSIGHT QUAN TRỌNG VỀ VIỆC LÀM IT VIỆT NAM", fontsize=21, weight="bold", color=TEXT)

    locations = ["Hà Nội", "TP.HCM", "Địa điểm khác"]
    values = [
        int((data["location_clean"] == "Hà Nội").sum()),
        int((data["location_clean"] == "TP.HCM").sum()),
    ]
    values.append(len(data) - sum(values))
    bars = axes[0, 0].bar(locations, values, color=[BLUE, VIOLET, "#94A3B8"])
    axes[0, 0].bar_label(bars, labels=[f"{v}\n({v / len(data):.1%})" for v in values], padding=4, weight="bold")
    axes[0, 0].set_ylim(0, max(values) * 1.22)
    axes[0, 0].set_title("01  Việc làm tập trung tại hai thành phố lớn", loc="left", fontsize=14)
    style_axis(axes[0, 0], "y")

    order = ["Không yêu cầu/<1 năm", "1 năm", "2–3 năm", "4+ năm"]
    experience = data["experience_group"].value_counts().reindex(order, fill_value=0)
    bars = axes[0, 1].bar(experience.index, experience.values, color=[GREEN, CYAN, BLUE, VIOLET])
    axes[0, 1].bar_label(bars, padding=4, weight="bold")
    axes[0, 1].set_title("02  Nhóm 0–3 năm có nhiều cơ hội", loc="left", fontsize=14)
    style_axis(axes[0, 1], "y")

    salary = data.dropna(subset=["salary_mid_million"])
    medians = salary.groupby("role_group")["salary_mid_million"].median().sort_values(ascending=False).head(8)
    horizontal_bar(axes[1, 0], medians, "03  Lương trung vị theo nhóm nghề", GREEN, 8)
    axes[1, 0].set_xlabel("Triệu đồng/tháng")

    top_pairs = pairs.most_common(8)
    pair_series = pd.Series({f"{a} + {b}": count for (a, b), count in top_pairs})
    horizontal_bar(axes[1, 1], pair_series, "04  Các cặp kỹ năng thường đi cùng nhau", BLUE, 8)

    figure.subplots_adjust(top=0.90, hspace=0.4, wspace=0.4)
    figure.savefig(FIGURE_DIR / "vietnam_it_job_insights.png", dpi=200, bbox_inches="tight", facecolor=BG)
    plt.close(figure)


def draw_skill_heatmap(data: pd.DataFrame, skills: Counter) -> None:
    top = [skill for skill, _ in skills.most_common(10)]
    matrix = pd.DataFrame(0, index=top, columns=top)
    for value in data["skills"]:
        present = [skill for skill in skill_list(value) if skill in top]
        for first in present:
            for second in present:
                matrix.loc[first, second] += 1

    figure, axis = plt.subplots(figsize=(10, 8.5), facecolor=BG)
    image = axis.imshow(matrix, cmap="Blues")
    axis.set_xticks(range(len(top)), labels=top, rotation=35, ha="right")
    axis.set_yticks(range(len(top)), labels=top)
    for row in range(len(top)):
        for column in range(len(top)):
            axis.text(column, row, int(matrix.iloc[row, column]), ha="center", va="center", fontsize=8)
    axis.set_title("Kỹ năng đồng xuất hiện trong tin tuyển dụng", loc="left", fontsize=18, pad=20)
    figure.colorbar(image, ax=axis, shrink=0.75, label="Số tin")
    figure.tight_layout()
    figure.savefig(FIGURE_DIR / "vietnam_it_skill_cooccurrence.png", dpi=200, bbox_inches="tight", facecolor=BG)
    plt.close(figure)


def save_excel(data: pd.DataFrame, excluded: pd.DataFrame, skills: Counter, pairs: Counter) -> None:
    with pd.ExcelWriter(EXCEL_FILE, engine="openpyxl") as writer:
        data.to_excel(writer, sheet_name="jobs_clean", index=False)
        excluded.to_excel(writer, sheet_name="excluded_jobs", index=False)
        data["role_group"].value_counts().rename_axis("role").reset_index(name="job_count").to_excel(writer, sheet_name="roles", index=False)
        data["location_clean"].value_counts().rename_axis("location").reset_index(name="job_count").to_excel(writer, sheet_name="locations", index=False)
        pd.DataFrame(skills.most_common(), columns=["skill", "job_count"]).to_excel(writer, sheet_name="skills", index=False)
        pd.DataFrame([(a, b, n) for (a, b), n in pairs.most_common()], columns=["skill_1", "skill_2", "job_count"]).to_excel(writer, sheet_name="skill_pairs", index=False)


def write_report(data: pd.DataFrame, excluded: pd.DataFrame, skills: Counter, pairs: Counter) -> None:
    salary = data["salary_mid_million"].dropna()
    hanoi = int((data["location_clean"] == "Hà Nội").sum())
    hcm = int((data["location_clean"] == "TP.HCM").sum())
    junior = int(data["experience_group"].isin(["Không yêu cầu/<1 năm", "1 năm", "2–3 năm"]).sum())
    top_role, top_role_count = data["role_group"].value_counts().index[0], data["role_group"].value_counts().iloc[0]
    top_skill, top_skill_count = skills.most_common(1)[0]
    (pair_a, pair_b), pair_count = pairs.most_common(1)[0]

    report = f"""# Báo cáo thị trường việc làm IT Việt Nam

## Dữ liệu

- Nguồn: VietJobs qua Hugging Face API.
- Dữ liệu gốc: 48.092 tin tại Việt Nam, tháng 7–10/2025.
- Category IT ban đầu: **{len(data) + len(excluded):,} tin**.
- Mẫu phân tích sau kiểm tra phạm vi: **{len(data):,} tin IT hợp lệ**.
- Loại khỏi phân tích: **{len(excluded):,} tin** có chức danh quá mơ hồ hoặc ngoài lõi IT.
- API không yêu cầu đăng nhập hoặc API key.

## Dashboard

![Dashboard](figures/vietnam_it_job_dashboard.png)

## Bốn insight quan trọng

![Insights](figures/vietnam_it_job_insights.png)

1. **Tập trung địa lý:** Hà Nội và TP.HCM có {hanoi + hcm:,} tin, chiếm {(hanoi + hcm) / len(data):.1%} mẫu.
2. **Cơ hội cho người ít kinh nghiệm:** {junior:,} tin ({junior / len(data):.1%}) yêu cầu từ 0–3 năm.
3. **Lương:** {len(salary):,} tin công khai lương; trung vị khoảng {salary.median():.0f} triệu đồng/tháng.
4. **Kỹ năng nền tảng:** {top_skill} xuất hiện nhiều nhất ({top_skill_count} tin); cặp phổ biến nhất là {pair_a} + {pair_b} ({pair_count} tin).

## Insight mở rộng

- Nhóm nghề lớn nhất là **{top_role}**, với {top_role_count} tin ({top_role_count / len(data):.1%}).
- Hai trung tâm tuyển dụng chính là Hà Nội và TP.HCM; cơ hội tại địa phương khác còn tương đối nhỏ.
- Nhà tuyển dụng thường yêu cầu một bộ kỹ năng kết hợp, không chỉ một ngôn ngữ lập trình đơn lẻ.
- Câu ghi nhớ: **“Hai thành phố – 0 đến 3 năm – {top_skill} – {salary.median():.0f} triệu.”**

## Ma trận kỹ năng

![Skill heatmap](figures/vietnam_it_skill_cooccurrence.png)

## Hạn chế

Dữ liệu chỉ phản ánh giai đoạn tháng 7–10/2025, không có tên công ty và ngày đăng của từng tin. Các chức danh mơ hồ hoặc ngoài phạm vi như văn phòng, phụ bếp, in ấn và CNC được lưu riêng trong sheet `excluded_jobs`, không đưa vào figures. Vì vậy báo cáo không dùng để kết luận xu hướng nhiều năm hoặc xếp hạng doanh nghiệp.
"""
    REPORT_FILE.write_text(report, encoding="utf-8")


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.titleweight": "bold"})

    all_data = pd.read_csv(INPUT_FILE)
    excluded = all_data[all_data["role_group"] == "Loại khỏi phân tích"].copy()
    data = all_data[all_data["role_group"] != "Loại khỏi phân tích"].copy()
    skills = count_skills(data)
    pairs = count_skill_pairs(data)

    save_excel(data, excluded, skills, pairs)
    draw_dashboard(data, skills)
    draw_insights(data, pairs)
    draw_skill_heatmap(data, skills)
    write_report(data, excluded, skills, pairs)

    print("Analyzed jobs:", len(data))
    print("Excluded jobs:", len(excluded))
    print("Report:", REPORT_FILE)


if __name__ == "__main__":
    main()
