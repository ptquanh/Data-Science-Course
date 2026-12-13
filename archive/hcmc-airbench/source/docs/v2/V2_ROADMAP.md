# Lộ trình HCMC-AirBench V2

| Đề xuất | Kết luận từ pilot | Điều kiện triển khai hoặc mở rộng |
|---|---|---|
| NOAA 3 giờ và CAMS 1 giờ ở PM₂.₅ | Khả thi | Mở rộng khi đã chốt thời kỳ, nguồn được cấp quyền và ngân sách lưu trữ. Chỉ so hai hệ trên khóa chung. Giữ CAMS đơn nguồn 1 giờ riêng để khai thác phần thời gian dày hơn. |
| NOAA 1 giờ trong sản phẩm 2D GEFS-Aerosols đã thử | Không khả thi trên sản phẩm này | Các inventory mẫu có bước 3 giờ. Thêm sản phẩm mới hay nội suy phải có nhãn riêng và thiết kế riêng. |
| Tăng số trạm độc lập đang hoạt động cùng CMT8 | Cần thêm bằng chứng | Ưu tiên export có ID và lịch dữ liệu của cơ quan quản lý và PAM Air. Xem tọa độ, phạm vi quyền, thiết bị, serial/crosswalk, QA và giai đoạn hiệu chuẩn trước ghép. |
| Dùng AirGradient làm trạm bổ sung ngoài OpenAQ CMT8 | Không khả thi | Hai feed dẫn về một thiết bị triển khai. AirGradient có ích như kênh thu nhận song song và nguồn PM₁₀, với provenance và giấy phép riêng. |
| Lãnh sự quán làm chuẩn cùng kỳ CMT8 | Không khả thi trên archive/pilot đã xác minh | Tách lịch sử 2021 có bằng chứng khỏi phần giao CMT8 không có giá trị dùng được. Xin dữ liệu thay thế nếu nhà vận hành có archive chưa công khai. |
| PM₁₀ CMT8 | Khả thi cho ghép thăm dò; cần thêm bằng chứng để xác nhận reference | Đã có PM₁₀ thật và forecast đúng đại lượng. Cần xác nhận hiệu chuẩn thiết bị, log độ ẩm và semantics giờ gộp trước đánh giá chính. |
| O₃/NO₂/SO₂/CO | Khả thi cho ghép thăm dò. Cần thêm bằng chứng cho kiểm chứng sát mặt đất. | Giữ bản tin CAMS level 137, mass mixing ratio, mật độ dẫn xuất và checksum các trường phụ trợ. Kiểm định ảnh hưởng của độ cao và độ đại diện không gian trước khi công bố hiệu năng. |
| AOD | Khả thi đối chiếu hai forecast cùng bước; cần thêm bằng chứng kiểm chứng quan trắc | Chọn sản phẩm quang học độc lập, QA mây, bước sóng, giờ overpass và footprint; nghiên cứu AERONET hoặc MAIAC theo phạm vi thư mục được duyệt. |
| Coi AQI hoặc TSP tương đương PM₁₀ | Không khả thi | Giữ từng đại lượng và đơn vị riêng. |
| Collector, receipt, revision | Khả thi ở poll thủ công | Sau khi được phép, chọn host ổn định, kiểm đồng hồ và lưu ≥72 giờ. Báo coverage và khoảng không nhận. Không dùng receipt archive cũ làm bản ghi thời gian thực. |
| API nghiên cứu, SDK, portal | Khả thi về thiết kế | Tạo API/SDK đọc sau khi schema và chính sách dữ liệu ổn định. Thử dashboard tĩnh trước. User phê duyệt trước công bố. |

**Thứ tự triển khai.** Chốt quyền nguồn và registry trước. Tiếp theo là pilot native kéo dài thêm theo từng trạm đã xác minh và một đợt receipt trên host đủ điều kiện. Kiểm định và công bố kết quả dataset sau khi tái tạo được từ manifest. V1.2 giữ làm baseline. V2 không huấn luyện lại ML, không bật lịch và không tạo public deposit.
