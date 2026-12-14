"""Create and execute the reproducible V1 analysis notebook."""

import os
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

from v1_common import ROOT


def main():
    path = ROOT / "notebooks" / "SCIENTIFIC_VALIDATION_V1.ipynb"
    path.parent.mkdir(parents=True, exist_ok=True)
    note = nbf.v4.new_notebook(metadata={
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    })
    md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
    note.cells = [
        md("# HCMC-AirBench V1 · Technical validation\n\n"
           "Chạy tại thư mục dự án có releases/v0.1. Đặt HCMC_AIRBENCH_REBUILD=1 để tái tính "
           "toàn bộ QC, chỉ số và benchmark từ snapshot; lần chạy thường xem kết quả đã lưu "
           "và tái tạo biểu đồ. Phép gọi mạng và xác minh GRIB được chạy riêng theo tài liệu tái lập."),
        code("""from pathlib import Path
import os, sys, subprocess, json
import pandas as pd
from IPython.display import display, Image
root = Path.cwd()
if not (root/'benchmark_protocol.json').is_file():
    root = root.parent
sys.path.insert(0, str(root))
os.chdir(root)
def run(script):
    subprocess.run([sys.executable, '-B', script], check=True)
if os.getenv('HCMC_AIRBENCH_REBUILD') == '1':
    run('freeze_v01.py')
    run('science_v1.py')
    run('benchmark_v1.py')
run('plot_v1.py')
work = root/'data/v1_work'
def read(name):
    return pd.read_csv(work/(name+'.csv'))
def show(name):
    display(Image(filename=str(root/'reports/review_v1/figures'/f'{name}.png')))"""),
        md("## Chất lượng, độ phủ, phân phối, và nguồn"),
        code("""s = json.loads((work/'scientific_acceptance.json').read_text(encoding='utf-8'))
assert (s['verified_rows'],s['matched_rows'],s['unique_station_target']) == (71300,56400,11280)
display(read('observation_pm25_qc'), read('coverage_by_lead').head(14))
display(read('quality_gaps').sort_values('hours', ascending=False).head(10))
show('pm25_distribution')"""),
        md("## NOAA theo tháng, giờ, trạm/ô và mùa"),
        code("""stats = read('verification_stratified')
display(stats.groupby(['scope','dimension']).size())
display(stats[stats.dimension.eq('season')].head(10))
display(stats[stats.dimension.eq('grid')].head(10))
show('monthly_bias')
show('hourly_mae')"""),
        md("## Ngoại lệ, khí tượng và độ nhạy không gian\n\n"
           "Các phép tương quan về thời tiết ở đây dùng khí tượng tại giờ đích để phân tích hậu kiểm."),
        code("""display(read('outlier_sensitivity').query("lead_time_hours == 'all'"))
display(read('grib_independent_check').nlargest(5,'decoded_ug_m3'))
display(read('weather_error_associations').query("scope == 'cmt8_core' and lead_time_hours == 24"))
display(read('collocation_bootstrap').query('block_days == 7'))
show('noaa_extremes')"""),
        md("## Benchmark, ablation và khoảng tin cậy\n\n"
           "Mỗi lead chia sẻ mẫu đã khóa. Trục lịch sử mô phỏng giờ quyết định theo init và độ trễ giả định."),
        code("""res = read('benchmark_results')
display(res.query("lead_time_hours == 'all' and fold == 'retrospective_test' and assumed_delay_h == 3"))
display(read('benchmark_paired_ci').query("reference == 'B0' and design == 'fixed_test'"))
show('benchmark_mae')
show('paired_bootstrap')"""),
    ]
    client = NotebookClient(note, timeout=480, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}})
    client.execute()
    nbf.write(note, path)
    print(path)


if __name__ == "__main__":
    main()
