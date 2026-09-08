# Báo cáo thị trường việc làm IT Việt Nam

## Dữ liệu

- Nguồn: VietJobs qua Hugging Face API.
- Dữ liệu gốc: 48.092 tin tại Việt Nam, tháng 7–10/2025.
- Category IT ban đầu: **1,903 tin**.
- Mẫu phân tích sau kiểm tra phạm vi: **1,658 tin IT hợp lệ**.
- Loại khỏi phân tích: **245 tin** có chức danh quá mơ hồ hoặc ngoài lõi IT.
- API không yêu cầu đăng nhập hoặc API key.

## Dashboard

![Dashboard](figures/vietnam_it_job_dashboard.png)

## Bốn insight quan trọng

![Insights](figures/vietnam_it_job_insights.png)

1. **Tập trung địa lý:** Hà Nội và TP.HCM có 1,487 tin, chiếm 89.7% mẫu.
2. **Cơ hội cho người ít kinh nghiệm:** 1,471 tin (88.7%) yêu cầu từ 0–3 năm.
3. **Lương:** 989 tin công khai lương; trung vị khoảng 18 triệu đồng/tháng.
4. **Kỹ năng nền tảng:** SQL xuất hiện nhiều nhất (301 tin); cặp phổ biến nhất là NoSQL + SQL (118 tin).

## Insight mở rộng

- Nhóm nghề lớn nhất là **Software Development**, với 376 tin (22.7%).
- Hai trung tâm tuyển dụng chính là Hà Nội và TP.HCM; cơ hội tại địa phương khác còn tương đối nhỏ.
- Nhà tuyển dụng thường yêu cầu một bộ kỹ năng kết hợp, không chỉ một ngôn ngữ lập trình đơn lẻ.
- Câu ghi nhớ: **“Hai thành phố – 0 đến 3 năm – SQL – 18 triệu.”**

## Ma trận kỹ năng

![Skill heatmap](figures/vietnam_it_skill_cooccurrence.png)

## Hạn chế

Dữ liệu chỉ phản ánh giai đoạn tháng 7–10/2025, không có tên công ty và ngày đăng của từng tin. Các chức danh mơ hồ hoặc ngoài phạm vi như văn phòng, phụ bếp, in ấn và CNC được lưu riêng trong sheet `excluded_jobs`, không đưa vào figures. Vì vậy báo cáo không dùng để kết luận xu hướng nhiều năm hoặc xếp hạng doanh nghiệp.
