# Kiến trúc nền tảng nghiên cứu

V1.2 đã có bộ đọc nguồn Python, trích lưới, bảng kiểm chứng dài/rộng, audit khóa, SQLite/Parquet và dashboard ngoại tuyến. V2 bổ sung pilot theo trường gốc và ledger nhận dữ liệu riêng. Những thiếu hụt chính là registry vật lý có thời hạn minh bạch, QA/giấy phép trạm đồng kỳ, ghi nhận độ trễ vận hành nhiều ngày và công cụ truy vấn theo phiên bản.

## Luồng dữ liệu

Source adapters lấy tài sản và receipt → thư mục nội dung bất biến và SQLite ledger → chuẩn hóa quan trắc/forecast → registry và collocation theo phiên bản → các bảng QA cùng manifest → release Parquet/CSV/SQLite → API đọc, SDK và portal khi có đủ điều kiện.

| Module | Hiện trạng và quyết định | Kết luận |
|---|---|---|
| Source adapters | Tái dùng noaa.py, cấu hình ADS, OpenAQ archive và IEM. Tách discovery, archive và poll trong v2. Giao diện mỗi adapter nhận phạm vi, trả asset/attempt chuẩn hóa. | Khả thi cho NOAA, ADS, IEM và AirGradient. Cần thêm bằng chứng từ OpenAQ hourly và các nhà cung cấp VN. |
| Station registry | Lưu physical_station, deployment, sensor/stream, alias và licence. Một OpenAQ location có thể có nhiều deployment. Tọa độ, thiết bị, khoảng hiệu lực, nguồn, độ xác tín và phương pháp hiệu chuẩn phải truy ra nguồn. | Khả thi về schema. Cần thêm bằng chứng vật lý cho trạm đồng kỳ và alias chưa chắc chắn. |
| Raw data storage | Thư mục hash nội dung, định danh kiểu dữ liệu, manifest, tách bytes GRIB NOAA và tập con ADS. Giữ kế hoạch sao lưu và kiểm byte length. | Khả thi với workspace local. |
| Temporal provenance | SQLite append-only, attempt riêng bản ghi revision. Provider timestamp, receipt, merge cutoff và phiên bản pipeline tách cột. Dùng mẫu checks thật để xác minh cách diễn giải. | Khả thi ở pilot. Độ trễ và độ bền host cần thêm bằng chứng. |
| Spatial collocation | Mở rộng bộ trích rasterio/ecCodes. Khóa gồm phiên bản lưới, record vị trí hiệu lực, tọa độ ô, phương pháp, khoảng cách và checksum. Giữ output gốc 3 h NOAA và 1 h CAMS. | Khả thi. Lập bản đồ độ phủ và khác biệt ô trước khi vùng hóa. |
| Quality control | Tách cờ nguồn, cờ lab và cờ kiểm tra dự án. Lưu âm sentinel, lá cờ unit/vertical/bucket, missingness và hỗ trợ chung. QA không tự sửa nguồn hoặc thay TSP/AQI làm PM₁₀. | Khả thi cho kiểm tra kỹ thuật. Cần thêm đối chứng chuẩn cho chất lượng giá trị. |
| Dataset release management | Dùng định danh phiên bản, migrations rõ, FRKs và SHA-256. Giữ V1.2 làm mốc. V2 feasibility nằm riêng, catalog nêu nguồn, attribution, phạm vi thời gian và nhãn missing. | Khả thi cho local review. Phát hành được quyền phê duyệt riêng. |
| Research API | Đề xuất lớp đọc cạnh SQLite có truy vấn cặp theo release, station, source, biến, init, valid, lead, phân trang và giới hạn thời gian. Tách file download và metadata. | Khả thi về thiết kế. Cần benchmark tải thực & duyệt quyền trước khi triển khai. |
| Python SDK | Đề xuất lớp mỏng cho release metadata, station history và reading theo Parquet/SQL. Trả timezone-aware UTC, hỗ trợ typed filters và quy tắc missing. | Khả thi. Giữ phạm vi liên quan khi schema đủ ổn định. |
| Data Portal | Dùng lại bố cục dashboard V1.2, thêm bản đồ theo deployment, nguồn và mức QA, lọc coverage, có file mẫu và link license. | Khả thi trên tệp tĩnh. Portal ngoài workspace cần duyệt dữ liệu và truy cập. |

Dùng một repository, một pipeline công việc và dữ liệu bất biến trước. SQLite WAL phù hợp một bộ ghi và truy vấn nội bộ ở quy mô pilot đã đo. Tách worker theo module Python và chia batch chỉ khi thời lượng đo được yêu cầu. Chưa triển khai microservices, API, SDK hoặc portal mới trong pilot. Ngưỡng xem xét hạ tầng khác là khi có bằng chứng SQLite không đáp ứng tải đọc, nhiều nhóm cần ghi đồng thời hoặc backup local không đáp ứng yêu cầu lưu bền.

## Các định danh cần giữ ổn định

- **Quan trắc** dùng deployment, sensor stream, variable, interval start/end, bản ghi gốc và revision. Không suy ra station độc lập từ tên API.
- **Forecast** dùng source product/model version, init, valid, step, variable, vertical semantics, grid signature và revision. Bảng spatial point thêm station_deployment và collocation method.
- **Release** chỉ định input snapshot, schema version, module checksum, checksums bảng và điều khoản theo phân vùng. Nên tách preview đọc công khai sau duyệt khỏi kho GRIB và ledger nội bộ.
- **Ghép** lưu khóa bên trái và bên phải cùng tiêu chí support. Khi nguồn có lịch khác, giao cùng init/valid/lead là tập kiểm chứng riêng.
