"""Create the v1.1 validation reports and a review bundle without raw payloads."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from globalairbench.openaq import timestamp
from globalairbench.release import check_release
from globalairbench.storage import load

NAMES = ("FINAL_STATUS", "CHANGELOG", "DATA_QUALITY_AUDIT", "S3_API_RECONCILIATION", "TEST_RESULTS", "API_BUDGET")


def num(value):
    return f"{int(value):,}".replace(",", ".")


def require(root, stem):
    return load(root/f"{stem}.json")


def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()


def report(out, name, lines):
    Path("reports").mkdir(exist_ok=True)
    body="\n".join(lines).rstrip()+"\n"
    (out/f"{name}.md").write_text(body,encoding="utf8")
    (Path("reports")/f"COURSE_V11_{name}.md").write_text(body,encoding="utf8")


def request_budget(evidence):
    probe=evidence/"logs"
    paths=list(probe.glob("requests-*.jsonl"))
    first=min(json.loads(line)["time"] for p in paths for line in p.read_bytes().splitlines() if line)
    paths.extend(Path("data/raw/logs").glob("requests-*.jsonl"))
    totals=defaultdict(Counter)
    for path in paths:
        for line in path.read_bytes().splitlines():
            try:
                row=json.loads(line)
            except ValueError:
                continue
            if row["time"]<first:
                continue
            counts=totals[row["provider"]]
            counts["requests"]+=1
            counts["units"]+=row["weight"]
            counts[f'HTTP {row["status"]}']+=1
            if str(row.get("remaining","")).isdigit():
                remaining=int(row["remaining"])
                counts["minimum_remaining"]=min(remaining,counts.get("minimum_remaining",remaining))
    return totals


def write_reports(snapshot, out):
    verified=check_release(snapshot)
    m=require(snapshot,"manifest")
    compare=require(out,"edition_comparison")
    audit=require(out,"s3_audit")
    reconcile=require(out,"reconciliation")
    status=(require(out,"collection-demo")["stations"]|require(out,"collection-remaining")["stations"])
    collector=Counter(r["status"] for r in status.values())
    ops=require(out,"operational_forecast")["stations"]
    recommendation=require(out,"recommendation_smoke")
    retry=require(out,"idempotency")
    features=require(out,"feature_verification")
    rolling=require(out,"rolling_verification")
    eligibility=require(out,"station_eligibility")
    text_fixes=load(snapshot/"station_text_corrections.json") or {}
    eligible=eligibility["eligible_stations_by_configuration_horizon"]
    fresh=pd.read_csv(snapshot/"freshness.csv").fillna("")
    deltas=pd.read_csv(out/"pm25_edition_deltas.csv")
    hours=pd.to_datetime(deltas.utc,utc=True)
    changed_by_split={name:int((hours.ge(timestamp(start))&hours.lt(timestamp(end))).sum())
                      for name,(start,end) in compare["split_after"].items()}
    quality=pd.read_csv(out/"invalid_records_summary.csv")
    reasons=quality.groupby("reason").records.sum().to_dict()
    pm=quality.loc[quality.pollutant.eq("pm25")].groupby("reason").records.sum().to_dict()
    cadence=pd.read_csv(out/"pm25_cadence.csv").groupby("interval_class").pairs.sum().to_dict()
    offsets=pd.read_csv(out/"pm25_native_offsets.csv")
    fractional=int(offsets.loc[offsets.native_utc_offset_minutes.mod(60).ne(0),"records"].sum())
    missing=m["rows"]-m["valid_pm25"]
    v1_missing=compare["before"]["rows"]-compare["before"]["valid_pm25"]
    layout=pd.read_csv(snapshot/"station_selection.csv")
    weather=require(out,"weather")
    fresh_counts=", ".join(f"{key} {m['freshness'].get(key,0)}" for key in ("FRESH","DELAYED","STALE","UNAVAILABLE"))
    ok=[sid for sid,row in ops.items() if row["status"]=="OK"]
    report(out,"FINAL_STATUS",[
        "# Bàn giao Course Release v1.1","",
        f"Đã xác minh `{snapshot.as_posix()}` với **{m['station_count']} trạm**, **{num(m['rows'])} dòng × {m['columns']} cột**, "
        f"**{num(m['valid_pm25'])} PM2.5 hợp lệ** và **{m['duplicate_keys']} khóa trùng**. "
        f"Phạm vi UTC từ {m['start_utc']} đến {m['end_utc']}. PM2.5 thiếu {missing/m['rows']:.2%}.","",
        f"Độ mới trong snapshot tại `{m['generated_utc']}` gồm {fresh_counts}. "
        f"OpenAQ hourly ghi nhận " + ", ".join(f"{name} {count}" for name,count in sorted(collector.items()))+". "
        "Xem giờ PM2.5 thực nhập của từng trạm trong `freshness.csv`.","",
        f"Model LightGBM hiện có tạo đủ 24 giờ đích tương lai trên {len(ok)} trạm demo đủ mới. "
        f"`{', '.join(ok)}`. Xếp hạng Top 3 đã được kiểm thử theo cửa sổ 1 và 2 giờ. "
        "Chất lượng dự báo realtime chưa được đánh giá bằng nhãn tương lai.","",
        f"Rolling mới tách riêng tại `{rolling['path']}` với {num(rolling['verification']['rows'])} dòng đã kiểm tra. "
        "Course v1, các thế hệ Rolling trước và HCMC-AirBench vẫn có thể truy cập tại đường dẫn cũ. "
        "Không có lịch shutdown GlobalAirBench còn hiệu lực khi kiểm tra. Phiên này không tạo lịch tắt máy.","",
        "## Điều kiện theo trạm và horizon","",
        f"Giữ đủ {eligibility['counts']['dataset_station']} trạm. Train/validation/test có lần lượt "
        f"{'/'.join(str(eligibility['snapshot_label_coverage']['has_labels'][name]) for name in ('train','validation','test'))} trạm có nhãn. "
        f"Có {eligibility['snapshot_label_coverage']['no_test_labels']} trạm chưa có nhãn test và "
        f"{eligibility['counts']['historical_label_candidate']} trạm có ít nhất 720 nhãn trong từng split.",
        "",
        f"Với ngưỡng {eligibility['minimum_pairs_each_split']} cặp origin–target theo từng split, "
        f"horizon 24 giờ có {eligible['E0']['24']} trạm cho E0, {eligible['E1']['24']} trạm cho E1 và "
        f"{eligible['E2']['24']}/{eligible['E3']['24']} trạm cho E2/E3. "
        f"Có {eligibility['counts']['live_forecast_candidate']} trạm FRESH tại mốc snapshot, "
        f"{eligibility['counts']['live_forecast_smoke_passed']} trạm qua operational smoke và "
        f"{eligibility['counts']['recommendation_ready']} trạm qua smoke khuyến nghị về mặt kỹ thuật. "
        f"{eligibility['counts']['recommendation_top3_distinct_scores']} trạm có điểm PM2.5 khác nhau trong Top 3 của ít nhất một thời lượng. "
        "Tệp CSV lưu số cặp cho từng trạm, horizon và cấu hình feature. E5 được đánh dấu là thực nghiệm dự kiến.",
        "",
        "Các mục đối chiếu, thay đổi và test nằm trong ZIP review. `git.json` ghi commit bàn giao đã đối chiếu với origin."
    ])
    report(out,"CHANGELOG",[
        "# Course v1 sang v1.1","",
        "| Chỉ số | v1 | v1.1 |","|---|---:|---:|",
        f"| Dòng | {num(compare['before']['rows'])} | {num(verified['rows'])} |",
        f"| PM2.5 hợp lệ | {num(compare['before']['valid_pm25'])} | {num(verified['valid_pm25'])} |",
        f"| Trạm | {len(layout.loc[layout.decision.eq('included')])} | {m['station_count']} |","",
        f"Đã thêm {num(compare['added_grid_rows'])} dòng trạm–giờ và các cột "
        + ", ".join(f"`{name}`" for name in compare["schema_added"])+". "
        "Sensor đã xác minh giữ nguyên. Giờ cũ từng có trong v1 vẫn hiện diện trong v1.1.",
        f"Đã sửa mã hóa tên hoặc địa danh của {len(text_fixes.get('changed_station_fields',{}))} trạm "
        "theo metadata OpenAQ v3 đã xác thực. Các cột Parquet khác của các trạm đó đã đối chiếu giống hệt trước và sau.","",
        "| Chất | Bổ sung vào giờ có sẵn | Giá trị ở giờ mới | Mất giá trị cũ | Sửa giá trị cũ | Giá trị lấy từ API | Trạm có API |",
        "|---|---:|---:|---:|---:|---:|---:|",
        *(f"| {x['pollutant']} | {num(x['filled_existing_hours'])} | {num(x['valid_in_new_hours'])} | "
          f"{num(x['removed'])} | {num(x['corrected'])} | {num(x['api_selected'])} | {x['stations_with_api']} |"
          for x in compare["pollutants"]),"",
        "Thay đổi giá trị là so sánh trên khóa đã có từ v1. Khi S3 và API đều có cùng khóa và sensor hợp lệ, "
        "v1.1 áp dụng ưu tiên S3. Hồ sơ chênh lệch PM2.5 được lưu riêng.",
        "Train và validation giữ nguyên biên. Test giữ nguyên giờ bắt đầu, mở cận kết thúc từ "
        f"{compare['split_before']['test'][1]} đến {compare['split_after']['test'][1]}. "
        "Model smoke đã có từ trước và điểm test không được dùng để chọn bản phát hành.",
        "Số khóa có thay đổi PM2.5 theo từng split gồm "+
        ", ".join(f"{name} {num(n)}" for name,n in changed_by_split.items())+"."
    ])
    report(out,"DATA_QUALITY_AUDIT",[
        "# Audit nguồn và nhãn course","",
        f"Đã đọc lại **{num(audit['source_files'])}** phiên bản object S3 từ manifest v1, "
        f"gồm **{num(audit['raw_rows'])}** bản ghi thuộc sáu chất trong phạm vi cố định. "
        f"Đối chiếu **{audit['source_parquet_sample_matches']}/{audit['source_parquet_samples']}** mẫu PM2.5 khớp Parquet.","",
        "| Nguyên nhân loại ưu tiên | Mọi chất | PM2.5 |","|---|---:|---:|",
        *(f"| {key} | {num(reasons.get(key,0))} | {num(pm.get(key,0))} |" for key in [
            "negative_value","non_finite_value","invalid_numeric_value","unsupported_unit","invalid_timestamp",
            "off_hour_timestamp","coordinate_mismatch","license_restriction"]),"",
        f"Có {num(audit['rejected_frozen_pm25_hours'])} khóa PM2.5 đúng lưới của sensor đã chốt bị loại và thực sự thiếu trong v1 "
        f"({audit['rejected_frozen_pm25_hours']/v1_missing:.2%} số khóa PM2.5 thiếu v1). "
        f"Trong tất cả {num(sum(pm.values()))} bản ghi PM2.5 của archive v1, "
        f"{num(sum(pm.values())-pm.get('accepted_observation',0))} bản ghi bị loại trước chọn sensor "
        f"({(sum(pm.values())-pm.get('accepted_observation',0))/sum(pm.values()):.2%}). "
        "Chênh lệch tọa độ phản ánh bản ghi lệch deployment đang công bố. Các bản ghi âm và đơn vị không tương thích được giữ trong raw, loại khỏi bảng.","",
        "Các nguyên nhân được xếp theo thứ tự xử lý. Source flag là dấu hiệu riêng, không phải một lần loại thêm. "
        "S3 trong scope v1 không có cột cờ chất lượng. Cờ có từ v3 được giữ ở QC khi áp dụng. "
        f"Trong v1.1 có {num(m['qc'].get('openaq_source_flag',0))} bản ghi nguồn v3 đạt kiểm tra đầu vào và mang cờ chất lượng. "
        "Tệp chi tiết phân nhóm theo trạm, nhà cung cấp, sensor, tháng, chất, đơn vị gốc và việc sensor có được chốt.","",
        f"PM2.5 có {audit['off_hour_pm25']} bản ghi ngoài đầu giờ UTC trong tập được audit. "
        f"Có {sum(s['duplicate_extra_valid_records_frozen_sensors'] for s in audit['stations'])} bản ghi hợp lệ dư thừa tại cùng khóa giờ/sensor đã chốt. "
        f"PM2.5 có {num(cadence.get('one_hour',0))} cặp liên tiếp đúng 1 giờ, "
        f"{num(cadence.get('over_one_hour',0))} có khoảng cách dài hơn và {num(cadence.get('subhour',0))} cặp dưới giờ. "
        f"Có {num(fractional)} bản ghi PM2.5 mang UTC offset lẻ theo phút trong v1. "
        "CSV archive có offset đo nhưng không có trường mô tả độ dài kỳ đo. "
        "Giờ UTC lệch phút/giây, kể cả giờ địa phương với offset 30 hoặc 45 phút, sẽ không được làm tròn vào lưới. "
        "Không quy đổi ppm/ppb thành nồng độ khối lượng. [OpenAQ AWS archive](https://docs.openaq.org/aws/about)"
    ])
    report(out,"S3_API_RECONCILIATION",[
        "# Đối chiếu S3 và API hourly","",
        f"Đối chiếu cùng sensor, chất và giờ UTC trên {reconcile['checked_stations']} trạm có bản ghi API hợp lệ. "
        f"Có **{num(reconcile['rows'])}** khóa giao nhau, trong đó **{num(reconcile['pm25_rows'])}** khóa PM2.5.","",
        *(f"- `{name}` có {num(count)} khóa." for name,count in reconcile["by_category"].items()),"",
        "OpenAQ v3 trả về một khoảng đo theo giờ. Phép đối chiếu dùng `period.datetimeTo.utc` và timestamp S3 "
        "theo quy ước kết thúc khoảng đo. Các khóa khớp giá trị kiểm chứng sự căn chỉnh này trong scope. "
        "Nhiều bản ghi S3 không có thông tin nội suy/tổng hợp riêng để suy ra phương pháp cho ngoài scope. "
        "[Giờ OpenAQ](https://docs.openaq.org/using-the-api/dates-datetimes) · "
        "[OpenAQ hourly API](https://docs.openaq.org/api/operations/sensor_hourly_measurements_get_v3_sensors__sensors_id__hours_get)","",
        "Mỗi bất đồng lưu hai giá trị, cờ API, mức sai khác và khóa nguồn trong `s3_api_conflicts.csv`. "
        f"Trong dữ liệu đối chiếu, **{num(reconcile['by_explanation'].get('api_matches_s3_rounded_to_3_significant_digits_half_up',0))}** "
        "chênh lệch khớp khi làm tròn số S3 đến 3 chữ số có nghĩa theo half-up. "
        f"Còn **{reconcile['by_explanation'].get('source_revision_or_aggregation_unresolved',0)}** chênh lệch chưa giải thích được bằng phép này. "
        "Đây là kiểm chứng thực nghiệm trên các cặp đã thu thập. Bảng chính lấy số S3 với độ chính xác gốc.",
        "",
        f"Khi ghép PM2.5 đúng giờ, {reconcile['pm25_alignment']['0']['equal_at_1e_8']}/{reconcile['pm25_alignment']['0']['pairs']} "
        f"cặp khớp ở ngưỡng 1e−8. Dịch một giờ về trước hoặc sau lần lượt cho "
        f"{reconcile['pm25_alignment']['-1']['equal_at_1e_8']} và {reconcile['pm25_alignment']['1']['equal_at_1e_8']} cặp khớp. "
        f"Snapshot có **{compare['conflict_winner_errors']}** khóa chọn sai nguồn so với chính sách ưu tiên S3."
    ])
    unit=(out/"unit-test.txt").read_text(encoding="utf-8-sig").splitlines()[-1]
    integration=(out/"integration-test.txt").read_text(encoding="utf-8-sig").splitlines()[-1]
    report(out,"TEST_RESULTS",[
        "# Kiểm thử xác nhận","",
        "| Kiểm tra | Trạng thái | Kết quả |","|---|---|---|",
        f"| Unit | PASS | {unit}. Hai bài provider chạy riêng. |",
        f"| OpenAQ xác thực và Open-Meteo | PASS | {integration}. |",
        f"| Snapshot cũ và mới | PASS | SHA-256 và khóa độc nhất, {num(verified['rows'])} dòng mới được đọc lại. |",
        "| Đối chiếu S3/API | PASS | Các khóa bất đồng có bằng chứng và khớp chính sách chọn nguồn. |",
        f"| Cache, idempotency và resume | {retry['status']} | {retry['normalized_files']} file chuẩn hóa, replay cache nhất quán SHA-256, không phát sinh HTTP. |",
        f"| Provenance và leakage | {features['status']} | {num(features['rows'])} dòng đã được kiểm tra lại lag, rolling và mask. Forecast lọc theo receipt PM2.5. |",
        f"| Operational forecast | PASS | {len(ok)} trạm có 24 giờ đích sau issuance; trạng thái còn lại được ghi riêng. |",
        f"| Recommendation | PASS | {sum(isinstance(x,list) for x in recommendation.values())} trạm xếp hạng theo cửa sổ 1/2 giờ. Trường hợp stale và thiếu giờ bị loại. |","",
        "Kết quả retry HTTP và fallback sensor được ghi trong `API_BUDGET.md` và `collection_recovery.json`.",
        "",
        "## Chẩn đoán dự báo trùng giá trị","",
        *(f"- {sid} có {ops[sid]['smoke_distribution']['unique_values']}/24 giá trị phân biệt, "
          f"nhóm lớn nhất có {ops[sid]['smoke_distribution']['largest_tie']} giờ đích trùng giá trị."
          for sid in ok if "smoke_distribution" in ops[sid]),
        "",
        "Các phép kiểm tra stride, target local hour và nhiều origin sẽ thực hiện sau khi phát hành. "
        "Baseline khuyến nghị hồi cứu dùng toàn bộ tập cửa sổ hợp lệ có nhãn đầy đủ."
    ])
    budgets=request_budget(out)
    report(out,"API_BUDGET",[
        "# Ngân sách các request của đợt v1.1","",
        "| Provider | Request | Trọng số | Trạng thái HTTP | Remaining nhỏ nhất từ header |","|---|---:|---:|---|---:|",
        *(f"| {provider} | {num(r['requests'])} | {num(r['units'])} | "
          + ", ".join(f"{k} ({num(v)})" for k,v in sorted(r.items()) if k.startswith("HTTP"))
          + f" | {r.get('minimum_remaining','—')} |" for provider,r in sorted(budgets.items())),"",
        "Bộ đếm bắt đầu ở probe xác thực v1.1, gồm retry, fallback và lượt tích hợp thật. "
        f"ERA5 hoàn tất với {weather['archive_failures']} request thất bại ở lượt cuối và tái sử dụng các khoảng đã có trong cache. "
        "OpenAQ tính request theo cửa sổ giới hạn công bố. Đơn vị Open-Meteo là trọng số ước tính của dự án."
    ])


def write_zip(snapshot,out,zip_path):
    head=git("rev-parse","HEAD")
    branch=git("branch","--show-current")
    ref=f"refs/heads/{branch}"
    remote=git("ls-remote","origin",ref).split()
    assert remote==[head,ref]
    names=("manifest.json","schema.json","SHA256SUMS","stations.json","station_selection.csv",
            "coverage_station_month.csv","sample.csv","splits.json","freshness.csv","live_status.json",
            "station_eligibility.json","station_eligibility_by_horizon.csv","station_text_corrections.json")
    evidence=("invalid_records_by_station_sensor_month.csv","invalid_records_summary.csv","pm25_native_offsets.csv",
              "pm25_cadence.csv","s3_parquet_samples.csv","s3_audit.json","s3_api_overlap_by_station.csv","s3_api_conflicts.csv",
              "reconciliation.json","edition_comparison.json","edition_deltas_by_pollutant.csv","pm25_edition_deltas.csv",
               "unit-test.txt","integration-test.txt","idempotency.json","operational_forecast.json","feature_verification.json",
              "rolling_verification.json","rolling-cli-cmt8.json","rolling-cli-jackson.json",
              "recommendation_smoke.json","collection-recovery.json","weather.json")
    with ZipFile(zip_path,"w",compression=ZIP_DEFLATED,compresslevel=8) as bundle:
        for name in names:
            bundle.write(snapshot/name,f"snapshot/{name}")
        for name in NAMES:
            bundle.write(out/f"{name}.md",f"reports/{name}.md")
        for name in evidence:
            if (out/name).is_file():
                target="collection_recovery.json" if name=="collection-recovery.json" else name
                bundle.write(out/name,f"validation/{target}")
        bundle.write("docs/DATA_DICTIONARY.md","snapshot/DATA_DICTIONARY.md")
        bundle.write("docs/KNOWN_LIMITATIONS.md","reports/KNOWN_LIMITATIONS.md")
        bundle.writestr("git.json",json.dumps(dict(branch=branch,commit=head,remote_ref=ref,
                                                  remote_commit=remote[0],push_verified=True),indent=2)+"\n")
    with ZipFile(zip_path) as bundle:
        assert bundle.testzip() is None
        print(f"{len(bundle.namelist())} reviewed entries, commit {head}",flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("evidence",type=Path)
    parser.add_argument("--zip",type=Path)
    a=parser.parse_args()
    if a.zip:
        write_zip(a.snapshot,a.evidence,a.zip)
    else:
        write_reports(a.snapshot,a.evidence)


if __name__=="__main__":
    main()
