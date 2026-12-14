# Giới hạn hiện tại

- Các trạm qua longlist và quy tắc coverage có thể thiên lệch về quốc gia và mạng có giấy phép, metadata và chuỗi lịch sử dễ kiểm chứng. Thành phố không xác minh để null. Không suy ra tính đại diện toàn thành phố.
- OpenAQ lưu source timestamps và phương pháp của nhà cung cấp không đồng nhất. Loại giờ lệch phút/giây, trạm mobile, điểm cách tọa độ deployment quá 1 km và kỳ quyền tái sử dụng chưa rõ. Cờ bất thường giữ lại trừ giá trị không hữu hạn, âm hoặc đơn vị không thể chuẩn hóa. Dữ liệu khí dạng ppm/ppb không tự đổi sang nồng độ khối lượng.
- Archive S3 có độ trễ. Thời điểm nhận tệp không mô tả thời điểm dữ liệu lần đầu sẵn có ở nhà cung cấp. OpenAQ API v3 cần key để thu nhận hourly gần hiện tại và kiểm tra thực tế hòa giải S3/API. Báo cáo live ghi riêng nguồn đã kiểm tra.
- ERA5 và IFS là khí tượng mô hình ở lưới toàn cầu. Dữ liệu hồi cứu ERA5 có thể không sẵn có tại forecast origin và chỉ dùng cho EDA hoặc E3 hồi cứu. Smoke model online chỉ dựa trên lịch sử PM2.5.
- Các file OpenAQ Explorer là metadata công khai phục vụ chọn trạm; parser có kiểm tra cấu trúc và ghi rõ nếu trang đổi định dạng. Course Release chứa nguồn cuối cùng theo ban hành tại thời điểm build.
- Khả năng mở rộng phụ thuộc số object/ngày và hạn mức theo trọng số của Open-Meteo. Chia lô trạm/thời gian và tạo đợt thu qua nhiều ngày trước khi chạy 300, 1.000 hoặc 3.720+. Chưa benchmark các quy mô đó.


## Model smoke và khuyến nghị

Review độc lập của v1 quan sát 23 trong 24 giá trị dự báo replay CMT8 bằng nhau và ba lựa chọn khuyến nghị đồng điểm tại một origin. Smoke v1.1 cũng có 23/24 giá trị trùng tại CMT8, còn Jackson Road và Guachetá có 24/24 giá trị trùng ở lần kiểm tra này. Đây là các quan sát trên một origin mỗi trạm, chưa đủ để xác định nguyên nhân hay độ chính xác chung. Khi chấm điểm bằng nhau, xếp khung có giờ bắt đầu sớm hơn trước.

Model hiện có lấy mẫu train theo `stride=12` trên lưới giờ. Feature chu kỳ mô tả giờ origin, còn horizon được đưa vào dưới dạng `horizon_hours`. Chưa có feature riêng cho giờ địa phương của đích. Sau khi khóa dataset, đánh giá phân bố origin theo từng giờ địa phương, tác động của stride, target local hour và encoding chu kỳ của đích, độ biến thiên theo horizon và tỷ lệ tie trên nhiều origin. Dùng validation để chọn thay đổi trước khi đánh giá một lần trên test đã chốt.

Khi đánh giá khuyến nghị hồi cứu, các baseline earliest, random và historical pattern được tính từ toàn bộ cửa sổ thỏa ràng buộc có nhãn quan trắc đầy đủ. Top-K chỉ dùng để hiển thị kết quả khuyến nghị.
