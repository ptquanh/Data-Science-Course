# Bản vá checkpoint CAMS và NOAA

## CAMS ADS

Bản ứng viên trong audit nhận diện đúng hai điểm dễ lỗi. Nó lưu bằng chứng ở trạng thái chuẩn bị trước khi promote và kiểm tra nội dung thay vì chỉ nhìn phần đầu và cuối file. Bản tích hợp bổ sung khóa liên tiến trình, ghi bền, kiểm tra scope của job từ ADS, phục hồi sau khi publish và lưu lịch sử khi payload cũ bị mất hoặc hỏng.

- Scope gồm nguồn CAMS, collection ADS, yêu cầu đầy đủ và SHA-256 của JSON chuẩn hóa. Checkpoint lưu riêng ID thật do ADS cấp. Batch chiếm dụng một tên trong cache và từ chối yêu cầu khác với scope đã ghi.
- State machine gồm `submitting`, `submitted`, `prepared`, `complete` và `failed`. Một kết quả chỉ hoàn thành sau khi chứng minh khóa và payload rồi promote thành công. Khi chạy lại một checkpoint hoàn thành, pipeline xác minh file và bằng chứng trước khi trả cache.
- Proof kiểm tra tập tích Descartes ngày × giờ khởi tạo × lead × biến. Mỗi message GRIB1 hoặc GRIB2 phải đúng byte offset, độ dài khai báo, loại thời gian, đơn vị, mức đứng, hình học lưới, valid time và SHA-256. Tổng chiều dài và SHA-256 của message ghép phải khớp file nguyên vẹn.
- Nếu dừng sau khi đã tải đủ staging, restart xác minh và sử dụng file. Nếu chưa có giờ nhận trên checkpoint, pipeline giữ trống `collected_at_utc` và chỉ ghi giờ kiểm tra staging về sau.
- Nếu dừng sau khi ADS nhận POST nhưng trước khi checkpoint lưu job ID, lần chạy tiếp theo dừng ở `submitting`. Người vận hành có thể gắn một job đã xác minh qua `--reconcile`. Pipeline chỉ tạo job mới theo thao tác phục hồi có chủ đích, có lưu dấu lần trước.
- File mất/hỏng và checkpoint cũ được giữ làm bằng chứng dưới `history/` nếu còn đọc được. Resume dùng job cũ khi có thể. Job hết hạn hoặc revision khác với snapshot ban đầu cần quyết định của người vận hành.
- Sáu batch thật cũ được kiểm tra bằng parser mới và tái sử dụng theo receipt cũ, tổng 1.176 message.

## NOAA GEFS-Aerosols

- Case theo URL chính xác, init, valid và lead. Mỗi field thêm tên biến, SHA-256 của index và byte range đã chọn. Index có receipt riêng.
- Mỗi response phải là HTTP 206 với Content-Range và chiều dài chính xác. SHA-256, một message GRIB2 hoàn chỉnh, aerosol type, định danh biến, kích thước hoặc bước sóng, metadata GDAL/GRIB và thời gian được kiểm tra trước khi state hoàn thành.
- Sau field đầu tiên, các tải còn lại gửi `If-Match` với ETag mạnh của object GRIB. Nếu ETag khác hoặc If-Match thất bại, case giữ trạng thái chưa hoàn thành và các field cũ được giữ. Việc ghép field từ nhiều revision của cùng object sẽ bị từ chối.
- Mỗi field đi qua `fetching`, `prepared`, `complete` hoặc `failed`. Restart chỉ tải lại field thiếu hoặc hỏng. Receipt cấp case được công bố khi đủ tập trường được yêu cầu và decode station thành công.
- Các receipt lịch sử có đủ bằng chứng được kiểm tra và dùng lại. Cache cũ với index chưa có SHA-256 chỉ có thể được nhập sau đối chiếu độ dài từ receipt, các dòng index đã ghi, byte range và SHA-256 của từng payload. Giới hạn này áp dụng riêng cho index lịch sử.

## Ghi bền và đồng thời

Khóa nằm ngay cạnh scope và được giải phóng khi process thoát. Tất cả thao tác sửa cache dùng cùng đường dẫn chuẩn và lock file cố định. JSON ghi vào file tạm duy nhất, flush và fsync rồi đổi tên. File dữ liệu được fsync tại staging trước lúc promote. Windows dùng MoveFileExW với WRITE_THROUGH. Nhánh POSIX đổi tên cùng filesystem rồi fsync thư mục. Các thử nghiệm đã chạy trên Windows với filesystem cục bộ và process exit. Kịch bản mất điện, network share, filesystem phân tán và chính sách retention tự động của ADS còn cần kiểm chứng riêng.

Một lượt pilot API song song phát hiện lỗi khởi tạo parser ecCodes trong bản Windows. Bản sửa tuần tự hóa các lời gọi ecCodes trong cùng process, giữ tải HTTP song song. Lượt tiếp theo đủ 21 field NOAA và 61 message CAMS.
