# Audit codebase

GlobalAirBench bắt đầu từ nhánh `master` tại `27096a0` của kho [Data-Science-Course](https://github.com/ptquanh/Data-Science-Course). `origin/master` trùng HEAD khi bắt đầu. Không có thay đổi đã theo dõi. Ba cây chưa được theo dõi là checkout HCMC-AirBench, bằng chứng feasibility, và dữ liệu DS108 tái tạo. Không đưa chúng vào staging.

| Quyết định | Thành phần | Lý do |
|---|---|---|
| KEEP | `lessons/`, `lab/`, `midterm_presentation/` | Tài liệu, notebooks và bài tập thuộc môn học. |
| KEEP | `final_project/ds108-hcmc-air-quality-2022-2026-main/` | Dự án DS108 tham chiếu có notebook, dashboard, collector OpenWeather và dữ liệu theo dõi riêng. Giữ nguyên cả `data/reproduced/`. |
| ARCHIVE | `archive/hcmc-airbench/source/` | Snapshot mã, cấu hình thực nghiệm, notebooks và tài liệu đã commit của HCMC-AirBench tại `cb1eda543648959a22f0dc677c927bcc9fb44710`. `resume_audit/` và cấu hình ignore giữ tại checkout ban đầu cùng lịch sử Git riêng. |
| KEEP | `final_project/hcmc-airbench/` | Checkout Git lồng nhau, không có remote cấu hình, có Kaggle và hai báo cáo chưa commit. Collector Windows cũ ở trạng thái Disabled. Bảo toàn đường dẫn, thay đổi, lịch sử, release v0.1, v1.0, v1.2, course và các artifact. Đường dẫn và checksum có trong archive manifest. |
| REFACTOR | `v2/checkpoint.py`, `v11_collector.py`, `sources.py` | Trích cơ chế atomic promotion và JSON checkpoint vào gói mới. Tái sử dụng quy ước đường dẫn OpenAQ. Bổ sung xác minh cấu trúc, mã băm, cache theo phiên bản và thống kê request. |
| REMOVE | Không có | Cache, logs, `.deps`, môi trường và output đang thuộc checkout cũ. Chỉ thêm ignore cho output GlobalAirBench và credential. |

Không tìm thấy `GlobalAirBench_De_xuat_do_an.docx`. Đề cương Word DS108/HCMC hiện có thuộc dự án cũ. Brief đính kèm là đặc tả áp dụng.

Kiểm tra tên biến môi trường và hai file `.env` mà không in giá trị. Key OpenAQ v3 chưa được cấu hình. Đĩa D: còn khoảng 110 GB khi bắt đầu. Python 3.13 có Requests, pandas, PyArrow, DuckDB, LightGBM, scikit-learn và pytest. Đã thử nguồn S3, OpenAQ v3 và Open-Meteo qua mạng công khai. OpenAQ v3 trả 401. Lọc mẫu secret trong snapshot mã trước khi staging.
