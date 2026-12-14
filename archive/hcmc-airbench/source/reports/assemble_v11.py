"""Assemble and verify the V1.1 review artifacts after all audits have run."""

from contextlib import closing
from pathlib import Path
import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib
import pandas as pd
import numpy as np

from v1_common import csv_file, json_file, sha256
from v11_collector import issuing_features

V = ROOT / "data" / "v11_work"
REPORT = ROOT / "reports" / "review_v1_1_pre_cams_rebuilt"
E = REPORT / "evidence"
V10 = "e7770e119ba8f05a875523098016d729ea2becfcb381df74f231ce19dd5d19f1"


def read(name):
    return json.loads((V / name).read_text(encoding="utf-8-sig"))


def md(name, text):
    (REPORT / name).write_text(text.strip()+"\n", encoding="utf-8")


def copy(path, name=None):
    file = REPORT / (name or path.name)
    file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, file)


def scheduler():
    command = """
$t=Get-ScheduledTask -TaskName 'HCMC-AirBench-V1.1-Collector'
$i=Get-ScheduledTaskInfo -TaskName $t.TaskName
[ordered]@{name=$t.TaskName; state=$t.State.ToString(); last_run_utc=$i.LastRunTime.ToUniversalTime().ToString('o');
last_result=$i.LastTaskResult; next_run_utc=$i.NextRunTime.ToUniversalTime().ToString('o');
repetition=$t.Triggers[0].Repetition.Interval; logon_type=$t.Principal.LogonType.ToString()} | ConvertTo-Json
"""
    data = json.loads(subprocess.check_output(["powershell.exe","-NoProfile","-NonInteractive","-Command",command],
                                              text=True))
    json_file(E/"windows_task_status.json", data)
    return data


