# Source changelog

## V2 post-audit hardening · 12/12/2026

- Đưa mã nguồn AirBench vào Git repo cục bộ ngay trong `final_project/hcmc-airbench`. Commit baseline là `7d6c13b`. Nhánh làm việc là `codex/v2-checkpoint-hardening`.
- Tích hợp CAMS staged download, kiểm chứng từng message, checkpoint theo job, khóa liên tiến trình và phục hồi giao dịch.
- Thêm checkpoint từng field NOAA và chứng minh phạm vi, ETag, SHA-256, provenance ở cấp nguồn. Bổ sung kiểm chứng field tương tự vào đường poll NOAA thủ công của V2.
- Thêm harness process-level và kiểm thử offline cache thu từ API thật. Tuần tự hóa parser ecCodes trên Windows để chạy đồng thời các ca forecast.
- Chạy pilot CMT8, dữ liệu lịch sử Lãnh sự quán Mỹ, tra cứu trạm độc lập và PM2.5 ở bước gốc. Dữ liệu mới nằm trong `data/v2_hardening`.
- V1.2, V2 Feasibility và Resume Integrity Audit giữ đúng SHA-256 đã ghi trước đó. Báo cáo nghiên cứu hồi cứu và giao thức tiến cứu V1.1 tiếp tục dùng bản đóng băng.

Xem `REVIEW_MANIFEST.md` để đối chiếu commit tích hợp, commit lưu báo cáo, checksum gói và phạm vi source.
