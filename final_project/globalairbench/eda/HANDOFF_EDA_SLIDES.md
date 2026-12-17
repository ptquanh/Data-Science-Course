# Tài liệu Bàn giao — Bộ Slide EDA GlobalAirBench V2

Hướng dẫn này ghi lại quy trình dựng bản EDA tiếng Việt 14 slide từ snapshot v5. Bản nộp hiện tại là [deck tổng hợp tiếng Anh 38 slide](../GlobalAirBench_Full_Presentation.pptx), với phần EDA ở slide 11–23 và [lời thoại riêng](../GlobalAirBench_EDA_Speaker_Script_EN.md). Snapshot v6 dành cho các notebook thí nghiệm và báo cáo v3.

---

## 1. Dữ liệu nguồn & Schema chuẩn hiện hành

- **File dữ liệu chính**: `data/global_air_quality_v5.parquet`
- **Kích thước**: `5.824.351` dòng × `25` cột (`01/2020 → 11/2026`, UTC)
- **Phân tách `25` cột**:
  - **`16` cột gốc** (dùng cho phần Nguồn dữ liệu & EDA):
    - **OpenAQ (`6` cột)**: `station_id`, `latitude`, `longitude`, `datetime_utc`, `pm25`, `pm10`
    - **ERA5 / ECMWF (`10` cột)**: `elevation`, `temperature`, `humidity`, `wind_speed`, `wind_direction`, `precipitation`, `pressure`, `solar_radiation`, `boundary_layer_height`, `cloud_cover`
  - **`9` cột do pipeline tự tạo** *(không đưa vào EDA / bảng cột gốc)*:
    - `4` biến lịch: `local_hour`, `day_of_week`, `month`, `is_weekend`
    - `5` biến trễ / trung bình trượt PM2.5: `pm25_lag1`, `pm25_lag3`, `pm25_lag6`, `pm25_lag24`, `pm25_rolling_mean_24h`
- **Độ phủ trạm**: `457` mã `station_id` duy nhất (`0,00%` NULL) đặt trên `456` tọa độ `(latitude, longitude)` duy nhất trên `6` châu lục (`455` tọa độ có `1` trạm; `1` tọa độ tại Quito, Ecuador có `2` `station_id` khác nhau cùng vị trí). `80,9%` tọa độ (`369/456`) nằm ở Bắc bán cầu.
- **Các chỉ số EDA cốt lõi đã xác minh trên `global_air_quality_v5.parquet`**:
  - **Dữ liệu thiếu**: chỉ `2/16` cột gốc có NULL — `pm25` thiếu `3,17%` (`184.498` dòng; `6,8%` ở Châu Âu, gần `0%` ở Châu Á/Phi/Nam Mỹ) và `pm10` thiếu `70,04%` (`4.079.649` dòng; `21,7%` ở Úc, `56,8%` ở Châu Âu, `85,5–96,1%` ở các châu lục còn lại). `14/16` cột gốc còn lại (`station_id`, tọa độ, thời gian, `10` biến ERA5) đầy đủ `100%`.
  - **Nồng độ PM2.5 & PM10 toàn cục**:
    - `pm25`: Trung vị `9,2 µg/m³`, Trung bình `19,57 µg/m³`, Max `3.333,6 µg/m³` (`5.639.853` giờ hợp lệ). Số liệu mô tả trước đây chia các giờ đo thành ba nhóm nồng độ. Các biểu đồ EDA hiện hành dùng phép so sánh riêng cho từng phát hiện, trên dữ liệu năm 2025.
    - `pm10`: Trung vị `13,59 µg/m³`, Trung bình `20,06 µg/m³`, Max `2.232,0 µg/m³` (`1.744.702` giờ hợp lệ).
  - **Trung vị PM2.5 cấp trạm & tỷ lệ giờ `> 35 µg/m³` theo châu lục**:
    - Châu Á (`130` tọa độ): Med `21,55`, `37,8%` giờ `> 35 µg/m³`
    - Châu Phi (`75` tọa độ): Med `18,00`, `21,3%` giờ `> 35 µg/m³`
    - Châu Âu (`148` tọa độ có PM2.5 / `150` tổng): Med `8,10`, `9,5%` giờ `> 35 µg/m³`
    - Nam Mỹ (`31` tọa độ): Med `4,85`, `6,7%` giờ `> 35 µg/m³`
    - Bắc Mỹ (`45` tọa độ): Med `4,80`, `1,9%` giờ `> 35 µg/m³`
    - Châu Đại Dương (`25` tọa độ): Med `4,20`, `0,9%` giờ `> 35 µg/m³`
  - **Sản lượng theo năm (`2020 → 2026`)**: `0,23M` (`2020`), `0,19M` (`2021`), `0,20M` (`2022`), `0,34M` (`2023`), `1,01M` (`2024`), `1,65M` (`2025`), `2,21M` (`2026`). Giai đoạn `2024–2026` chiếm `83,5%` tổng số dòng. Lưu ý tháng `07–08/2022` thiếu dữ liệu `pm25`.

