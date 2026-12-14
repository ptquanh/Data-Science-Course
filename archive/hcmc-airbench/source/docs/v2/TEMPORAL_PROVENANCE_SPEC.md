# Temporal provenance · V2

## Hợp đồng dữ liệu

| Trường | Định nghĩa và nguồn |
|---|---|
| model_initialization_time_utc | Giờ khởi tạo vật lý đọc từ GRIB. Trống với quan trắc. |
| valid_time_utc | Giờ dự báo có giá trị hoặc timestamp của phép đo theo định nghĩa nguồn. Dùng interval_start/end khi nguồn là giá trị gộp. Nếu chỉ nhận tệp theo ngày thì giữ định danh ngày của tệp. |
| first_observed_receipt_time_utc | Lần đầu nhóm đọc và xác minh một phiên bản byte tại endpoint và phạm vi đã ghi. Đây là kết quả của lịch kiểm tra của nhóm. |
| collection_time_utc | Giờ nhận dữ liệu ở lần tải cụ thể. Ledger giữ toàn bộ lần kiểm tra thành công, kể cả hash không đổi. |
| last_valid_unsuccessful_at_utc | Lần kiểm tra cuối xác nhận đúng khóa chưa hiện diện, ở cùng endpoint và phạm vi, trước receipt tương ứng. Chỉ nhận kết luận từ ngữ nghĩa endpoint rõ ràng. |
| revision_number, content_sha256 | Phiên bản nối tiếp của dữ liệu tại khóa endpoint. SHA-256 trên byte forecast/tệp hoặc bản ghi quan trắc chuẩn hóa quy tắc JSON. Lưu riêng hash phản hồi gốc khi có. |
| preceding_different_revision_seen_at_utc | Lần cuối ghi nhận nội dung của phiên bản liền trước. Có giá trị với so sánh lịch sử revision. |
| source_model_version, pipeline_version | Phiên bản do nguồn xác nhận nếu có. Giữ null khi bản tin chỉ nhận diện họ sản phẩm. Phiên bản pipeline gắn trực tiếp ở từng attempt, mã nguồn đi cùng manifest. |
| archive_last_modified, etag, provider_job_id | Metadata của đối tượng hoặc job ở endpoint. Dùng chẩn đoán và truy vết. |
| recorded_at_utc, receipt_scope | Lúc ghi ledger và phạm vi khả dụng. Phạm vi thường là bản tin NOAA, payload ADS, phép đo đã parse hoặc tệp archive theo ngày. |

Giữ hai bảng SQLite. availability_check ghi kết quả của từng lần kiểm tra. revision liên kết một lần kiểm tra đã xác minh và ghi số phiên bản theo khóa (source, endpoint, subject). Bản tin thực được lưu theo SHA-256 và kiểm lại khi đọc. Một lần kiểm tra lặp với cùng hash thêm attempt và giữ first-seen của phiên bản. A → B → A là ba lần xuất hiện liên tiếp. Triggers chặn UPDATE/DELETE. Resume dùng SQLite WAL và checkpoint request ID của ADS. Lượt đến sai thứ tự ghi attempt cùng cờ, không ghi revision suy diễn.

## Khi nào xác nhận một cận khả dụng

S3 trả NoSuchKey được ghi là vắng **đúng object/index đã hỏi tại lần đó**. ADS pending, lỗi 401, hết thời gian, sai parse, query latest trả số đo cũ, hoặc cache chưa gọi lại đều được ghi riêng. Chúng không chứng minh một bản tin hoặc phép đo chưa khả dụng. Receipt xác định cận trên tại endpoint. Nếu có một lần vắng hợp lệ trước đó cùng khóa, cặp mốc mô tả khoảng quan sát được theo lịch polling, chịu ảnh hưởng cache và gián đoạn mạng. Giữ null khi thiếu cận. Ngày tải dữ liệu hồi cứu, valid_time và Last-Modified không được dùng để backfill availability.

Khóa của OpenAQ daily chỉ mô tả đối tượng nén. OpenAQ tài liệu hóa việc ghi file sau khoảng 72 giờ tính từ cuối ngày địa phương và có thể vá file cũ. Dữ liệu thử cũng cho thấy một số tệp ngày gần nhất chưa hiện diện trong lúc API hourly yêu cầu key. ADS nhận một yêu cầu xử lý bất đồng bộ. Timestamp lúc job hoàn tất không chứng minh khi bản tin vật lý được phát hành. [OpenAQ archive](https://docs.openaq.org/aws/about#update-frequency) · [CAMS global availability](https://confluence.ecmwf.int/pages/viewpage.action?pageId=216491537)

## Kết quả kiểm tra khả năng vận hành

| Endpoint | Kết luận | Bằng chứng và điểm tiếp theo |
|---|---|---|
| NOAA công khai S3 | Khả thi | Đọc index và tải byte range của hai forecast gần thời điểm kiểm tra. Kiểm tra GRIB, init/valid và hash. Theo dõi thay đổi dòng sản phẩm NOAA riêng. |
| CAMS ADS | Khả thi quan sát receipt; cần thêm bằng chứng cho latency vận hành | Lô đúng ngày có trạng thái pending rồi tải được GRIB trong lần poll sau. Một lần thử thuộc đúng ngày xác minh đường tải. Lặp sampling ≥72 giờ mới mô tả độ trễ. |
| OpenAQ V3 hourly | Cần thêm bằng chứng | 401 với cấu hình hiện tại. Cần key được phép và một poll có response xác minh sensor, period và đơn vị. |
| OpenAQ daily archive | Khả thi cấp đối tượng; không khả thi để gán giờ nhận cho từng số đo | Nhận được tệp ngày 06 và 07/12/2026. Một số ngày gần hơn trả NoSuchKey. |
| IEM current METAR | Khả thi cấp phản hồi | Đọc VVTS và thời điểm quan trắc. Ước lượng độ trễ cần chuỗi poll, không dùng giờ quan trắc làm giờ phát hành. |
| AirGradient map | Khả thi như đường nhận độc lập của CMT8 | Tải current measurement đã xác minh ID. Định nghĩa bucket/hiệu chỉnh cần đối chiếu trước khi thay trực tiếp feed V1.2. |

Chạy thủ công một lượt bằng python -m v2.collector. Nó không huấn luyện hay phát dự báo, và ghi vào data/v2_work/raw/live. Chạy lại qua cùng ngày sau khi ADS xử lý để tải job theo checkpoint. Có thể chọn init đã ghi qua --cams-init có timezone rõ ràng. Xác minh bằng python -m v2.verify. Scheduler V1.1 vẫn Disabled. Chưa kiểm định host vận hành liên tục, SLA, đồng bộ đồng hồ của host đích hoặc phân bố độ trễ.

[Các lần kiểm tra thật](evidence/live_availability_check.csv) · [Revision ledger](evidence/live_revision.csv) · [Kiểm toán](evidence/v2_integrity_audit.json)
