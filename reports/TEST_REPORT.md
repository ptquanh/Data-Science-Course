# Kết quả kiểm thử

## Đơn vị và tích hợp nguồn thật

`unit-test.txt`

```text
ss...........                                                            [100%]
=========================== short test summary info ===========================
SKIPPED [1] tests\test_live_integration.py:19: Opt-in provider integration
SKIPPED [1] tests\test_live_integration.py:63: Opt-in provider integration
11 passed, 2 skipped in 5.27s
```

`integration-test.txt`

```text
.s                                                                       [100%]
=========================== short test summary info ===========================
SKIPPED [1] tests\test_live_integration.py:72: Authenticated OpenAQ live integration blocked by HTTP 401
1 passed, 1 skipped in 10.81s
```

Xác minh snapshot từ đĩa, SHA-256 và đếm lại bằng DuckDB đạt **1,707,090 dòng** và **1,183,193 PM2.5 hợp lệ**.

Fault-injection của checkpoint HCMC-AirBench đạt **22** kịch bản, dùng fixture local và thư mục kết quả riêng. Wheel GlobalAirBench đã cài vào thư mục test và chạy CLI.

## Smoke forecast

- Replay `OK`, **24 giờ đích** từ model `lgbm-pm25-hourly-v1`. Origin UTC `2026-12-09T17:00:00+00:00`.
- Operational `STALE`, **0 giờ đích**. PM2.5 đầu vào mới nhất `2026-12-09T17:00:00+00:00`.
- Tích hợp OpenAQ v3 xác thực được đánh dấu blocked/skip khi thiếu key.
- S3 tải lặp lại trong live test không tải thêm object hợp lệ. Kết quả chạy Rolling lần hai lưu trong `rolling-repeat.txt` của ZIP review.

## Đối chiếu +24 giờ trên pilot

Cùng **14,675** nhãn test quan trắc của **5** trạm. Đây là đánh giá hồi cứu, chưa xác minh khả dụng as-of.

| Cấu hình | MAE (µg/m³) | RMSE (µg/m³) | MAE trung bình theo trạm |
|---|---:|---:|---:|
| E0_persistence | 5.601 | 12.685 | 5.145 |
| E1_PM25_global | 5.244 | 11.925 | 4.850 |
| E1_PM25_local | 5.140 | 12.263 | 4.700 |
| E2_AQ_global | 5.268 | 11.927 | 4.859 |
| E2_AQ_local | 5.137 | 12.196 | 4.695 |
| E3_AQ_ERA5_global | 5.264 | 11.985 | 4.865 |
| E3_AQ_ERA5_local | 5.132 | 12.153 | 4.687 |

## Kiểm tra xếp hạng khung giờ

Replay CMT8 dùng khoảng 2 giờ với 22 khung có thể xếp hạng. Đã đối chiếu nhãn quan trắc với random, earliest và historical pattern trên cùng tập khung hợp lệ. Kết quả một origin lưu trong `recommendation-replay.json`.
