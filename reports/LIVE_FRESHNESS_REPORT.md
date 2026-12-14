# Độ mới dữ liệu

Course snapshot sinh lúc 2026-12-13T16:36:32.307433+00:00 với 66 STALE.

Mỗi trạm trong snapshot có watermark riêng tại `freshness.csv`. Mốc Explorer là metadata lần thấy gần nhất, còn watermark PM2.5 là bản ghi thực đã nhập.

## Rolling Dataset

`data/rolling-demo/20261213T164540327373Z` có 4 STALE và 220 giờ-trạm khí tượng dự báo tương lai.

| Trạm demo | PM2.5 đã nhập UTC | Metadata Explorer UTC | Giờ khí tượng gần nhất UTC | Tuổi AQ (giờ) | Trạng thái |
|---|---|---|---|---:|---|
| openaq-3276359-cmt8 | 2026-12-09T17:00:00+00:00 | 2026-12-13T16:00:00Z | 2026-12-13T16:00:00+00:00 | 95.8 | STALE |
| openaq-1100 | 2026-12-10T05:00:00+00:00 | 2026-12-13T15:00:00Z | 2026-12-13T16:00:00+00:00 | 83.8 | STALE |
| openaq-4937213 | 2026-12-10T05:00:00+00:00 | 2026-12-13T16:00:00Z | 2026-12-13T16:00:00+00:00 | 83.8 | STALE |
| openaq-5522 | 2026-12-10T13:00:00+00:00 | 2026-12-13T13:00:00Z | 2026-12-13T16:00:00+00:00 | 75.8 | STALE |

Các mốc Explorer của nhóm demo được kiểm tra lại trong `demo-explorer.json` và không được dùng như số đo.

OpenAQ v3 hourly yêu cầu `OPENAQ_API_KEY`. Lượt tích hợp keyless trả HTTP 401. Open-Meteo IFS live đã được kiểm tra trên nguồn thật. Forecast PM2.5 báo stale khi dữ liệu đầu vào đã nhập quá cũ.
