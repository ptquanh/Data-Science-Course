# Temporal provenance trên pilot V2

| Trường | Ý nghĩa vận hành |
| --- | --- |
| `model_init_time_utc`, `valid_time_utc`, `lead_h` | Timestamps gốc từ yêu cầu, index và GRIB. Kiểm tra valid bằng init cộng lead. Lead là lịch gốc của từng nguồn. |
| `first_observed_receipt_time_utc` | Lần đầu pipeline này trực tiếp lưu receipt của forecast asset đúng scope. Có thể trống khi chỉ tìm thấy một file staging không có receipt thời gian. Archive hồi cứu lưu đúng thời gian tải ở hiện tại. |
| `collection_time_utc` | Thời gian tải thực tế về máy. Checkpoint còn ghi các mốc verifier và commit. |
| `last_valid_unsuccessful_at_utc` | Lần xác nhận hợp lệ gần nhất asset chính xác chưa xuất hiện. Pilot forecast history để trống. Từ chối quyền và lỗi mạng được lưu với trạng thái riêng. |
| `revision_number`, `object_sha256` | Revision 1 là nội dung đầu tiên ghi nhận trong pilot cho khóa nguồn này. Checkpoint giữ snapshot cũ dưới history. Ledger poll V2 đánh số mọi lần đổi SHA theo endpoint và subject. |
| `source_model_version` | Phiên bản upstream khai báo nếu có bằng chứng đủ cấp artifact. Trống trong pilot này. |
| `processing_pipeline_version` | `v2-checkpoint-2` trong bảng pilot. Commit chính xác và dependency lock nằm trong manifest. |
| `archive_last_modified`, `provider_job_id` | Metadata riêng của endpoint khi có. Dùng kiểm tra đối chiếu asset. |

Đối với OpenAQ, mã sensor và giờ kết thúc cửa sổ quan trắc là khóa quan trắc; ngày cục bộ và timestamp tải gói ngày là thuộc tính archive. `observation_archive_collected_at_utc` dẫn về receipt gói ngày. `observation_first_observed_receipt_time_utc` để trống. Tách receipt object giúp truy vết mà không gán thời gian khả dụng cho từng phép đo. [OpenAQ Dates, times and timezones](https://docs.openaq.org/using-the-api/dates-datetimes)

Kiểm tra Scheduler V1.1 dùng read-only vào task và bảng heartbeat. Ledger append-only V2 và route `v2.collector` được giữ cho thử nghiệm thủ công. Retry, time-of-availability và chất lượng tiến cứu dài hạn vẫn cần một cửa sổ vận hành thực tế được đăng ký trước.
