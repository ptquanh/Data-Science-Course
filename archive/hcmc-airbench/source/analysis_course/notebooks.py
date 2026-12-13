"""Produce two executable teaching notebooks with outputs from real data."""
import asyncio
import os
from pathlib import Path

import nbformat as nb
from nbclient import NotebookClient

from analysis_course.common import OUT, ROOT

BOOT = """from pathlib import Path
import os, sys, sqlite3
import pandas as pd
import numpy as np

# Khi chạy ở ngoài cây dự án, cấu hình AIRBENCH_PROJECT hoặc AIRBENCH_RELEASE.
candidates = [Path(os.environ.get('AIRBENCH_PROJECT', '.')).resolve(),
              *Path.cwd().resolve().parents]
ROOT = next((p for p in candidates if (p/'releases/course-2026').is_dir()), Path.cwd())
RELEASE = Path(os.environ.get('AIRBENCH_RELEASE', ROOT/'releases/course-2026')).resolve()
cwd = Path.cwd()
ARTIFACTS = next((p for p in [Path(os.environ.get('AIRBENCH_ANALYSIS', cwd)), cwd, cwd.parent, ROOT/'reports/course_analysis']
                  if (p/'eda_audit.json').is_file() or (p/'benchmark_native_results.csv').is_file()),
                 ROOT/'reports/course_analysis')
if (ARTIFACTS/'evidence').is_dir() and not (ARTIFACTS/'eda_audit.json').is_file():
    ARTIFACTS = ARTIFACTS/'evidence'
db = RELEASE/'hcmc_airbench_course.sqlite'
assert db.is_file(), 'Cấu hình AIRBENCH_RELEASE đến thư mục dataset đầy đủ.'
def query(sql, params=()):
    with sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1', uri=True) as con:
        return pd.read_sql_query(sql, con, params=params)

def read_artifact(name, **kwargs):
    for directory in [ARTIFACTS, ARTIFACTS/'evidence', ARTIFACTS.parent, cwd, cwd.parent]:
        if (directory/name).is_file():
            return pd.read_csv(directory/name, **kwargs)
    raise FileNotFoundError(name)
"""

