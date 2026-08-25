"""Bước 1: lấy dữ liệu việc làm IT Việt Nam từ VietJobs."""

import json
from pathlib import Path

import pandas as pd
import requests


# 1. KHAI BÁO
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

ROWS_API = "https://datasets-server.huggingface.co/rows"
CSV_URL = "https://huggingface.co/datasets/dinhieufam/VietJobs/resolve/main/VietJobs.csv"
IT_CATEGORY = "công_nghệ_thông_tin_kỹ_thuật_số"


def download_csv(url: str, output: Path) -> None:
    """Tải file lớn theo từng phần nhỏ."""
    with requests.get(url, stream=True, timeout=180) as response:
        response.raise_for_status()
        with output.open("wb") as file:
            for chunk in response.iter_content(1024 * 1024):
                file.write(chunk)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # 2. GỌI API: lưu 5 dòng JSON minh họa
    sample = requests.get(
        ROWS_API,
        params={
            "dataset": "dinhieufam/VietJobs",
            "config": "default",
            "split": "train",
            "offset": 0,
            "length": 5,
        },
        timeout=30,
    )
    sample.raise_for_status()
    (RAW_DIR / "vietjobs_api_sample.json").write_text(
        json.dumps(sample.json(), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 3. TẢI CSV: nhanh hơn gọi API 481 lần
    csv_file = RAW_DIR / "VietJobs.csv"
    download_csv(CSV_URL, csv_file)
    jobs = pd.read_csv(csv_file)

    # 4. LỌC VÀ LƯU: chỉ giữ lĩnh vực IT
    it_jobs = jobs[jobs["category"] == IT_CATEGORY].drop_duplicates()
    output = RAW_DIR / "vietnam_it_jobs_raw.csv"
    it_jobs.to_csv(output, index=False, encoding="utf-8-sig")

    print("API status:", sample.status_code)
    print("All jobs:", len(jobs))
    print("IT jobs:", len(it_jobs))
    print("Saved:", output)


if __name__ == "__main__":
    main()