---

## 2. Bản trình chiếu chính

Quy trình dựng tạo bản EDA tiếng Việt **14 slide** tại `build/eda/GlobalAirBench_EDA_v4_ERA5_Morph.pptx`. Hai slide tổng quan cũ ở vị trí 11–12 đã được bỏ. Bốn slide EDA trước đây ở vị trí 13–16 nay là slide 11–14.

**Tên Đặng Thành Tài xuất hiện ở góc trên bên phải của cả 14 slide.** Cả bộ dùng nhãn **“Phần 2 – EDA”**. Slide 2–10 giới thiệu nguồn dữ liệu và minh họa OpenAQ/ERA5. Bốn slide phân tích nằm ở vị trí 11–14.

> Dữ liệu nguồn để build bản chính là `global_air_quality_v5.parquet`.

### Câu hỏi mở đầu và kết quả PM2.5 toàn kỳ

- **Slide 1 mở đầu bằng “PM2.5 biến động đến mức nào?”** Hai ô số liệu đặt **mức điển hình 9,2 µg/m³** (trung vị) cạnh **số đo cao nhất 3.333,6 µg/m³**. Cả hai tính trên 5.639.853 số đo PM2.5 theo giờ từ 01/2020 đến 11/2026 (UTC).
- **Slide 14 trả lời bằng biểu đồ phân bố toàn kỳ.** Bốn cột cam biểu thị **372.454 số đo (6,6%) vượt 54 µg/m³**. Ngưỡng trên tính chung cho toàn bộ dữ liệu theo quy tắc Tukey, với Q1 = 4,0, Q3 = 24,0 và IQR = 20,0 µg/m³. Cột cuối gộp các số đo trên 94,5 µg/m³.
- **Năm 2025 có giá trị cực đại lớn nhất.** Trạm `openaq-1763978` ghi nhận **3.333,6 µg/m³** lúc **13:00 UTC ngày 14/08/2025** và **138 số đo trên 3.000 µg/m³** trong tháng 8. Trung vị toàn kỳ của trạm là 5,3 µg/m³. Bản ghi gốc OpenAQ xác nhận giá trị đỉnh đã được báo cáo. Cần đối chiếu cờ chất lượng hoặc hồ sơ vận hành để xác định nguyên nhân. [Bản ghi OpenAQ ngày 14/08/2025](https://openaq-data-archive.s3.amazonaws.com/records/csv.gz/locationid=1763978/year=2025/month=08/location-1763978-20250814.csv.gz).

| Năm | Tỷ lệ số đo vượt 54 µg/m³ | Số đo cao nhất (µg/m³) |
|---|---:|---:|
| 2020 | 9,4% | 988,0 |
| 2021 | 10,3% | 1.002,0 |
| 2022 | 8,1% | 1.000,0 |
| 2023 | 6,2% | 1.000,0 |
| 2024 | 6,2% | 1.009,0 |
| 2025 | 6,2% | 3.333,6 |
| 2026 (đến hết tháng 11) | 6,5% | 2.205,7 |

### Hiệu ứng mới ở slide 4, 7, 9 và 10

| Slide | Trình tự khi trình chiếu |
|---|---|
| **4 · Trạm OpenAQ** | Bốn lần bấm đầu lần lượt hiện kinh độ, vĩ độ, mã trạm và giờ đo UTC. Hai thẻ tọa độ ở hàng trên, hai thẻ còn lại ở hàng dưới. Đường kinh độ vẽ từ trên xuống, đường vĩ độ vẽ từ trái sang phải trên quả cầu cùng lúc với thẻ tương ứng. Lần bấm thứ năm chạy lần lượt nút trượt PM2.5 và PM10. Mỗi thanh được tô từ trái sang phải theo vị trí của nút trượt. |
| **7 · Ô lưới Warsaw** | Khi Earth Zoom dừng, chấm màu cam và nhãn **Trạm OpenAQ** xuất hiện tại vị trí trạm trên ảnh vệ tinh (52,238607°N, 20,990778°E). Lần bấm đầu vẽ cạnh trên từ trái sang phải rồi khép khung theo chiều kim đồng hồ. Khung thu về ô mẫu, phần trong được tô màu và nhãn **31 km²** hiện ở giữa. Lần bấm thứ hai vẽ kinh độ từ trên xuống dưới rồi vĩ độ từ trái sang phải, cả hai đường đều kéo qua toàn bộ slide. Lần bấm thứ ba chạy chuỗi 22 khung hình nghiêng cách nhau 80 ms và kết thúc ở ô lưới 3D để Morph sang slide 8. |
| **9 · Quan trắc theo độ cao** | Sau Morph từ slide 8, mặt đất và biển hiện mốc **0 m**. Ba lần bấm kế tiếp đánh dấu các góc của từng mặt lưới và hiện lần lượt **4 km**, **11 km** và **80+ km** bên cạnh mô hình. Các thẻ bên phải ghi tên tầng và thiết bị. |
| **10 · Tổng hợp 4D-Var** | Lần bấm đầu hiện dữ liệu quan trắc. Ba lần nhấn mũi tên tiếp theo lần lượt hiện **Dự báo nền**, **So khớp và điều chỉnh**, rồi **Giá trị tái lập tối ưu**. Lần thứ năm hiện bản ghi ERA5 đầu ra. |

### Cấu trúc 14 slide của bản chính

- **Slide 1** là trang bìa **“Phần 2 – EDA”**, dùng câu hỏi và hai số liệu mở đầu nêu ở mục trên.
- **Slide 2** so sánh hai nguồn dữ liệu, OpenAQ có sáu cột và ERA5 có mười cột.
- **Slide 3–10** trình bày chuỗi 3D và Morph. Bảng trên ghi trình tự hiệu ứng chi tiết của slide 4, 7, 9 và 10.
  - **Slide 3**: Quả cầu quay một vòng theo chiều kim đồng hồ khi nhìn từ cực Bắc. Các chấm quan trắc hiện khi tọa độ đi qua trục dọc tưởng tượng ở giữa quả cầu, rồi tiếp tục quay cùng bề mặt. Chú thích ghi 457 trạm OpenAQ tại 456 vị trí. PowerPoint chuyển từ GIF sang ảnh tĩnh sau 13,05 giây. Một lần bấm hiện nhãn trạm Warsaw.
  - **Slide 5**: Quả cầu đứng yên lúc vào slide. Sau lần bấm đầu, lưới cuộn từ Bắc xuống Nam trong lúc quả cầu xoay một vòng. Sau 7,8 giây, PowerPoint chuyển sang ảnh tĩnh 1.920 × 1.920 pixel dùng chung ở slide 5–7.
  - **Slide 6**: Mỗi lần bấm hiện một thẻ ERA5 cùng minh họa chuyển động trên toàn slide. Thứ tự đi từ trái sang phải qua hàng trên rồi hàng dưới. Nhiệt bốc lên, hơi ẩm trôi ngang, luồng gió lướt, mũi tên đi cùng hướng, lớp biên nâng nhẹ, mưa rơi, các đường đẳng áp dịch chuyển, tia nắng xòe, mây vệ tinh trôi qua và đường nét địa hình hiện lên. Hiệu ứng tự mờ sau mỗi lượt.
  - **Slide 8** hiện các tầng khí quyển của ô lưới. Morph 1,15 giây đưa bốn mặt lưới sang phối cảnh mô hình quan trắc ở slide 9.
- **Slide 11** đếm toàn bộ bản ghi từ tháng 01/2020 đến tháng 11/2026. **Slide 12–13** dùng dữ liệu năm 2025. **Slide 14** dùng toàn bộ số đo PM2.5 từ tháng 01/2020 đến tháng 11/2026. Cả bốn slide có biểu đồ chỉnh sửa được trong PowerPoint và ghi chú về cách tính.
  - **Slide 11** có biểu đồ cột đếm bản ghi theo năm và biểu đồ tròn chia 5.824.351 bản ghi theo sáu châu lục. Số bản ghi tăng từ 342.976 năm 2023 lên 1.009.383 năm 2024. Châu Âu đóng góp nhiều nhất với 2.608.546 bản ghi (44,8%). Năm 2026 tính đến hết tháng 11.
  - **Slide 12**: Mức PM2.5 điển hình chênh gần 10 lần giữa các điểm đo tại Pakistan và Nhật Bản trong mẫu. Biểu đồ cũng cho thấy kết quả của nhóm Việt Nam và Thái Lan.
  - **Slide 13**: 62 trong 75 điểm đo ở châu Âu ghi nhận mức PM2.5 tháng 1–2 cao hơn tháng 7–8.
  - **Slide 14** trình bày phân bố PM2.5 toàn kỳ và đánh dấu cụm cực trị năm 2025. Mục trên ghi ngưỡng ngoại lệ, số liệu theo năm và thông tin trạm cần kiểm tra.

---

## 3. Script nguồn & Thư mục tài nguyên

- **`scripts/eda/build_eda_slides.py`**:
  - Đọc trực tiếp `global_air_quality_v5.parquet`, tính `EdaSummary`, vẽ biểu đồ và cung cấp `build_base_v5_presentation()` để dựng các slide nền.
- **`scripts/eda/build_eda_slides_morph.py`**:
  - Dựng bản trung gian 16 slide, gắn Morph và nhúng media qua PowerPoint COM. Sau đó gắn chuyển động, nhúng tám chuỗi khung hình khí tượng và chuỗi khung nghiêng tại Warsaw, rồi hoàn thiện bản chính 14 slide.
- **`scripts/eda/embed_era5_motion.py`**: Dựng và nhúng các chuỗi PNG trong suốt cho tám biến trên slide 6. Chuyển động tính lại theo từng khung ở nhịp 48 ms. Tốc độ gió và lượng mưa dùng hiệu ứng PowerPoint sẵn có.
- **`scripts/eda/refine_eda_motion.py`** sắp xếp các thẻ, tạo chuyển động cho nút trượt ở slide 4 và ghép bốn mặt lưới qua Morph ở slide 8–9.
- **`scripts/eda/polish_eda_walkthrough.py`** thêm tên người trình bày, đặt nhãn “Phần 2 – EDA”, đặt chấm trạm Warsaw, hoàn thiện hiệu ứng ở slide 4, 7, 9 và 10, rồi bỏ hai slide tổng quan và đánh lại số trang.
- **`scripts/eda/render_warsaw_approach.py`**: Dùng Blue Marble, Sentinel-2 cloudless và ảnh mây minh họa để dựng `warsaw_approach.mp4` bằng FFmpeg. Bản PowerPoint dùng `warsaw_earth_zoom.gif` tự chạy, sau đó hiện `warsaw_approach_still.jpg`. Khung vuông dùng độ dài cạnh tính theo diện tích vùng minh họa, hiệu chỉnh theo vĩ độ của hình chiếu Web Mercator.
- **`assets/warsaw_cloud.png`** là lớp mây minh họa dùng cho đoạn Warsaw và hiệu ứng mây.
  - Prompt của lớp mây, tạo bằng công cụ ImageGen tích hợp: “Create a single landscape 16:9 photorealistic aerial cloud texture for a cinematic camera descent shot over Warsaw. Straight-down aerial view of dense soft white stratocumulus, natural three-dimensional softly lit billows, delicate blue-gray shadow between banks, daylight, foreshortened cloud masses of different scales near the sides and a thinner cloud opening toward the center. Isolated cloud field on genuine transparent alpha, with feathered semi-transparent cloud edges and a few fully transparent gaps. The frame is mostly cloud, with no ground, buildings, Earth sphere, horizon, stars, lettering, or symbols. Natural photographic realism, no graphic outlines. The cloud is a compositing element for a full-screen educational PowerPoint sequence.”
- **`scripts/eda/apply_morph_and_icons.ps1`**:
  - Script PowerShell dùng PowerPoint COM nhúng `46` media, gán `MainSequence` animations, xác minh `EntryEffect = 3954` (Morph) và xuất ảnh của bản trung gian 16 slide. Lưu ý script kiểm tra `$pp.Presentations.Count -eq 0` trước khi `$pp.Quit()`.
- **`scripts/eda/render_era5_diorama.py`**:
  - Render chuỗi khung hình 3D quả cầu xoay và diorama `5` thiết bị đo cho Slide `3–10` lưu trong `build/eda/media/`.
- **`scripts/eda/build_eda_insights.py`** và **`scripts/eda/build_eda_insights.mjs`**:
  - Tính lại bốn phát hiện từ Parquet và cập nhật slide 11–14 của bản chính khi truyền tên file ở cuối lệnh. Bước này giữ tên người trình bày và hiệu ứng Morph.
- **Tài nguyên nguồn** nằm trong `final_project/globalairbench/eda/assets/`, gồm bảng địa lý trạm, ranh giới Natural Earth, ảnh NASA Blue Marble và lớp mây. Ảnh vệ tinh Warsaw lấy từ Sentinel-2 cloudless của EOX. Biểu đồ, media render và ảnh xem trước được ghi vào `build/eda/`.

---

## 4. Quy trình build lại & kiểm tra khi chỉnh sửa tiếp

Chạy từ gốc repo trên Windows có PowerPoint desktop. Đặt snapshot v5 tại `data/global_air_quality_v5.parquet`. Cài `pandas`, `pyarrow`, `matplotlib`, `numpy`, `python-pptx`, `lxml`, `Pillow` và `opencv-python` trong môi trường Python. Bước render chuyển cảnh Warsaw cần FFmpeg và truy cập máy chủ ảnh vệ tinh.

1. **Đóng bản chính trong PowerPoint** để script có thể ghi vào file.
2. **Build lại toàn bộ bản chính 14 slide** bằng lệnh dưới đây và lưu tài nguyên 3D/SVG vào `build/eda/media/`.
   ```powershell
   python scripts/eda/build_eda_slides_morph.py
   ```
   Thêm `--reuse-assets` khi đã có đầy đủ media trong `build/eda/media/` và muốn dùng lại.
3. **Cập nhật lại bốn slide EDA sau khi build bản chính.** Nếu chỉ sửa EDA, đóng bản chính rồi chạy trực tiếp bước này. Dùng các đường dẫn Node, thư mục gói Node và Python do `load_workspace_dependencies` trả về, cùng đường dẫn thư mục của skill Presentations.
   ```powershell
   python scripts/eda/build_eda_insights.py --node $runtimeNode --node-modules $runtimeNodeModules --presentation-skill $presentationsSkill --validation-python $runtimePython build/eda/GlobalAirBench_EDA_v4_ERA5_Morph.pptx
   ```
   Tùy chọn `--output-dir` xuất sang thư mục khác để kiểm tra trước.
4. **Kiểm tra sau build**
   - Xuất PNG từ file đã cập nhật bằng PowerPoint để rà bốn slide EDA. Ảnh từ bước `apply_morph_and_icons.ps1` phản ánh trạng thái trước khi cập nhật EDA.
   - Đảm bảo không xuất hiện lại các thông tin cũ của `v4`: `global_air_quality_v4`, `19 cột`, `28 cột`, `NO2`, `O3`, `SO2`, `CO`, `6 chất`, `9,40M`, `log10`, `Skew`, `P95`.

---

## 5. Yêu cầu & Ràng buộc phong cách của Người dùng (Cần giữ vững)

1. **Thời lượng thuyết trình `7–8` phút**: Phần EDA phải thật gọn (hiện tại `4` slide), dùng biểu đồ và phép tính cơ bản, dễ nói thành lời ngay trên sân khấu — không thêm lại `10` biểu đồ ERA5, `boxplot`, `heatmap` hay biến đổi logarit.
2. **Giữ nguyên phần `3D/Morph` (Slide `3–10`)**: Không xóa hoặc làm đơn giản hóa các hiệu ứng quả cầu xoay, lưới `0,25°`, `137` tầng và mô hình 3D chuyển động ở Slide `9` trừ khi user yêu cầu.
3. **Ranh giới Tiền xử lý vs. EDA**: Không đưa lag `1h/3h/6h/24h`, rolling `24h`, biến lịch hay slide khuyến nghị tiền xử lý vào deck EDA; không nhắc lại câu mô tả cột dẫn xuất dưới đáy Slide `2`.
4. **Văn phong tiếng Việt tự nhiên**: Tránh lối viết sượng/jargon AI trong bảng và nhãn; dùng thuật ngữ rõ ràng, gần gũi với người nghe.
