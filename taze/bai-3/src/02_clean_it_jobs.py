"""Bước 2: làm sạch dữ liệu việc làm IT Việt Nam."""

import ast
import csv
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
INPUT_FILE = ROOT / "data" / "raw" / "vietnam_it_jobs_raw.csv"
SKILLS_FILE = ROOT / "config" / "skills.csv"
OUTPUT_FILE = ROOT / "data" / "processed" / "vietnam_it_jobs_clean.csv"


def parse_list(value) -> list[str]:
    """Đổi chuỗi "['Python', 'SQL']" thành list."""
    if pd.isna(value) or not str(value).strip():
        return []
    try:
        result = ast.literal_eval(str(value))
        return result if isinstance(result, list) else [str(result)]
    except (ValueError, SyntaxError):
        return [str(value)]


def clean_location(value: str) -> str:
    text = str(value).strip().lower()
    if any(word in text for word in ["hà nội", "hà đông", "cầu giấy", "bắc từ liêm"]):
        return "Hà Nội"
    if any(word in text for word in ["hồ chí minh", "thủ đức", "bình chánh", "tp hcm", "quận 1"]):
        return "TP.HCM"
    if "đà nẵng" in text:
        return "Đà Nẵng"
    if "hải phòng" in text:
        return "Hải Phòng"
    if not text or text == "nan":
        return "Không rõ"
    return str(value).title()


def clean_contract(value: str) -> str:
    text = str(value).lower()
    if "thực tập" in text:
        return "Thực tập"
    if "bán thời gian" in text:
        return "Bán thời gian"
    if "toàn thời gian" in text:
        return "Toàn thời gian"
    return "Khác"


def clean_experience(value: str) -> str:
    text = str(value).lower()
    if "không yêu cầu" in text or "6 tháng" in text:
        return "Không yêu cầu/<1 năm"
    match = re.search(r"(\d+)", text)
    years = int(match.group(1)) if match else 0
    if years <= 1:
        return "1 năm"
    if years <= 3:
        return "2–3 năm"
    return "4+ năm"