def collect_evidence():
    status = read("collector/status.json")
    scheduled = scheduler()
    ledger = V/"collector/ledger.sqlite"
    manifest = read("frozen/model_manifest.json")
    config = read("frozen/training_config.json")
    for filename, digest in manifest["sha256"].items():
        assert sha256(V/"frozen"/filename) == digest
    for filename, digest in manifest["input_sha256"].items():
        assert sha256(ROOT/"releases/v0.1/data"/filename) == digest
    assert sha256(ROOT/"v11_protocol.json") == manifest["protocol_sha256"]
    model = joblib.load(V/"frozen"/"rf_time_noaa.joblib")
    matrix = pd.read_parquet(V/"frozen"/"training_matrix.parquet")
    historical_features = config["models"]["RF_TIME_NOAA"]["features"]
    for row in matrix[historical_features+["valid_time_utc"]].to_dict("records"):
        features = issuing_features(dict(valid_time_utc=row["valid_time_utc"].isoformat(),
                                         nominal_lead_h=row["lead_time_hours"]), row["pm25_forecast"])
        assert np.allclose(list(features.values()), [row[k] for k in features], rtol=0, atol=1e-14)
    with closing(sqlite3.connect(ledger.resolve().as_uri()+"?mode=ro",uri=True)) as original, closing(sqlite3.connect(":memory:")) as db:
        original.backup(db)
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        receipt = pd.read_sql_query("SELECT * FROM receipts ORDER BY collected_at_utc", db)
        predictions = pd.read_sql_query("SELECT * FROM predictions ORDER BY decision_time_utc", db)
        beats = pd.read_sql_query("SELECT * FROM heartbeat ORDER BY utc", db)
        for command in ("UPDATE predictions SET predicted_pm25=0", "DELETE FROM predictions",
                        "UPDATE receipts SET collected_at_utc=first_seen_at_utc"):
            try:
                db.execute(command)
            except sqlite3.IntegrityError as exc:
                assert "append-only" in str(exc)
            else:
                raise AssertionError("Missing append-only trigger")
    assert len(predictions) and predictions.phase.eq("shadow").all()
    assert scheduled["last_result"] == 0 and scheduled["repetition"] == "PT10M"
    joins = predictions.merge(receipt[["id", "metadata", "sha256"]], left_on="field_id", right_on="id",
                              validate="many_to_one")
    decision = pd.to_datetime(joins.decision_time_utc, utc=True, format="mixed")
    valid = pd.to_datetime(joins.valid_time_utc, utc=True, format="mixed")
    collected = pd.to_datetime(joins.receipt_collected_at_utc, utc=True, format="mixed")
    first = pd.to_datetime(joins.receipt_first_seen_at_utc, utc=True, format="mixed")
    init = pd.to_datetime(joins.model_init_time_utc, utc=True, format="mixed")
    effective = (valid-decision).dt.total_seconds()/3600
    assert (first.le(collected) & collected.le(decision) & decision.lt(valid)).all()
    assert decision.ge(pd.Timestamp(manifest["frozen_at_utc"])).all()
    assert (valid-init).eq(pd.to_timedelta(joins.nominal_lead_h, unit="h")).all()
    assert np.allclose(joins.effective_lead_h, effective, rtol=0, atol=1e-8)
    assert (joins.groupby("field_id").model.nunique()==3).all()
    assert joins.manifest_sha256.eq(sha256(V/"frozen"/"model_manifest.json")).all()
    for r in joins.to_dict("records"):
        pm = json.loads(r["metadata"])["pm25_forecast"]
        features = issuing_features(r, pm)
        archived = json.loads(r["features_json"])
        assert archived.pop("source_sha256") == r["sha256"] and archived == features
        name = r["model"]
        assert r["model_sha256"] == manifest["sha256"][
            "rf_time_noaa.joblib" if name == "RF_TIME_NOAA" else "training_config.json"
        ]
        if name == "B0":
            check = pm
        elif name == "B3":
            check = pm - config["fixed_bias_by_lead"][str(r["nominal_lead_h"])]
        else:
            check = pm + model.predict(pd.DataFrame([features], columns=config["models"][name]["features"]))[0]
        assert abs(max(0, check)-r["predicted_pm25"]) < 1e-9
    # First receipts and original timestamps are evidence; sample a limited count per source.
    csv_file(receipt.groupby("source", sort=False).tail(5), E/"receipt_ledger_sample.csv")
    csv_file(predictions.tail(21), E/"prediction_ledger_shadow_sample.csv")
    csv_file(beats, E/"collector_heartbeats.csv")
    json_file(E/"collector_status.json", status)
    checked = dict(shadow_predictions=len(predictions), forecast_keys=predictions.field_id.nunique(),
                   prospective_predictions=int(predictions.phase.ne("shadow").sum()),
                   first_seen_and_cutoff_valid=True, append_only_sql_triggers_tested=True,
                   recomputed_every_issued_prediction=True, calendar_features_match_training_rows=len(matrix),
                   receipts_by_source=receipt.source.value_counts().to_dict(),
                   completed_heartbeats=int(beats.event.eq("finish").sum()),
                   minimum_effective_lead_h=float(effective.min()), maximum_effective_lead_h=float(effective.max()))
    json_file(E/"collector_acceptance.json", checked)
    return checked, scheduled, status


def preserved_release():
    release = ROOT/"releases"/"v1.0"
    snapshot = ROOT/"releases"/"v0.1"
    assert sha256(ROOT/"HCMC_AirBench_Review_V1.zip") == V10
    totals = {}
    for base, file, key in [(release, "release_manifest.json", "file_sha256"), (snapshot, "snapshot.json", "files")]:
        records = json.loads((base/file).read_text(encoding="utf-8"))[key]
        assert all(sha256(base/name)==digest for name, digest in records.items())
        totals[base.name] = len(records)
    return totals


