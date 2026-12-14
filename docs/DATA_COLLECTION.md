# Thu thập lại dữ liệu

`globalairbench collect` lấy ứng viên theo vùng địa lý từ CSV tọa độ AirQualityBench và danh sách trạm Explorer bổ sung. Sau đó kiểm tra trực tiếp metadata OpenAQ về vị trí, múi giờ, sensor PM2.5, tính cố định, nhà cung cấp và giấy phép. Chỉ nhận các deployment có ít nhất 720 giờ PM2.5 hợp lệ ghép được với ERA5 trong tập train trước 2026. Cửa sổ này dùng để khóa sensor theo số giờ hợp lệ tối đa cho từng chất, rồi ID nhỏ nhất khi hòa. Quyết định cuối mỗi trạm nằm trong `station_selection.csv`. Không dùng kết quả ML để chọn.

Collector chỉ liệt kê `locationid=<id>/year=<year>/` theo trạm, phân trang S3, giữ object ngày trong khoảng yêu cầu cộng biên ngày cục bộ. Mỗi bản tải phải khớp size/MD5 ETag khi có, giải nén đầy đủ, khớp schema và location ID. Cache dùng ETag và SHA-256. Điều chỉnh nguồn được lưu thành phiên bản riêng. Dữ liệu đã xác thực được đọc lại trên lần chạy sau. `--refresh-archive` kiểm tra lại năm cũ khi nhà cung cấp phát hành revision. Listing năm hiện hành hết hạn sau 1 giờ.

ERA5 lấy theo tọa độ, chia theo năm và batch nhỏ tối đa bốn trạm. Có UTC rõ ràng, lựa chọn nearest và kiểm tra khoảng cách ô lưới. Sáu ngày đệm trước ngày build tránh ngày ERA5 mới nhất bị thiếu nửa ngày. Request khoảng dài được tính theo thời lượng, số biến, model và tọa độ. Ước tính nội bộ làm tròn lên, được giữ trong log cho từng lần thử.

Mặc định bắt đầu ở nhãn 2024-01-01 00:00 UTC. Khi build, kết thúc ở giờ hoàn chỉnh gần nhất theo UTC hệ thống. Các giờ chưa có bản ghi được giữ null. `--end-utc` dùng khi tái lập một lần chốt trước. [S3 schema](https://docs.openaq.org/aws/about) · [Open-Meteo API pricing](https://open-meteo.com/en/pricing)
