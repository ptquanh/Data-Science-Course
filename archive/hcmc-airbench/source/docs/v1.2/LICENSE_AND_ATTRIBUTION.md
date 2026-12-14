# Quyền sử dụng và ghi công theo nguồn

V1.2 được chuẩn bị để review trong workspace. Mỗi nguồn tiếp tục áp dụng điều khoản riêng. Các phép biến đổi gồm chuẩn hóa UTC và đơn vị, lọc và gắn cờ, lấy giá trị ô lưới, ghép bảng và tính chỉ số. Giữ bản ghi công này khi chuyển các bảng cho người được phép tiếp nhận.

| Nguồn | Điều khoản và ghi công |
|---|---|
| OpenAQ, CMT8 và One Verandah | OpenAQ điều phối dữ liệu quan trắc của AirGradient, Thomas Versteeg. Metadata đã lưu của location 3276359 ghi CC BY 4.0. Cần xác nhận phạm vi ghi công và giấy phép riêng của giai đoạn One Verandah trước khi phát hành công khai. [Location OpenAQ](https://explore.openaq.org/locations/3276359) · [Điều khoản OpenAQ](https://docs.openaq.org/about/terms) |
| HealthyAir v1 | CC BY 4.0. Rakholia, Le, Ho, Vu và Simon, *The HelthyAir Dataset: Outdoor Air Quality in Ho Chi Minh City, Vietnam*, Mendeley Data V1, 2022. HCMC-AirBench chuẩn hóa giờ địa phương Việt Nam, đơn vị và cờ. Dùng danh sách tác giả theo metadata của dataset v1. [Dataset gốc](https://doi.org/10.17632/pk6tzrjks8.1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| IEM METAR | Ghi công Iowa Environmental Mesonet, Iowa State University và nguồn VVTS/METAR. IEM lưu ý nhiều kết quả dựa trên nguồn thượng nguồn. Dữ liệu khí tượng dùng cho mô tả hoặc cho đặc trưng lịch sử với cutoff. [IEM Disclaimer](https://mesonet.agron.iastate.edu/disclaimer.php) · [IEM METAR archive](https://mesonet.agron.iastate.edu/request/download.phtml?network=VN__ASOS) |
| NOAA GEFS-Aerosols | Ghi NOAA/NCEP và NOAA Open Data Dissemination, kho GEFS. Chọn trường PM₂.₅ bề mặt, trích theo byte range, lấy ô gần nhất và lưu giá trị song tuyến tính tham khảo đã có trong V1. [Danh mục NOAA trên AWS](https://registry.opendata.aws/noaa-gefs/) · [Bài báo GEFS-Aerosols](https://doi.org/10.5194/gmd-15-5337-2022) |
| CAMS Global atmospheric composition forecasts | Copernicus Atmosphere Monitoring Service (CAMS), ECMWF, Atmosphere Data Store, DOI 10.24381/04a0b097. Truy xuất 11/12/2026, chọn PM₂.₅ bề mặt, lấy tọa độ ô và đổi kg m⁻³ sang µg m⁻³. Áp dụng điều khoản trên trang dataset. [Dataset ADS](https://doi.org/10.24381/04a0b097) · [Hướng dẫn ghi nguồn ECMWF](https://confluence.ecmwf.int/pages/viewpage.action?pageId=216491537) |

Generated using Copernicus Atmosphere Monitoring Service Information 2026.

AirGradient map và OpenAQ archive theo ngày trong biên bản tiến cứu có phạm vi và điều khoản riêng. Chúng được phân biệt với dữ liệu huấn luyện OpenAQ hourly. Các số đo và dự báo dẫn xuất trong review không được tuyên bố là dữ liệu vận hành hoặc sản phẩm được các nhà cung cấp chứng thực.