def results(verified, scheduled, preservation):
    old = read("original_ledger_audit.json")
    clean = read("clean_replay.json")
    ui = read("clean_ui_audit.json")
    ml = read("clean_v11_ml.json")
    audit = read("prediction_audit.json")
    commit = read("source_revision.json")
    assert ml["source_commit"] == commit["source_commit"] and clean["exit_code"] == 0
    cams = read("cams/status.json")
    table = pd.read_csv(V/"benchmark_results.csv")
    ci = pd.read_csv(V/"benchmark_paired_ci.csv")
    primary = table.loc[(table.assumed_delay_h==3) & table.lead_time_hours.eq("all")]
    fixed = primary[primary.fold.eq("retrospective_test")].set_index("model")
    rolling = primary[primary.fold.eq("pooled")].set_index("model")
    chosen = ["B0","B2","M2","RF_TIME_NOAA","RF_PLUS_AIR","RF_PLUS_MET","RF_NO_GRID",
              "RF_DIRECT_WITH_NOAA","RF_MINUS_AIR","RF_MINUS_MET"]
    details = "\n".join(f"| {m} | {fixed.loc[m,'mae']:.3f} | {rolling.loc[m,'mae']:.3f} | "
                        f"{fixed.loc[m,'coverage']:.2%} |" for m in chosen)
    ci_view = ci.loc[(ci.block_days == 7) & ci.fold.eq("retrospective_test") & ci.assumed_delay_h.eq(3)
                     & ci.lead_time_hours.eq("all")]
    noaa_only_difference = ci_view.loc[
        ci_view.candidate.eq("RF_DIRECT_WITH_NOAA") & ci_view.reference.eq("RF_NO_GRID")
    ].iloc[0]
    contrasts = "\n".join(f"| {x.candidate} − {x.reference} | {x.effect:.3f} | "
                          f"[{x.ci_low:.3f}; {x.ci_high:.3f}] |" for x in ci_view.itertuples(index=False))
    anchor = int(fixed.loc["M2","target_hours"])
    md("EXECUTIVE_SUMMARY.md", f"""
# HCMC-AirBench V1.1

V1.0 giữ nguyên và đã đối chiếu checksum. V1.1 bổ sung triển khai tiến cứu có ledger, benchmark ablation và kiểm tra tái lập.

**Tiến cứu.** V1 cũ chỉ ghi 3 lượt 09/12 và {old['elapsed_keys_missing_prediction']}/{old['elapsed_keys_expected']} khóa đã đến hạn thiếu bằng chứng dự báo phát hành. Lịch Windows mới chạy mỗi 10 phút với lần hoàn tất có exit code {scheduled['last_result']}; collector đã viết {verified['shadow_predictions']} dự báo thử trước giờ đích. Warm-up bắt đầu **13/12/2026 00:00 UTC**; cửa sổ đích mới **16/12/2026 00:00 UTC đến trước 16/03/2027 00:00 UTC**. Chưa có kết quả kỳ mới.

**Hồi cứu.** Trên {anchor} giờ đích chung với độ trễ giả định 3 giờ, MAE full RF {fixed.loc['M2','mae']:.2f}, Seasonal Naive {fixed.loc['B2','mae']:.2f}, RF không dùng NOAA/CAMS {fixed.loc['RF_NO_GRID','mae']:.2f} µg/m³. So sánh trực tiếp có kiểm soát cách học và nhóm đặc trưng được báo cáo riêng. Các kết quả chỉ phản ánh tập hồi cứu đã xem.

**Tái lập.** Đã chạy lại pipeline V1 trong checkout sạch từ cache đầu vào, sau đó chạy V1.1 và tính lại độc lập {audit['independently_recomputed_v11_rows']:,} dòng chỉ số V1.1 cùng {audit['independently_recomputed_ci_rows']:,} dòng CI từ CSV dự báo. CAMS ADS vẫn trả HTTP {cams['execution_http']}.

[Tiến cứu](PROSPECTIVE_READINESS_REPORT.md) · [ML](ML_ADDITIONAL_EXPERIMENTS.md) · [Audit](REPRODUCIBILITY_AUDIT.md) · [Bản thảo](DATA_DESCRIPTOR_DRAFT.md) · [Việc cần quyết định](BLOCKERS_AND_DECISIONS.md)
""")
    md("V1_1_CHANGELOG.md", """
# V1.1 changelog · 11/12/2026

- Kiểm tra ledger V1 và thay cửa sổ tiến cứu bằng protocol V1.1 có warm-up 72 giờ. Giữ protocol V1 làm bằng chứng.
- Cấu hình Task Scheduler, lưu heartbeat, snapshot PM₂.₅ công khai và METAR cùng lần nhận, tách receipt tệp OpenAQ ngày và quan trắc giờ.
- Khóa model và đầu vào huấn luyện trước khi phát dự báo. Giữ B0, B3 và RF_TIME_NOAA làm nhóm có thể phát với dữ liệu khả dụng đã xác minh.
- Thêm RF no-grid, đối chiếu trực tiếp có/không NOAA, ablation nhóm và paired moving-block bootstrap. Giữ protocol hồi cứu V1.
- Thêm export prediction-level chính xác float64, audit độc lập, lock dependency, source Git bundle, hướng dẫn chạy và paper cập nhật.
- Giữ V1.0, v0.1 và dữ liệu gốc; CAMS chưa có quyền tải.
""")
    md("PROSPECTIVE_READINESS_REPORT.md", f"""
# Prospective readiness

## Audit của cửa sổ cũ

Ledger V1 có {old['old_attempt_count']} event và {old['old_receipt_count']} receipt thành công, nằm trong ba đợt rời vào khoảng 02:40, 02:45 và 02:52 UTC ngày 09/12. Tại mốc audit {old['audited_utc']}, đã qua {old['time_since_last_old_event_h']:.2f} giờ từ event cuối. Trong {old['elapsed_keys_expected']} khóa của cửa sổ cũ đã đến giờ, chỉ {old['elapsed_keys_with_on_time_receipt']} có receipt trước giờ đích; {old['elapsed_keys_missing_on_time_receipt']} thiếu receipt đủ thời điểm. Tất cả thiếu bằng chứng dự báo phát hành. V1.1 dùng ledger mới và giữ timestamp cũ đúng như đã ghi. [Audit ledger cũ](evidence/original_ledger_audit.json) · [Khóa đã đến hạn](evidence/original_window_elapsed_keys.csv)

## Giao thức và trạng thái triển khai

Warm-up từ **13/12/2026 00:00 UTC**, kỳ đích từ **16/12/2026 00:00 UTC** đến trước **16/03/2027 00:00 UTC**. Mốc đầu đều là 07:00 giờ Việt Nam. Kết quả hợp lệ yêu cầu đủ heartbeat warm-up, tối đa 25 phút giữa các lần hoàn tất theo giao thức. Candidate trong kỳ có thể phát từ warm-up và chỉ được dùng nếu qua cổng kiểm tra. Hễ đã qua giờ đích thì collector bỏ qua phát dự báo. Khi máy gián đoạn, receipt tiếp theo mang giờ thực sự nhận lần đó.

Task **{scheduled['name']}** đang dùng lịch **10 phút** và chế độ **Interactive**. Lần thành công kiểm tra có mã trả về {scheduled['last_result']}, với {verified['completed_heartbeats']} heartbeat hoàn tất trong ledger V1.1 tại lúc lấy bằng chứng. Máy cần chạy, có mạng và tài khoản Windows đang đăng nhập; nếu cần thu không gián đoạn, hãy chạy trên máy host có các điều kiện đó. Cơ chế restart dùng cache/SQLite, tránh chạy trùng trong Task Scheduler. [Giao thức](v11_protocol.json) · [Task](evidence/windows_task_status.json) · [Heartbeat](evidence/collector_heartbeats.csv)

## Nguồn thực tế và những mô hình được phát

- NOAA nhận trường GRIB theo byte range, giữ SHA-256, init, valid, lead, thời điểm nhận đầu và metadata Last-Modified riêng. Thời điểm nhận là cận trên của khả dụng ở endpoint đang quan sát.
- AirGradient CMT8 ID 860 trả PM₂.₅ và measuredAt gần thời gian thực, với giấy phép CC BY-SA 4.0 và attribution AirGradient / Thomas Versteeg. File receipt sample là bản trích của feed. OpenAQ hourly cùng sensor ID 11357424 trả 401 khi thiếu API key. S3 cung cấp receipt cho **tệp theo ngày**. Phép đo AirGradient tức thời chưa được chứng minh tương đương cách tổng hợp OpenAQ hourly của V1. [AirGradient API](https://www.airgradient.com/air-quality-api) · [Giấy phép](https://creativecommons.org/licenses/by-sa/4.0/) · [OpenAQ hourly](https://docs.openaq.org/resources/measurements)
- IEM trả báo cáo VVTS có UTC valid và thời điểm nhóm nhận. Một lượt thăm dò có độ trễ khoảng 2,8 giờ; chưa xác minh SLA theo từng giờ. Receipt trực tiếp và dữ liệu IEM archive vẫn được giữ riêng. [IEM current JSON](https://mesonet.agron.iastate.edu/json/current.py?station=VVTS&network=VN__ASOS)
- **Có thể phát B0, B3 và RF_TIME_NOAA** vì chỉ dùng bản tin NOAA đã nhận, thời gian/lead đã biết và tham số đã khóa. RF đầy đủ M2 đã đóng băng song chưa triển khai. B1, B2, B4, M1, M2, M3 và RF_NO_GRID chỉ có kết quả hồi cứu trong V1.1. Muốn bật cần chứng minh đo/nhãn và biến dẫn xuất tương đương tập huấn luyện, đồng thời lưu receipt cấp feature.

Đã kiểm tra {verified['shadow_predictions']} dự báo thử trên {verified['forecast_keys']} trường thật, tính lại từng dự báo từ model hash và feature lưu trong ledger. Effective lead đo từ giờ phát thực tế đến valid. Đã thử trigger từ chối UPDATE và DELETE trên bản sao ledger. Dữ liệu trước cửa sổ mang phase shadow và không dùng chấm tiến cứu. [Model manifest](frozen/model_manifest.json) · [Receipt mẫu](evidence/receipt_ledger_sample.csv) · [Dự báo thử](evidence/prediction_ledger_shadow_sample.csv) · [Kiểm tra ledger](evidence/collector_acceptance.json)
""")
    md("ML_ADDITIONAL_EXPERIMENTS.md", f"""
# Thực nghiệm hồi cứu bổ sung

Giữ split V1, Random Forest 100 cây, max depth 8, min samples leaf 20, seed 138 và preprocessing fit trên train. V1.1 có ba giả định trễ 1/3/6 giờ, fixed validation, fixed test và rolling theo tháng. Tập so sánh khóa chung theo tất cả phương pháp và năm hạn trong cùng fold. Kết quả V1.0 được kiểm tra lại trên mask gốc.

RF_NO_GRID dự báo trực tiếp PM₂.₅ từ thời gian và lịch sử quan trắc/khí tượng; loại cả NOAA, CAMS và residual có gốc NOAA. RF_DIRECT_WITH_NOAA dùng cùng nhóm và học cùng đích trực tiếp, chỉ thêm dự báo NOAA để kiểm tra riêng đóng góp đó. Các biến thể RF residual lần lượt dùng NOAA/thời gian, thêm lịch sử PM₂.₅, thêm IEM, và bản đầy đủ thêm residual. RF_MINUS_AIR và RF_MINUS_MET bỏ từng nhóm riêng ở cấu hình đầy đủ. Các biến từng được quan sát trước đó chỉ dùng khi qua cutoff giả định.

## Kết quả trên {anchor} giờ đích chung, độ trễ giả định 3 giờ

| Phương pháp | MAE fixed (µg/m³) | MAE rolling (µg/m³) | Coverage fixed trước khóa tập chung |
|---|---:|---:|---:|
{details}

## Chênh lệch MAE trên tập fixed, khối 7 ngày

| Ghép cặp (trừ theo thứ tự) | Effect | CI 95% |
|---|---:|---:|
{contrasts}

Full RF cải thiện so với NOAA và Seasonal Naive trong kỳ này, đồng thời có MAE cao hơn RF không dùng lưới. Khi giữ cách học trực tiếp và chỉ thêm NOAA, ước lượng chênh MAE là {noaa_only_difference.effect:.3f} µg/m³, CI 95% [{noaa_only_difference.ci_low:.3f}; {noaa_only_difference.ci_high:.3f}]. Khoảng này chứa 0, nên chưa thấy bằng chứng NOAA cải thiện cấu hình direct trong kỳ này. Các CI là từng cặp, không hiệu chỉnh nhiều phép thử. Test đã xuất hiện trong EDA và không dùng để chọn lại hyperparameter. Kết quả phản ánh hiệu năng hồi cứu.

[Chỉ số CSV](benchmark_results.csv) · [Dự báo cấp dòng và cutoff](benchmark_predictions.csv) · [CI theo độ dài khối và lead](benchmark_paired_ci.csv)
""")
    md("REPRODUCIBILITY_AUDIT.md", f"""
# Reproducibility audit

- Workspace HEAD gốc {commit['parent_workspace_head']}. HCMC-AirBench là thư mục chưa được theo dõi ở HEAD đó, do đó đã tạo Git bundle **source-only** riêng, commit **{commit['source_commit']}**. Bundle chứa cả build.py, validate.py, source adapters, SQL, quy trình burst test và lock. Workspace Git index không được sửa. [Bundle](hcmc_airbench_v11_source.bundle) · [Source manifest](evidence/source_revision.json)
- Python 3.13.12 trên Windows, venv mới không dùng system site-packages. Đã chạy pip check. Lock ghi cả dependency gián tiếp. Đồng bộ bằng python -m pip install -r requirements-v11.lock.txt. [Lock](requirements-v11.lock.txt)
- Checkout sạch chạy lại {', '.join(clean['ran'])} trong {clean['elapsed_s']:.1f} giây. Mã core V1 được kiểm trên revision {clean['source_commit']}; V1.1 experiment và audit được chạy từ revision đóng gói {ml['source_commit']}. Sử dụng raw, cache và snapshot đã có. Lần này không tải lại toàn bộ archive NOAA. [Clean replay](evidence/clean_replay.json) · [Clean V1.1](evidence/clean_v11_ml.json)
- Đối chiếu checksum {len(ui['derived_csv_byte_identical'])} CSV dựng lại với v0.1, xác minh khóa SQLite, chạy {ui['notebook_executed_cells']} cell notebook và mở dashboard từ checkout sạch bằng Chromium trên desktop và màn hình nhỏ. [Kiểm tra artifact](evidence/clean_ui_audit.json)
- Audit độc lập dùng prediction CSV có float64 round-trip, kiểm {audit['prediction_rows']:,} dòng dự báo, {audit['independently_recomputed_v10_rows']:,} dòng metric V1.0 và {audit['independently_recomputed_v11_rows']:,} dòng metric V1.1, cộng {audit['independently_recomputed_ci_rows']:,} CI moving-block. Kiểm mốc feature không vượt cutoff, init + lead = valid, split và mẫu chung. Export làm tròn trước đó được sửa vì làm lệch nhẹ hạng Spearman. [Prediction audit](evidence/prediction_audit.json)
- Kiểm SHA-256 lại {preservation['v0.1']} mục v0.1, {preservation['v1.0']} mục v1.0 và SHA-256 của ZIP V1.0. Model manifest khóa cả parquets huấn luyện, tham số, preprocessing và input CSV. [Manifest đóng băng](frozen/model_manifest.json)

## Chạy lại

Clone bundle, tạo venv và cài lock, sau đó gắn đúng releases/v0.1 và raw/cache với checksum từ hồ sơ. Chạy lần lượt freeze_v01.py, build.py, validate.py, science_v1.py, benchmark_v1.py, release_v1.py, notebook_v1.py và render_dashboard.py. Để tính phần mới, chạy v11_experiments.py experiment và v11_audit.py scores. Audit điểm V1 cần benchmark_results.csv gốc ở reports/review_v1. ZIP V1.1 không mang toàn bộ bộ dữ liệu lịch sử.

Để chạy collector, dùng mô hình đã đóng băng trong frozen, chép vào data/v11_work/frozen và dùng install_v11_task.ps1 trong checkout với Python venv. Bắt đầu với ledger mới nếu chuyển host; giữ nguyên ledger gốc làm bằng chứng. Theo dõi heartbeat, đồng bộ đồng hồ máy và kiểm mốc UTC. Nếu warm-up không đạt, ghi cửa sổ mới trước khi chấm.
""")
    md("CAMS_STATUS.md", f"""
# CAMS ADS

Kiểm lại ngày 11/12/2026. Metadata HTTP {cams['metadata_http']}; yêu cầu forecast tại ADS trả HTTP {cams['execution_http']} với lý do authentication required. Chưa có GRIB và chỉ số CAMS. Pipeline có nhánh chạy pilot sau khi được cấp quyền.

1. Đăng nhập Atmosphere Data Store. Tại tab Download của **CAMS global atmospheric composition forecasts**, chấp nhận giấy phép của đúng bộ dữ liệu.
2. Tại How to API, lấy token cá nhân và điền **CDSAPI_KEY** trong tệp **.env** cạnh v11_cams.py. Đặt **CDSAPI_URL** thành **https://ads.atmosphere.copernicus.eu/api**. Tệp .env được Git bỏ qua.
3. Chạy **python v11_cams.py --download**. Nhánh pilot kiểm biến ecCodes 210073/pm2p5, bề mặt, đơn vị kg/m³, validity/step và giá trị lưới trước khi đổi sang µg/m³. So sánh với NOAA chỉ trên khóa trạm–init–valid–lead cùng có quan trắc. Tập khóa thiếu vẫn được giữ để báo coverage.

[Thiết lập chính thức](https://ads.atmosphere.copernicus.eu/how-to-api) · [Dataset](https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts?tab=download) · [Bảng tham số GRIB](https://confluence.ecmwf.int/spaces/CKB/pages/212454117/CAMS%2BGlobal%2Batmospheric%2Bcomposition%2Bforecast%2Bdata%2Bdocumentation) · [Log ADS](evidence/cams_probe.json)
""")
    md("BLOCKERS_AND_DECISIONS.md", """
# Blocker và quyết định

- **Duy trì host.** Tác vụ Windows đã đăng ký dưới tài khoản hiện tại. Nếu máy không thể mở, có mạng và đăng nhập liên tục từ warm-up đến hết kỳ, chuyển collector cùng model hash sang host luôn hoạt động. Kiểm tra lại heartbeat và điều kiện mở kỳ trên host đích.
- **Quyền ADS.** Đăng nhập, chấp nhận giấy phép dataset và lưu token tại chỗ theo CAMS_STATUS.md. Pilot và so sánh CAMS chờ thao tác này.
- **M2 và các baseline dùng quan trắc.** Cần số đo CMT8 theo giờ có provenance và receipt tương thích với nhãn OpenAQ hồi cứu. Nếu cấu hình OpenAQ API key, kiểm endpoint hourly và đối chiếu với archive. AirGradient tức thời có thể dùng nghiên cứu nguồn đo, với attribution và license riêng. Chưa nhất quán nguồn/giờ thì giữ nhóm model live đang cho phép.
- **Paper.** Cần chọn kho lưu phiên bản có DOI và hoàn tất attribution, xác minh chất lượng cảm biến, theo dõi kỳ mới. Bản thảo hiện tập trung Data Descriptor, các kết quả ablation nằm ở báo cáo đồ án.
""")