def classify_role(title: str) -> str:
    """Phân loại chức danh bằng các từ khóa dễ hiểu."""
    rules = [
        ("Data/AI/BI", r"\bAI\b|machine learning|data scientist|data science|data analyst|data engineer|"
                       r"data platform|phân tích dữ liệu|kỹ sư dữ liệu|kiến trúc sư dữ liệu|"
                       r"gán nhãn dữ liệu|business intelligence|\bBI\b|MLOps|\bDE\b"),
        ("QA/Testing", r"\bQA\b|tester|testing|kiểm thử|quality assurance|test lead|"
                       r"đảm bảo chất lượng|kiểm soát chất lượng|người kiểm tra|thử nghiệm|"
                       r"kiểm soát.*(unity|godot|unreal)|\bPQA\b|\bQC\b"),
        ("Cybersecurity", r"security|cyber|an ninh|an toàn thông tin|bảo mật|redteam|\bSOC\b|pentest"),
        ("IT Management/Architecture", r"chief technology officer|\bCTO\b|giám đốc công nghệ|"
                                       r"trưởng (nhóm|bộ phận|phòng).*(IT|CNTT|công nghệ|kỹ thuật)|"
                                       r"kiến trúc sư (ứng dụng|web|giải pháp)|architect|achitect|"
                                       r"tech lead|lãnh đạo kỹ thuật|quản lý kĩ thuật|quản lý kỹ thuật|"
                                       r"giải pháp CNTT|dịch vụ CNTT"),
        ("Cloud/DevOps/System", r"devops|cloud|system|hệ thống|network|mạng|infrastructure|"
                                r"database administrator|\bDBA\b|site reliability|\bSRE\b|VoIP|server"),
        ("Product/BA/Project", r"business analyst|product owner|product manager|project manager|"
                               r"quản lý dự án|giám đốc dự án|scrum master|phân tích nghiệp vụ|"
                               r"chủ sở hữu sản phẩm|phát triển sản phẩm|quản lý sản phẩm|giám đốc sản phẩm|"
                               r"trưởng phòng dự án|agile coach|\bBA\b|\bPMO\b|\bBRSE\b"),
        ("IT Support/Operations", r"support|helpdesk|service desk|nhân viên IT|kỹ thuật viên|IT officer|"
                                  r"IT executive|kỹ thuật máy tính|kỹ thuật IT|vận hành ứng dụng|"
                                  r"công nghệ thông tin|quản trị web|giám sát camera|sửa máy tính|"
                                  r"phần cứng|tin học|viễn thông|hỗ trợ phần mềm|kỹ thuật triển khai"),
        ("IT Sales/Consulting", r"kinh doanh|sales|sale|bán hàng|telesales|account manager|quản lý tài khoản|"
                                r"phát triển kinh doanh|phát triển thị trường|tư vấn (phần mềm|website|giải pháp)|"
                                r"business development"),
        ("ERP/Implementation", r"triển khai phần mềm|\bERP\b|\bSAP\b|\bCRM\b|\bOdoo\b|solution architect|"
                               r"kiến trúc sư giải pháp|chuyển đổi số|digital transformation"),
        ("UI/UX & Web Design", r"ui.?ux|user experience|user interface|ux writer|"
                               r"thiết kế (website|web)|web designer"),
        ("Game/2D/3D/Animation", r"game designer|game artist|\bgame\b|\bVFX\b|\b2D\b|\b3D\b|"
                                 r"animation|animator|artist|diễn hoạt|hoạt hình|webtoon"),
        ("Graphic Design & Digital Media", r"thiết kế (đồ họa|đồ hoạ|đa phương tiện|hình ảnh)|"
                                           r"graphic|designer|\bdesign\b|video editor|minh họa|"
                                           r"media|photo editor|quay dựng"),
        ("Software Development", r"developer|engineer|programmer|lập trình|software|front.?end|back.?end|"
                                  r"full.?stack|mobile|android|ios|java|php|\.net|nhà phát triển|"
                                  r"phát triển phần mềm|kỹ sư|technical lead|\bDEV\b|angular|SaaS|nhúng"),
    ]
    for group, pattern in rules:
        if re.search(pattern, str(title), re.IGNORECASE):
            return group
    return "Loại khỏi phân tích"


def load_skill_patterns() -> list[tuple[str, re.Pattern]]:
    patterns = []
    with SKILLS_FILE.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            patterns.append((row["skill"], re.compile(row["pattern"], re.IGNORECASE)))
    return patterns


def extract_skills(text: str, patterns) -> str:
    skills = [name for name, pattern in patterns if pattern.search(text)]
    return "; ".join(skills) if skills else "Không xác định"


def main() -> None:
    data = pd.read_csv(INPUT_FILE).drop_duplicates().copy()

    data["location_clean"] = data["location"].map(clean_location)
    data["contract_group"] = data["contract_type"].map(clean_contract)
    data["experience_group"] = data["experience_required"].map(clean_experience)
    data["role_group"] = data["job_title"].map(classify_role)

    data["salary_min"] = pd.to_numeric(data["salary_min"], errors="coerce")
    data["salary_max"] = pd.to_numeric(data["salary_max"], errors="coerce")
    data["salary_mid_million"] = (data["salary_min"] + data["salary_max"]) / 2
    data.loc[data["salary_mid_million"] <= 0, "salary_mid_million"] = pd.NA

    technical = data["technical_skills"].map(lambda value: " ".join(parse_list(value)))
    text = data["job_title"].fillna("") + " " + technical + " " + data["requirements_text"].fillna("")
    patterns = load_skill_patterns()
    data["skills"] = [extract_skills(value, patterns) for value in text]

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("Input rows:", len(pd.read_csv(INPUT_FILE)))
    print("Clean rows:", len(data))
    print("Saved:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
