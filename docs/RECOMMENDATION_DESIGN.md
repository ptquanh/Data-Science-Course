# Interface khuyến nghị

`recommendation.recommend` nhận forecast của một deployment, múi giờ IANA, khoảng thời gian có offset, thời lượng theo giờ và top-K. Candidate là các giờ liền kề cùng trạm, nằm trọn trong khoảng yêu cầu và ở sau giờ phát hành. Điểm mặc định ưu tiên PM2.5 dự báo trung bình nhỏ hơn trên toàn cửa sổ. Trọng số PM2.5 và ngưỡng gió/mưa có thể cấu hình. Nếu dữ liệu dự báo thời tiết thiếu, loại slot khi có ràng buộc khí tượng. DST dùng UTC để xác minh cửa sổ liền kề rồi chuyển sang giờ địa phương khi xuất kết quả.

Kết quả giữ version dự báo, giờ phát hành, PM2.5 trung bình, độ cũ input và giới hạn đại diện không gian. Khung giờ xếp hạng thuộc khu vực quan trắc quanh trạm và có thể dùng ngay cả khi một thành phố chỉ có một trạm. Thông tin hỗ trợ so sánh thời điểm hoạt động.

`offline_scores` dùng các outcome quan trắc thật khớp candidate. Khi làm đánh giá chính thức, tạo historical-pattern baseline bằng local hour từ tập train, dùng cùng tập khung giờ có nhãn cho random, earliest-slot, pattern và chính sách đề xuất. Báo coverage cùng chênh lệch PM2.5 quan trắc. Tránh coi mẫu đo tại trạm là phơi nhiễm cá nhân hoặc chứng nhận sức khỏe.