def main():
    E.mkdir(parents=True, exist_ok=True)
    preservation = preserved_release()
    verified, scheduled, _ = collect_evidence()
    for name in ("benchmark_results.csv", "benchmark_predictions.csv", "benchmark_paired_ci.csv"):
        copy(V/name)
    for name in ("original_ledger_audit.json", "original_window_elapsed_keys.csv",
                 "prediction_audit.json", "clean_replay.json", "clean_v11_ml.json", "experiments_execution.json"):
        copy(V/name, f"evidence/{name}")
    source = read("source_revision.json")
    source.pop("clean_checkout")
    json_file(E/"source_revision.json", source)
    copy(V/"cams/status.json", "evidence/cams_probe.json")
    copy(V/"hcmc_airbench_v11_source.bundle")
    copy(ROOT/"requirements-v11.lock.txt")
    copy(ROOT/"v11_protocol.json")
    copy(ROOT/"paper/RELATED_WORK_V1_1.md", "RELATED_WORK_COMPARISON.md")
    copy(ROOT/"paper/DATA_DESCRIPTOR_V1_1_DRAFT.md", "DATA_DESCRIPTOR_DRAFT.md")
    for file in (V/"frozen").iterdir():
        if file.is_file():
            copy(file, f"frozen/{file.name}")
    copy(V/"clean_ui_audit.json", "evidence/clean_ui_audit.json")
    results(verified, scheduled, preservation)
    assets = sorted((f.relative_to(REPORT).as_posix(), f) for f in REPORT.rglob("*")
                    if f.is_file() and f.name != "REVIEW_MANIFEST.md")
    digests = {n: sha256(f) for n, f in assets}
    md("REVIEW_MANIFEST.md", "# V1.1 · SHA-256\n\n" + "\n".join(f"- {digest}  {name}" for name, digest in digests.items()))
    for doc in REPORT.glob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
            if not link.startswith("https://"):
                assert (REPORT/link).exists(), (doc.name, link)
    archive = ROOT/"reports"/"HCMC_AirBench_Review_V1_1_Pre_CAMS.zip"
    with ZipFile(archive,"w",ZIP_DEFLATED,compresslevel=6) as zipf:
        for name, file in [*assets, ("REVIEW_MANIFEST.md", REPORT/"REVIEW_MANIFEST.md")]:
            assert not name.lower().endswith((".grib",".grib2",".env",".sqlite",".cdsapirc"))
            zipf.write(file, "review_v1_1/"+name)
    with ZipFile(archive,"r") as zipf:
        assert zipf.testzip() is None
        assert all(hashlib.sha256(zipf.read("review_v1_1/"+name)).hexdigest()==digest
                   for name,digest in digests.items())
    print(archive, archive.stat().st_size, sha256(archive), flush=True)


if __name__ == "__main__":
    main()
