"""Generate and execute the V1.2 coursework notebook against the local release."""

from pathlib import Path

import nbformat as nb
from nbclient import NotebookClient

from v12_release import RELEASE, ROOT


def main():
    make = nb.v4
    cells = [
        make.new_markdown_cell("""# HCMC-AirBench V1.2

Kiểm tra dataset đã hợp nhất, độ phủ và benchmark. Giờ lưu ở UTC, PM₂.₅ tính bằng µg/m³. Notebook dùng các artifact cố định của V1.2."""),
        make.new_code_cell("""from contextlib import closing
from pathlib import Path
import os
import sqlite3

import matplotlib.pyplot as plt
import pandas as pd

root = next((p for p in (Path.cwd(), *Path.cwd().parents)
             if (p / 'releases/v1.2/hcmc_airbench_v1_2.sqlite').is_file()), None)
release = Path(os.environ['AIRBENCH_RELEASE']) if 'AIRBENCH_RELEASE' in os.environ else (
    root / 'releases/v1.2' if root else Path('.'))
bench = Path(os.environ['AIRBENCH_BENCHMARK']) if 'AIRBENCH_BENCHMARK' in os.environ else (
    root / 'data/v12_work' if root else Path('.'))
db = release / 'hcmc_airbench_v1_2.sqlite'

def query(statement):
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
        return pd.read_sql_query(statement, conn)

assert db.is_file(), 'Set AIRBENCH_RELEASE to the directory containing the full V1.2 dataset.'
assert (bench / 'benchmark_results.csv').is_file(), 'Set AIRBENCH_BENCHMARK to the review directory.'"""),
        make.new_markdown_cell("""## Dataset Explorer và Data Quality

Các nguồn quan trắc lưu dạng dài. Mỗi vị trí, giờ và biến có tối đa một dòng đã chuẩn hóa. Cờ thiếu vẫn tồn tại trong lịch nguồn."""),
        make.new_code_cell("""query('''
SELECT source, 'air_observations' AS table_name, COUNT(*) AS rows, SUM(usable) AS usable
FROM air_observations GROUP BY source
UNION ALL
SELECT source, 'weather_observations', COUNT(*), SUM(usable) FROM weather_observations GROUP BY source
UNION ALL
SELECT forecast_source, 'air_forecasts', COUNT(*), COUNT(pm25_forecast) FROM air_forecasts GROUP BY forecast_source
''')"""),
        make.new_code_cell("""counts = query('''
SELECT forecast_source, COUNT(*) AS forecast_rows, SUM(label_present) AS label_rows,
       SUM(pm25_observed IS NULL) AS missing_labels, COUNT(available_at_utc) AS known_availability,
       COUNT(DISTINCT CASE WHEN label_present THEN station_id || '/' || valid_time_utc END) AS labeled_station_hours
FROM forecast_verification GROUP BY forecast_source
''')
assert dict(zip(counts.forecast_source, counts.forecast_rows)) == {'CAMS': 35650, 'NOAA': 71300}
counts"""),
        make.new_markdown_cell("""## NOAA versus CAMS

So sánh trên khóa ghép rộng và cùng giá trị quan trắc. Các mạng quan trắc thuộc các giai đoạn khác nhau."""),
        make.new_code_cell("""raw = query('''
SELECT CASE WHEN station_id='cmt8' THEN 'CMT8' ELSE 'HealthyAir' END AS cohort,
       COUNT(*) AS labeled_pairs,
       AVG(ABS(noaa_error)) AS NOAA, AVG(ABS(cams_error)) AS CAMS
FROM paired_model_comparison WHERE paired_label=1 GROUP BY cohort
''')
assert raw.labeled_pairs.sum() == 28085
ax = raw.set_index('cohort')[['NOAA','CAMS']].plot.bar(rot=0, color=['#195fa4','#b34c21'])
ax.set(ylabel='MAE (µg/m³)', xlabel='')
plt.show()
raw"""),
        make.new_code_cell("""query('''
SELECT 'HealthyAir, all labeled pairs' AS criterion, COUNT(*) AS pairs,
       AVG(ABS(noaa_error)) AS NOAA, AVG(ABS(cams_error)) AS CAMS
FROM paired_model_comparison WHERE station_id LIKE 'healthyair_%' AND paired_label=1
UNION ALL
SELECT 'HealthyAir, both forecasts <=500', COUNT(*), AVG(ABS(noaa_error)), AVG(ABS(cams_error))
FROM paired_model_comparison
WHERE station_id LIKE 'healthyair_%' AND paired_label=1 AND noaa_pm25_forecast<=500 AND cams_pm25_forecast<=500
''')"""),
        make.new_markdown_cell("""## Kiểm tra ô lưới, provenance và tính sẵn có

Một ô lưới có thể được trích cho nhiều trạm. Thời điểm tải archive chỉ xác nhận lúc nhận tệp của nhóm."""),
        make.new_code_cell("""grid = query('''
SELECT forecast_source, grid_latitude, grid_longitude, COUNT(*) AS stations
FROM grid_matches GROUP BY forecast_source, grid_latitude, grid_longitude
''')
assert dict(grid.groupby('forecast_source').size()) == {'CAMS': 1, 'NOAA': 2}
grid"""),
        make.new_code_cell("""pairs = pd.read_parquet(release / 'parquet/paired_model_comparison.parquet')
assert not pairs.duplicated(['station_id','init_time_utc','valid_time_utc','lead_time_hours','variable']).any()
assert (pairs.init_time_utc + pd.to_timedelta(pairs.lead_time_hours, unit='h')).eq(pairs.valid_time_utc).all()
assert len(pairs) == 35650 and len(pairs.loc[pairs.paired_label, ['station_id','valid_time_utc']].drop_duplicates()) == 5617
pairs.loc[pairs.paired_label, ['station_id','valid_time_utc','lead_time_hours','noaa_message_sha256','cams_message_sha256']].head(4)"""),
        make.new_markdown_cell("""## Benchmark và ablation

So sánh mô hình trong cùng benchmark suite. Mốc init làm đại diện cho thời điểm quyết định trong hồi cứu. Dữ liệu khí tượng tại giờ đích chỉ dùng mô tả."""),
        make.new_code_cell("""report = pd.read_csv(bench / 'benchmark_results.csv')
def fixed(frame):
    return frame[frame.fold.eq('retrospective_test') & frame.lead_time_hours.eq('all') & frame.assumed_delay_h.eq(3)]

fixed(report)[['benchmark_suite','model','target_hours','mae','rmse','coverage']].sort_values(['benchmark_suite','mae'])"""),
        make.new_code_cell("""ci = pd.read_csv(bench / 'benchmark_paired_ci.csv')
fixed(ci)[lambda f: f.block_days.eq(7) & f.candidate.isin(['RF_TIME_ONLY','M4','E5','RF_DIRECT_WITH_NOAA'])][
    ['benchmark_suite','candidate','reference','effect','ci_low','ci_high']]"""),
        make.new_markdown_cell("""Kết quả trên chỉ đánh giá hồi cứu. Các dòng cùng giờ và trạm chia sẻ nhãn. Không có kết quả kỳ tiến cứu trong bản phát hành này."""),
    ]
    notebook = make.new_notebook(cells=cells, metadata={
        "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
        "language_info": {"name": "python"},
    })
    client = NotebookClient(notebook, timeout=90, kernel_name="python3", record_timing=False)
    client.execute(cwd=str(ROOT))
    output = RELEASE / "SCIENTIFIC_VALIDATION_V1_2.ipynb"
    nb.write(notebook, output)
    print(f"Executed {sum(cell.cell_type == 'code' for cell in cells)} code cells: {output.name}", flush=True)


if __name__ == "__main__":
    main()
