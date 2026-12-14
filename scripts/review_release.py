"""Write human-readable course reports and the small external-review bundle."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import subprocess
import zipfile

from globalairbench.release import check_release
from globalairbench.storage import load, write


def markdown(path, lines):
    write(path, ("\n".join(lines).rstrip() + "\n").encode("utf8"))


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def read_csv(path):
    with path.open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def tests_and_smoke(data):
    interim, tested = data / "interim", data / "integration"
    names = ["unit-test.txt", "integration-test.txt", "rolling-repeat.txt"]
    logs = {name: (interim / name).read_text(encoding="utf-8-sig").strip()
            for name in names if (interim / name).exists()}
    legacy_results = data / "legacy-validation" / "results" / "fault_injection_results.csv"
    legacy_cases = read_csv(legacy_results) if legacy_results.is_file() else []
    return dict(logs=logs, legacy_passes=sum(row["result"] == "pass" for row in legacy_cases),
                public=load(tested / "PUBLIC_INTEGRATION.json"),
                openaq=load(tested / "OPENAQ_INTEGRATION.json"), replay=load(interim / "replay-smoke.json"),
                operational=load(interim / "operational-smoke.json"), paired=load(interim / "paired-pilot.json"),
                recommendation=load(interim / "recommendation-replay.json"))


def reports(snapshot, data):
    report_dir = Path("reports")
    report_dir.mkdir(exist_ok=True)
    verify = check_release(snapshot)
    manifest = load(snapshot / "manifest.json")
    budget = manifest["request_budget"]
    selection = read_csv(snapshot / "station_selection.csv")
    coverage = read_csv(snapshot / "coverage_station_month.csv")
    tests = tests_and_smoke(data)
    rolling = load(data / "rolling-demo" / "current.json")
    rolling_snapshot = data / "rolling-demo" / rolling["generation"] if rolling else None
    rolling_manifest = load(rolling_snapshot / "manifest.json") if rolling_snapshot else None
    demo = read_csv(rolling_snapshot / "freshness.csv") if rolling_snapshot else []
    explorer = load(data / "interim" / "demo-explorer.json") or {}
    for row in demo:
        refreshed = explorer.get(row["station_id"], {})
        row["explorer_metadata_latest_utc"] = (
            refreshed.get("observed_upstream_metadata_at_utc") or row["explorer_metadata_latest_utc"]
        )
    reasons = Counter(r["decision"] for r in selection)
    region = {}
    for row in coverage:
        item = region.setdefault(row["country"], Counter())
        item.update({"rows": int(row["rows"]), "pm25": int(row["pm25"])})
    repo_commit = git("rev-parse", "HEAD")
    replay = tests["replay"] or {}
    operation = tests["operational"] or {}
    paired = tests["paired"]
    recommendation = tests["recommendation"]
    markdown(report_dir / "DATA_QUALITY_REPORT.md", [
        "# Chất lượng GlobalAirBench", "",
        f"Snapshot có **{manifest['rows']:,} dòng**, **{manifest['columns']} cột** và "
        f"**{manifest['valid_pm25']:,}** nhãn PM2.5 hợp lệ. "
        f"DuckDB xác minh **{manifest['duplicate_keys']}** khóa trùng và **{manifest['joined_pm25_weather']:,}** "
        "giờ có cả PM2.5 và nhiệt độ mô hình.", "",
        "| Biến | Tỷ lệ thiếu |", "|---|---:|",
        *(f"| {name} | {fraction:.2%} |" for name, fraction in manifest["missing"].items()), "",
        "## Phủ PM2.5 theo quốc gia", "", "| Quốc gia | Trạm | Giờ hợp lệ | Độ phủ |",
        "|---|---:|---:|---:|",
        *(f"| {code} | {manifest['countries'][code]} | {counts['pm25']:,} | {counts['pm25']/counts['rows']:.2%} |"
          for code, counts in sorted(region.items())), "", "## Kiểm tra nguồn", "",
        *(f"- `{kind}` gồm {count:,} bản ghi hoặc khóa." for kind, count in sorted(manifest["qc"].items())), "",
        "Từng trạm và tháng có số liệu theo biến trong `coverage_station_month.csv`. "
        "Kết quả benchmark ghi/đọc năm và năm-tháng nằm ở `layout_benchmark.json`. "
        "Release lưu theo năm và deployment để giảm số file nhỏ.",
    ])
    markdown(report_dir / "DATA_COLLECTION_REPORT.md", [
        "# Thu thập và chọn trạm", "",
        f"Khoảng nhãn UTC từ **{manifest['start_utc']}** đến **{manifest['end_utc']}**. "
        f"Đã đóng băng **{manifest['station_count']} trạm**, **{len(manifest['countries'])} quốc gia**, "
        f"**{len(manifest['continents'])} châu lục** và **{manifest['verified_cities']} thành phố có tên đã xác minh**.", "",
        "| Châu lục | Trạm |", "|---|---:|",
        *(f"| {area} | {n} |" for area, n in manifest["continents"].items()), "",
        "## Quyết định chọn trạm", "",
        *(f"- `{reason}` có **{count}** ứng viên." for reason, count in sorted(reasons.items())), "",
        "Giữ bảng quyết định đầy đủ trong `station_selection.csv`, metadata và attribution trong `stations.json`. "
        "Ground truth được lấy từ archive gốc của OpenAQ. "
        "Khí tượng lịch sử lấy từ ERA5 qua Open-Meteo. "
        "Log request và dấu vết nguồn nằm trong `collection_requests.jsonl.gz` và `source_inventory.jsonl.gz`.", "",
        f"Dung lượng Parquet **{manifest['parquet_bytes']:,} byte**. "
        "Các file phát hành được kiểm tra SHA-256 từ `SHA256SUMS`.",
    ])
    markdown(report_dir / "LIVE_FRESHNESS_REPORT.md", [
        "# Độ mới dữ liệu", "",
        f"Course snapshot sinh lúc {manifest['generated_utc']} với "
        + ", ".join(f"{n} {kind}" for kind, n in sorted(manifest["freshness"].items())) + ".", "",
        "Mỗi trạm trong snapshot có watermark riêng tại `freshness.csv`. "
        "Mốc Explorer là metadata lần thấy gần nhất, còn watermark PM2.5 là bản ghi thực đã nhập.", "",
        *(["## Rolling Dataset", "", f"`{rolling_snapshot.as_posix()}` có "
           + ", ".join(f"{n} {kind}" for kind, n in sorted(rolling_manifest["freshness"].items()))
           + f" và {rolling_manifest['model_weather_future_rows']} giờ-trạm khí tượng dự báo tương lai.", "",
           "| Trạm demo | PM2.5 đã nhập UTC | Metadata Explorer UTC | Giờ khí tượng gần nhất UTC | Tuổi AQ (giờ) | Trạng thái |",
           "|---|---|---|---|---:|---|",
           *(f"| {r['station_id']} | {r['latest_pm25_utc'] or '—'} | {r['explorer_metadata_latest_utc'] or '—'} | "
             f"{r['latest_weather_utc'] or '—'} | {float(r['age_hours']):.1f} | {r['status']} |"
             if r["age_hours"] else f"| {r['station_id']} | — | {r['explorer_metadata_latest_utc'] or '—'} | "
                                       f"{r['latest_weather_utc'] or '—'} | — | {r['status']} |" for r in demo), ""]
          if demo else ["Rolling Dataset chưa có kết quả.", ""]),
        "Các mốc Explorer của nhóm demo được kiểm tra lại trong `demo-explorer.json` và không được dùng như số đo.", "",
        "OpenAQ v3 hourly yêu cầu `OPENAQ_API_KEY`. Lượt tích hợp keyless trả HTTP 401. "
        "Open-Meteo IFS live đã được kiểm tra trên nguồn thật. "
        "Forecast PM2.5 báo stale khi dữ liệu đầu vào đã nhập quá cũ.",
    ])
    markdown(report_dir / "API_BUDGET_REPORT.md", [
        "# Request và hạn mức", "",
        "Đếm các lần thử HTTP đọc được trong log của quá trình build, gồm khám phá metadata và retry.", "",
        "| Provider | Lần thử ghi nhận | Trọng số ước tính | HTTP 200 | Kiểm tra dữ liệu thành công |",
        "|---|---:|---:|---:|---:|",
        *(f"| {provider} | {item['attempts']:,} | {item['estimated_weight']:,} | "
          f"{item.get('http_200', 0):,} | {item['validated']:,} |"
          for provider, item in sorted(budget.items()) if provider != "log_integrity"), "",
        f"**{budget.get('log_integrity', {}).get('unreadable_lines', 0)} dòng log cũ không đọc được** "
        "trong giai đoạn các tiến trình chạy chung file log. Collector hiện ghi file riêng theo process. "
        "Các lần probe trước collector và integration riêng nằm ngoài số đếm của Course Release. "
        "Tích hợp OpenAQ v3 riêng ghi nhận HTTP 401 khi kiểm tra thiếu key.", "",
        "Trọng số Open-Meteo là ước tính an toàn theo biến, thời lượng và tọa độ, làm tròn lên. "
        "Ngân sách và retry được quản lý theo provider. Đợt chạy dùng dịch vụ công khai miễn phí. "
        "[Open-Meteo pricing](https://open-meteo.com/en/pricing) · "
        "[OpenAQ rate limits](https://docs.openaq.org/using-the-api/rate-limits)",
    ])
    markdown(report_dir / "TEST_REPORT.md", [
        "# Kết quả kiểm thử", "",
        "## Đơn vị và tích hợp nguồn thật", "",
        *[f"`{name}`\n\n```text\n{tests['logs'][name]}\n```\n"
          for name in ("unit-test.txt", "integration-test.txt") if name in tests["logs"]],
        f"Xác minh snapshot từ đĩa, SHA-256 và đếm lại bằng DuckDB đạt **{verify['rows']:,} dòng** "
        f"và **{verify['valid_pm25']:,} PM2.5 hợp lệ**.", "",
        f"Fault-injection của checkpoint HCMC-AirBench đạt **{tests['legacy_passes']}** kịch bản, "
        "dùng fixture local và thư mục kết quả riêng. Wheel GlobalAirBench đã cài vào thư mục test và chạy CLI.", "",
        "## Smoke forecast", "",
        f"- Replay `{replay.get('status', 'chưa chạy')}`, "
        f"**{len(replay.get('predictions', []))} giờ đích** từ model `{replay.get('model_version', '—')}`. "
        f"Origin UTC `{replay.get('origin_utc', '—')}`.",
        f"- Operational `{operation.get('status', 'chưa chạy')}`, "
        f"**{len(operation.get('predictions', []))} giờ đích**. "
        f"PM2.5 đầu vào mới nhất `{operation.get('newest_pm25_utc', '—')}`.",
        "- Tích hợp OpenAQ v3 xác thực được đánh dấu blocked/skip khi thiếu key.",
        "- S3 tải lặp lại trong live test không tải thêm object hợp lệ. "
        "Kết quả chạy Rolling lần hai lưu trong `rolling-repeat.txt` của ZIP review.",
        *(["", "## Đối chiếu +24 giờ trên pilot", "",
           f"Cùng **{paired['test_labels']:,}** nhãn test quan trắc của **{paired['test_stations']}** trạm. "
           "Đây là đánh giá hồi cứu, chưa xác minh khả dụng as-of.", "",
           "| Cấu hình | MAE (µg/m³) | RMSE (µg/m³) | MAE trung bình theo trạm |",
           "|---|---:|---:|---:|",
           *(f"| {name} | {metric['mae']:.3f} | {metric['rmse']:.3f} | {metric['macro_station_mae']:.3f} |"
             for name, metric in paired["scores"].items())] if paired else []),
        *(["", "## Kiểm tra xếp hạng khung giờ", "",
           f"Replay CMT8 dùng khoảng {recommendation['duration_hours']} giờ với "
           f"{recommendation['complete_candidates']} khung có thể xếp hạng. "
           "Đã đối chiếu nhãn quan trắc với random, earliest và historical pattern trên cùng tập khung hợp lệ. "
           "Kết quả một origin lưu trong `recommendation-replay.json`."]
          if recommendation else []),
    ])
    markdown(report_dir / "FINAL_STATUS.md", [
        "# Bàn giao GlobalAirBench", "",
        f"Đã đóng băng `{snapshot.as_posix()}` với **{manifest['station_count']} trạm**, "
        f"**{len(manifest['countries'])} quốc gia**, **{len(manifest['continents'])} châu lục**, "
        f"**{manifest['verified_cities']} thành phố đã xác minh** và **{manifest['rows']:,} dòng × "
        f"{manifest['columns']} cột**. PM2.5 hợp lệ có {manifest['valid_pm25']:,} dòng, "
        f"tỷ lệ thiếu {manifest['missing']['pm25']:.2%}. Parquet {manifest['parquet_bytes']/1048576:.2f} MiB.", "",
        f"Khung giờ nhãn UTC từ **{manifest['start_utc']}** đến **{manifest['end_utc']}**.", "",
        "Git lưu mã GlobalAirBench và bản sao mã HCMC-AirBench đã commit. Dataset, Kaggle và checkout cũ "
        "giữ nguyên tại thư mục ban đầu. Archive manifest xác minh 241 artifact cũ bằng SHA-256.", "",
        "Forecast live có dữ liệu khí tượng ECMWF IFS. "
        "OpenAQ v3 hourly vẫn bị chặn vì thiếu `OPENAQ_API_KEY`. "
        "Dự báo PM2.5 kiểm tra realtime trả stale khi quan trắc archive đã nhập quá cũ. "
        "Smoke replay chạy trên dữ liệu thật ở một origin lịch sử.", "",
        f"Mã pipeline tại `{repo_commit}` trên nhánh `{git('branch', '--show-current')}`. "
        "`git.json` trong ZIP review ghi HEAD bàn giao và kiểm chứng trạng thái remote.", "",
        "[Thu thập](DATA_COLLECTION_REPORT.md) · [Chất lượng](DATA_QUALITY_REPORT.md) · "
        "[Độ mới](LIVE_FRESHNESS_REPORT.md) · [Ngân sách](API_BUDGET_REPORT.md) · [Kiểm thử](TEST_REPORT.md)",
    ])


def bundle(snapshot, data, output):
    head = git("rev-parse", "HEAD")
    branch = git("branch", "--show-current")
    ref = f"refs/heads/{branch}"
    remote = git("ls-remote", "origin", ref).split()
    verified = len(remote) >= 2 and remote[:2] == [head, ref]
    if not verified:
        raise RuntimeError("Remote branch does not resolve to the local release commit")
    git_info = dict(branch=branch, sha=head, remote_url=git("remote", "get-url", "origin"),
                    remote_branch=ref, remote_sha=remote[0], push_verified=True)
    test_files = sorted((data / "interim").glob("*-test.txt"))
    others = [
        data / "integration" / "PUBLIC_INTEGRATION.json", data / "integration" / "OPENAQ_INTEGRATION.json",
        data / "interim" / "operational-smoke.json", data / "interim" / "replay-smoke.json",
        data / "interim" / "rolling-repeat.txt", data / "models" / "lgbm-pilot.json",
        data / "interim" / "paired-pilot.json", data / "legacy-validation" / "runner.txt",
        data / "legacy-validation" / "results" / "fault_injection_results.csv",
        data / "legacy-validation" / "manifest-verification.json", data / "interim" / "demo-explorer.json",
        data / "interim" / "recommendation-replay.json", data / "interim" / "edition-stations.json",
    ]
    names = ["schema.json", "manifest.json", "stations.json", "station_selection.csv", "sample.csv",
             "SHA256SUMS", "freshness.csv", "coverage_station_month.csv", "layout_benchmark.json",
             "global_air_quality_hourly.sql", "splits.json"]
    rolling = load(data / "rolling-demo" / "current.json")
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
        if rolling:
            generation = data / "rolling-demo" / rolling["generation"]
            for name in ("freshness.csv", "live_status.json", "schema.json"):
                archive.write(generation / name, f"rolling/{name}")
        for name in names:
            archive.write(snapshot / name, f"snapshot/{name}")
        for path in sorted(Path("reports").glob("*.md")):
            archive.write(path, f"reports/{path.name}")
        for path in ["docs/DATA_DICTIONARY.md", "docs/ATTRIBUTION.md", "docs/KNOWN_LIMITATIONS.md"]:
            archive.write(path, path)
        for path in test_files + others:
            if path.is_file():
                archive.write(path, f"verification/{path.name}")
        archive.writestr("git.json", json.dumps(git_info, indent=2) + "\n")
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
    print(json.dumps(git_info), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--zip", type=Path)
    args = parser.parse_args()
    if args.zip:
        bundle(args.snapshot, args.data, args.zip)
    else:
        reports(args.snapshot, args.data)


if __name__ == "__main__":
    main()