EDA = [
("md", """# HCMC-AirBench · Scientific EDA

Phân tích từ Course Release đóng băng. Dataset đầy đủ có trên máy cục bộ. Notebook mở SQLite ở chế độ đọc. Bảng forecast có thể chứa nhiều dự báo cho cùng trạm và giờ đích."""),
("code", BOOT),
("md","## 1. Dự báo và giờ quan trắc"),
("code","""query('''
SELECT COUNT(*) AS forecast_rows, SUM(label_present) AS labeled_rows,
 (SELECT COUNT(*) FROM
  (SELECT DISTINCT station_id, valid_time_utc FROM v_course_labeled_forecasts)) AS station_hours
FROM course_forecast_verification
''')"""),
("md","## 2. Phân phối PM₂.₅ và độ phủ"),
("code","""display(read_artifact('eda_pm25_observation_distribution.csv')
        [['cohort','station_id','hours','p05','median','p95','maximum']].round(2))
query('''
SELECT forecast_source, COUNT(*) AS expected_fields, SUM(released) AS released_fields
FROM native_expected_actual_coverage GROUP BY forecast_source
''')"""),
("md","## 3. Kiểm chứng trên cùng khóa"),
("code","""query('''
SELECT lead_time_hours, COUNT(*) AS labeled_pairs,
 round(AVG(ABS(pm25_forecast_noaa-pm25_observed)),2) AS noaa_mae,
 round(AVG(ABS(pm25_forecast_cams-pm25_observed)),2) AS cams_mae
FROM v_course_common_labeled WHERE station_id='cmt8'
GROUP BY lead_time_hours ORDER BY lead_time_hours
''')"""),
("md","## 4. Độ nhạy và bất định theo thời gian"),
("code","""ci = read_artifact('eda_paired_ci.csv')
cols = ['scope','cohort','effect_mae','ci95_low','ci95_high','unique_station_hours']
display(ci.loc[ci.lead_time_hours.eq('ALL') & ci.block_days.eq(7) &
               ci.sensitivity_rule.isna(), cols].round(3))
read_artifact('eda_noaa_outlier_sensitivity.csv').query(
    "scope=='course_exact_common' and cohort=='HealthyAir'")[
    ['rule','forecast_source','removed_rows','mae','rmse']].round(2)"""),
("md","Việc lấy mẫu lại dùng các ngày UTC liên tiếp, giữ mọi trạm và lead trong ngày. Hiệu ứng là MAE NOAA trừ MAE CAMS. Tương quan khí tượng cùng giờ trong bảng EDA phục vụ mô tả."),
("md","## 5. Truy vết một asset"),
("code","""query('''
SELECT f.forecast_source,f.lead_time_hours,f.message_sha256,p.asset_id,p.collected_at_utc
FROM native_forecasts f JOIN native_source_manifest p USING (forecast_source,asset_id,asset_sha256)
WHERE f.init_time_utc='2026-07-01T00:00:00Z' AND f.lead_time_hours=24
ORDER BY f.forecast_source
''')"""),
]
ML = [
("md", """# HCMC-AirBench · Benchmark native CMT8

Các fold theo valid time từ tháng 9 đến tháng 11/2026. Tập đánh giá lấy từ dữ liệu hồi cứu từng được khảo sát. Mô hình cố định tham số trước khi chạy. Chạy python -m analysis_course.ml để tái huấn luyện trên CPU. Notebook này đọc prediction-level CSV và chấm lại."""),
("code",BOOT),
("md","## 1. Các bảng fit, cutoff và kết quả cùng support"),
("code","""results = read_artifact('benchmark_native_results.csv',dtype={'lead_time_hours':str})
parts = results.query("schedule=='native_common' and support=='common_methods' and fold=='ALL'")
display(parts.loc[parts.lead_time_hours.eq('ALL'),
        ['model','mae','rmse','bias','pearson','coverage','scored_rows','unique_station_hours']]
        .sort_values('mae').round(3))"""),
("md","## 2. Đọc prediction-level và xác minh leakage"),
("code","""pred = read_artifact('benchmark_native_predictions.csv')
raw = pred.loc[pred.schedule.eq('native_common')].copy()
for key in ['decision_time_proxy_utc','obs_cutoff_utc','fit_max_label_valid_utc',
            'latest_obs_feature_time_utc','seasonal_obs_time_utc','hourly_median_last_obs_time_utc']:
    raw[key] = pd.to_datetime(raw[key], utc=True)
assert (raw.obs_cutoff_utc + pd.Timedelta(hours=3) == raw.decision_time_proxy_utc).all()
assert (raw.fit_max_label_valid_utc + pd.Timedelta(hours=3) < raw.decision_time_proxy_utc).all()
for key in ['latest_obs_feature_time_utc','seasonal_obs_time_utc','hourly_median_last_obs_time_utc']:
    assert (raw[key].isna() | raw[key].le(raw.obs_cutoff_utc)).all()
raw.groupby('fold').agg(rows=('model','size'),first_cutoff=('obs_cutoff_utc','min'),
                       train_last=('fit_max_label_valid_utc','max'))"""),
("md","## 3. Chấm lại MAE / RMSE theo lead"),
("code","""measured=raw.loc[raw.eligible_common_methods].assign(error=lambda d:d.prediction-d.pm25_observed)
by_lead = measured.groupby(['model','lead_time_hours']).error.agg(
    mae=lambda x:x.abs().mean(), rmse=lambda x:np.sqrt((x*x).mean()), pairs='size')
by_lead.loc[['NOAA','CAMS','HistoricalHourlyMedian','RF_TIME_HISTORY_NWP']].round(3).head(16)"""),
("md","## 4. Đối chiếu với baseline đơn giản"),
("code","""ci=read_artifact('benchmark_native_vs_hourly_median_ci.csv')
ci.loc[ci.schedule.eq('native_common') & ci.block_days.eq(7),
       ['candidate','effect_mae','ci95_low','ci95_high','unique_station_hours']].round(3)"""),
("md","Mốc thu archive khác mốc phát hành. Khí tượng thực đo tại giờ đích không được dùng trong benchmark. V1.2 giữ nguyên kết quả trên lịch benchmark đã đóng băng."),
]


def create(name, rows):
    metadata={"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},
              "language_info":{"name":"python"}}
    doc=nb.v4.new_notebook(metadata=metadata,cells=[nb.v4.new_markdown_cell(s) if k=="md"
                                                   else nb.v4.new_code_cell(s) for k,s in rows])
    NotebookClient(doc,timeout=180,kernel_name="python3",resources={"metadata":{"path":str(ROOT)}}).execute()
    path=OUT/"notebooks"/name
    path.parent.mkdir(parents=True,exist_ok=True)
    nb.write(doc,path)
    print("Executed",name,flush=True)


if __name__=="__main__":
    if os.name=="nt":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    create("Course_EDA.ipynb",EDA)
    create("Native_Benchmark.ipynb",ML)
