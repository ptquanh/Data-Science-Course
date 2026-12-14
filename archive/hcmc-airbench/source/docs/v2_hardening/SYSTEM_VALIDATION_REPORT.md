# System Validation

## Kiểm thử lỗi có kiểm soát

Dùng GRIB CAMS thật gồm 16 message trên bốn biến, cùng NOAA index và ba field PM2.5, PM10 và AOD của một case thật. Harness thay transport bằng dữ liệu đã lưu nhưng chạy luồng xác minh, checkpoint, promote và decode sản xuất. Các điểm hard stop gọi `os._exit` trong process con. Hai worker là hai process Windows chạy cùng scope. Mỗi nguồn có một lần chạy sạch trên đúng snapshot đầu vào.

| Nguồn | Kịch bản đạt | Sự cố hoặc lần chặn lỗi | Tác vụ cần phục hồi và đã hoàn tất | Lượt tải lặp | Byte payload lặp | Byte tăng so với chạy sạch | Giây phục hồi hoặc chạy lại |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| CAMS | 13/13 | 12 | 11 | 7 | 66.367 | 78.238 | 2,33–3,88 |
| NOAA | 9/9 | 7 | 7 | 5 | 2.175.397 | 2.175.397 | 1,84–2,78 |

Cả 22 lượt cho cùng logical data hash và SHA-256 payload như lần chạy sạch tương ứng. Bốn lượt đối chứng gồm chạy lại sau complete và hai worker của mỗi nguồn. Con số sự cố ghi nhận gồm hard stop đo tại harness hoặc lỗi bị từ chối. Một lượt CAMS tính cả crash và lần tự động bị chặn do chưa rõ job ID. Thời gian tính trên máy kiểm thử, gồm chi phí khởi động process và decode, với API giả lập.

Truyền lặp tính phần body đã đi qua transport mô phỏng và được gửi lại giữa các lần của cùng tác vụ, bao gồm số byte tiền tố quy định lúc hard stop. Chênh lệch tổng byte so với lần chạy sạch còn bao gồm dữ liệu sai biến và nội dung trùng bên trong response lỗi. Các lần mất mạng được mô phỏng ở trường hợp 0 byte body. Số liệu byte bỏ qua TLS và header.

| Nguồn | Logical SHA-256 | SHA-256 tập payload |
| --- | --- | --- |
| CAMS | `8c5118b16aa65e155dab0b5112a9c3747a192fcd476c8166f3fd33474c74d6b1` | `b6c5961c2fd8c388e6b9e2f3de362859263cd0ca4ba225225bc34a86ee871d12` |
| NOAA | `713055a260023c8c7efbfa62b18278ec00bf91688f3772c333c0a243f34390f2` | `f2741192b3c89ee35c85cae4bc8c1fd0146fc79c4077a9f2bb103ba56dd870ff` |

Logical hash phép thử sắp xếp bản ghi giải mã và bỏ thời gian nhận riêng của lượt chạy cùng tên file cục bộ. Payload-set hash là SHA-256 của mapping tên asset đến SHA-256 của payload. `fault_injection_results.csv` và log chi tiết cung cấp từng kịch bản.

- Dừng trước hoặc sau promote, chạy lại case hoàn chỉnh và chạy hai worker đều không lặp transfer. CAMS tái sử dụng được staging khi đã tải đủ. Khi mất dấu ID ngay sau submit, đường phục hồi gắn đúng job trên transport mô phỏng rồi tiếp tục mà không submit lần hai.
- CAMS từ chối GRIB đúng cú pháp nhưng thiếu message, message trùng hoặc sai biến. Với file complete mất/hỏng, pipeline phục hồi từ đúng nguồn đã gắn với request.
- NOAA chỉ tải lại PM10 khi PM10 mất/hỏng. Khi mạng ngắt giữa nhiều field, PM2.5 trước đó chỉ tải một lần. Trường hợp ETag khác bị từ chối trước khi ghi field vào cache. Một lần trả đúng revision hoàn tất case.

## Kiểm thử API thật

- Sáu batch CAMS cũ được đọc và tái xác minh offline. Một truy vấn trạng thái ADS thật trên batch đã có xác nhận API trả đúng collection, request và trạng thái `successful`.
- Pilot API thật mới trên một cycle ngày 05/12/2026 12:00 UTC qua ADS và NOAA S3 trả đủ 61 message CAMS và 21 field NOAA. Thời gian lượt thành công là 36,269 giây, với 8.174 byte GRIB CAMS, 12.464.038 byte GRIB NOAA và 86.602 byte index NOAA. Các con số byte là kích thước body hợp lệ được lưu, không cộng các response dở trong lần khởi tạo lỗi.
- Lượt tạo pilot đầu phát hiện ecCodes 2.50.1 trên Windows bị lỗi parser khi định nghĩa GRIB được tải song song. Sau khi khóa phần parse, pipeline hoàn thành scope. Log lưu cả lượt lỗi và lượt hoàn chỉnh.
- Replay cache của pilot API chạy với các entry point HTTP bị khóa cứng, thu lại chính xác logical SHA-256 `207f813667fb5a83c66383b3abed8a9b8d405f916098b33ff811cf283ddc34a1` và payload-set SHA-256 `f7efd3968961d55bfa107d4182cf65ac3417d80db62864b3ed6d932b60712eda`. Replay dịch vụ thật đã lưu đạt 0 request, 0 byte tải lại.

Bộ thử nghiệm chưa bao phủ mất điện, filesystem mạng, thiếu dung lượng thực tế, ADS giữ job trong thời gian dài hoặc sustained availability. Kịch bản crash, mất mạng, ETag khác và gắn job qua đối soát được tạo kiểm soát; không cố gây lỗi lên dịch vụ upstream.
