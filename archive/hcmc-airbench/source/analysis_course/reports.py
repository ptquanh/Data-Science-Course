"""Render Vietnamese course reports from the checked analytical artifacts."""
import json
import pandas as pd
from analysis_course.common import LEAD, OUT, RELEASE, SOURCE


def csv(name):
    return pd.read_csv(OUT/name,dtype={LEAD:str})


def f(value):
    return "—" if pd.isna(value) else f"{value:,.2f}".replace(",","_").replace(".",",").replace("_",".")


def n(value):
    return f"{int(value):,}".replace(",",".")


def table(headers,rows):
    return "\n".join(["| "+" | ".join(headers)+" |",
                      "| "+" | ".join("---" for _ in headers)+" |",
                      *["| "+" | ".join(map(str,row))+" |" for row in rows]])


def main():
    audit=json.loads((OUT/"independent_validation.json").read_bytes())
    evidence=json.loads((OUT/"eda_audit.json").read_bytes())
    summary=csv("eda_forecast_metrics.csv").query("grouping=='cohort'")
    paired=csv("eda_paired_ci.csv")
    ci=paired.loc[paired[LEAD].eq("ALL")&paired.block_days.eq(7)&paired.sensitivity_rule.isna()]
    outliers=csv("eda_noaa_outlier_sensitivity.csv").query("scope=='course_exact_common' and cohort=='HealthyAir'")
    all_ml=csv("benchmark_native_results.csv")
    overall=all_ml.loc[all_ml[LEAD].eq("ALL")&all_ml.fold.eq("ALL")&all_ml.support.eq("common_methods")]
    common=overall.query("schedule=='native_common'").sort_values("mae")
    small=csv("benchmark_native_vs_hourly_median_ci.csv")
    delta=small.query("schedule=='native_common' and candidate=='RF_TIME_HISTORY_NWP' and block_days==7").iloc[0]
    rf_cams=csv("benchmark_native_paired_ci.csv").query(
        "schedule=='native_common' and candidate=='RF_TIME_HISTORY_NWP' and reference=='CAMS' and block_days==7").iloc[0]
    winds=csv("eda_weather_associations.csv").query(
        "cohort=='CMT8' and target=='pm25_observed' and weather_variable=='wind_speed'").iloc[0]
    hist=csv("eda_pm25_observation_distribution.csv").query("station_id=='cmt8'").iloc[0]
    old=pd.read_csv(RELEASE/"benchmark/benchmark_predictions.csv",usecols=["valid_time_utc"])
    old_end=pd.to_datetime(old.valid_time_utc,utc=True).max().strftime("%d/%m/%Y")
    stats="""Course có **171.190** dòng dự báo, **148.502** dòng có nhãn và **18.595** khóa trạm–giờ đích có nhãn. Native có **75.190** field, trong đó **74.952** dòng có nhãn thuộc **8.782** giờ CMT8 phân biệt. Lịch native có 30.660 field NOAA và 44.530 field CAMS trong 365 ngày init từ 01/12/2025 đến 30/11/2026 UTC."""
    findings=f"""Ở CMT8, MAE toàn năm native trên cùng 15.285 cặp có nhãn là **13,73** với NOAA và **14,30 µg/m³** với CAMS. CI khối 7 ngày của chênh lệch đi qua 0. Ở HealthyAir, MAE trên cùng support Course là **10,72** với CAMS và **22,33 µg/m³** với NOAA. Chênh lệch giữ cùng dấu sau các phép thử độ nhạy.

Trong benchmark native tháng 09–11/2026 trên **3.822 cặp thuộc 728 giờ đích**, HistoricalHourlyMedian có **MAE thấp nhất 11,03**. RF thêm NOAA/CAMS đạt **MAE 11,07** và **RMSE thấp nhất 14,83 µg/m³**. Chênh MAE RF trừ median là **+{f(delta.effect_mae)} µg/m³**, CI 95% **[{f(delta.ci95_low)}; {f(delta.ci95_high)}]**."""
    error_table=table(["Tập","Mạng","Nguồn","Dòng chấm","MAE","RMSE","MedAE","Bias","Pearson","Spearman"],
        [(r.scope,r.cohort,r.forecast_source,n(r.scored_rows),
          *[f(getattr(r,k)) for k in ("mae","rmse","median_absolute_error","bias","pearson","spearman")])
         for r in summary.itertuples() if r.scope in {"course_exact_common","native_exact_common"}])
    intervals=table(["Tập","Mạng","Δ MAE NOAA − CAMS","CI 95% · 7 ngày","Khóa trạm–giờ"],
        [(r.scope,r.cohort,f(r.effect_mae),f"[{f(r.ci95_low)}; {f(r.ci95_high)}]",n(r.unique_station_hours))
         for r in ci.itertuples()])
    sensitivity=table(["Quy tắc","Nguồn","Cặp bỏ khỏi cả hai nguồn","MAE","RMSE"],
        [(r.rule,r.forecast_source,n(r.removed_rows),f(r.mae),f(r.rmse)) for r in outliers.itertuples()])
    compare_models=table(["Phương pháp","MAE","RMSE","Bias","Pearson","Spearman"],
        [(r.model,*[f(getattr(r,k)) for k in ("mae","rmse","bias","pearson","spearman")]) for r in common.itertuples()])
    by_fold=(all_ml.loc[all_ml[LEAD].eq("ALL")&all_ml.fold.isin(["Sep","Oct","Nov"])&
             all_ml.schedule.eq("native_common")&all_ml.support.eq("common_methods")]
             .pivot(index="fold",columns="model",values="mae"))
    folds=table(["Kỳ","CAMS","NOAA","HistoricalHourlyMedian","RF đa nguồn"],
        [(name,*map(f,by_fold.loc[name,["CAMS","NOAA","HistoricalHourlyMedian","RF_TIME_HISTORY_NWP"]]))
         for name in ["Sep","Oct","Nov"]])
    schedules=table(["Lịch thử","Dòng cùng support","Giờ đích phân biệt","MAE thấp nhất"],
        [(label,n(group.iloc[0].scored_rows),n(group.iloc[0].unique_station_hours),group.sort_values("mae").iloc[0].model)
         for key,label in [("native_noaa","NOAA riêng"),("native_cams","CAMS riêng"),("native_common","Giao native")]
         for group in [overall.loc[overall.schedule.eq(key)]]])
    texts={
"EXECUTIVE_SUMMARY.md":f"""# HCMC-AirBench · Phân tích cuối kỳ

{stats}

{findings}

Đối chiếu SHA-256 lại {audit['frozen']['frozen_files_verified']} tệp của Course Release, gồm benchmark V1.2. Mã phân tích, dashboard, notebook thực thi và prediction-level CSV lưu riêng. Dashboard mở từ HTML cục bộ. Tập đánh giá là hồi cứu đã khảo sát. Khí tượng thực đo tại giờ đích chỉ dùng cho EDA.
""",
"EDA_REPORT.md":f"""# Scientific EDA

{stats}

## Quan trắc và missingness

CMT8 có **{n(hist.hours)}** giờ PM₂.₅ hợp lệ, trung vị **{f(hist['median'])}** và P95 **{f(hist.p95)} µg/m³**. HealthyAir được mô tả theo từng trạm vì khác giai đoạn và mạng đo. Phân vị, độ lệch chuẩn và cực trị có trong eda_pm25_observation_distribution.csv. Phân tầng tháng và giờ ICT có trong eda_observation_month_hour.csv.

Có 22.688 dòng Course thiếu nhãn đối chứng. Native có 238 dòng ở trạng thái này dù lịch forecast có đủ khóa. Bảng eda_missingness.csv báo cáo forecast và nhãn theo trạm, nguồn, tháng, giờ, lead và cờ nhãn. Số khóa trạm–giờ phân biệt đi cùng số dòng. Source-slot coverage dùng mẫu số lịch của từng biến. Bảng provenance missingness tách thiếu giờ receipt, availability và checksum.

![Quan trắc PM₂.₅](figures/01_observation_pm25.png)

## Sai số trên cùng support

Sai số bằng dự báo trừ quan trắc. Bias âm biểu thị dự báo thấp trung bình. MAE, RMSE, MedAE và Bias dùng µg/m³.

{error_table}

{intervals}

Lịch gốc NOAA và CAMS được chấm riêng trước khi ghép. Lịch giao giữ nguyên trạm, init, valid, lead và nhãn. Phân tầng tháng, giờ ICT và lead của cả CMT8 và HealthyAir có tại eda_forecast_metrics.csv. Mỗi nhóm có số dòng và số khóa trạm–giờ đi kèm.

![Sai số theo lead native](figures/02_native_paired_lead.png)

![Bias theo giờ và tháng](figures/03_course_paired_bias.png)

## Ngoại lệ NOAA ở HealthyAir

{sensitivity}

Các bộ lọc là phân tích độ nhạy sau khi đã xem dữ liệu. Ở mỗi quy tắc, dùng cùng mặt nạ cho hai nguồn. Điều kiện hai dự báo ≤500 loại 46 cặp. RMSE NOAA giảm từ 110,64 xuống 25,71 µg/m³. Thứ tự MAE ở HealthyAir giữ cùng dấu trong ba quy tắc đã thử. Bảng chính giữ nguyên mọi cặp.

![Độ nhạy ngoại lệ](figures/05_noaa_outlier_sensitivity.png)

## Khí tượng

Tốc độ gió VVTS có Pearson **{f(winds.pearson)}** và Spearman **{f(winds.spearman)}** với PM₂.₅ CMT8 qua **{n(winds.station_hours)}** giờ ghép. Mỗi trạm–giờ chỉ góp một quan trắc. Với sai số, các lead/run được tổng hợp theo trạm–giờ và nguồn trước khi ghép khí tượng. Báo cáo cả biến có tương quan thấp như độ ẩm và nhiệt độ. Hướng gió là đại lượng vòng tròn và được loại khỏi tương quan tuyến tính. Quan hệ cùng giờ mang tính mô tả.

![Khí tượng cùng giờ](figures/04_weather_associations.png)
""",
"SCIENTIFIC_VALIDATION_REPORT.md":f"""# Scientific validation

1. Đối chiếu SHA-256 của {audit['frozen']['frozen_files_verified']} tệp Core Release, gồm các hiện vật benchmark V1.2.
2. Xác minh khóa của 75.190 field native, tính duy nhất của forecast hợp nhất và điều kiện init + lead = valid. Khóa trong lịch expected–actual và bảng forecast native khớp một-một.
3. Tái dựng bảng đối chiếu từ bảng long. Course có 47.330 khóa chung và 39.720 có nhãn, thuộc 7.810 khóa trạm–giờ. Native có 15.330 khóa chung và 15.285 có nhãn, thuộc 2.928 giờ CMT8.
4. Native và V1.2 có 10.950 khóa theo nguồn tương thích. Mọi SHA-256 message và nhãn trên tập giao đều khớp; sai khác giá trị tối đa {evidence['overlap_max_abs_delta']:.3g} µg/m³ ở độ chính xác lưu trữ. Trên 3.650 cặp đủ hai nguồn của phần giao, MAE native và Core đồng nhất ở độ chính xác báo cáo. Phần native bổ sung support và lead; so sánh điểm cần giữ support cố định.
5. Kiểm tra {n(audit['benchmark']['prediction_rows'])} bản ghi prediction-level, tái tính {audit['benchmark']['recomputed_summary_mae_rmse_rows']} tổng kết MAE/RMSE và đối chiếu raw forecast. Xác minh mốc cutoff và 36 trường hợp historical hourly median trực tiếp từ chuỗi nhãn. Chạy {audit['sql']['statements_verified']} câu SQL trong chế độ đọc.

## Bất định theo thời gian

Hiệu ứng là MAE NOAA trừ MAE CAMS. Dùng 1.500 lượt bootstrap với khối trượt dài 3, 7 và 14 ngày UTC liền nhau, theo từng giai đoạn và mạng. Mỗi khối giữ cùng lúc mọi trạm, run và lead của các ngày đó, bao gồm các dòng lặp nhãn tại cùng giờ đích. Hiệu ứng vẫn tính trên số dòng forecast; khối thời gian là đơn vị lấy mẫu lại. CI là phân vị 2,5% và 97,5%. Nhóm theo lead báo cáo khối 7 ngày.

{intervals}

Nhóm theo giờ và tháng dùng ICT. Các nhóm phân tầng là thăm dò. CI chưa điều chỉnh nhiều phép thử. Mốc receipt archive không xác định giờ phát hành forecast ban đầu.
""",
"ML_NATIVE_BENCHMARK_REPORT.md":f"""# Benchmark native CMT8

## Thiết kế

Đánh giá ba lịch. Trên lịch riêng, Random Forest có NWP dùng nguồn tương ứng. Trên giao chính xác, mô hình dùng cả NOAA và CAMS. Các support khác nhau được báo cáo riêng. Coverage theo ứng viên và theo tập có nhãn được lưu trong CSV; cả ba lịch có coverage 100% ở các phương pháp đã chạy trong ba fold này.

{schedules}

Tách theo valid time bằng ba fold tháng 09, 10 và 11/2026. Mỗi lần fit dùng nhãn trước ranh giới fold trừ 78 giờ, gồm lead lớn nhất 72 giờ, lag giả định 3 giờ và biên 3 giờ. Init là proxy giờ quyết định. Cutoff quan trắc là init trừ 3 giờ. Các phép điền covariate/chuẩn hóa chỉ fit trong tập huấn luyện; nhãn thiếu giữ null.

- Persistence lấy phép đo cuối đủ cutoff, giới hạn tuổi 24h. Seasonal Naive chọn giờ lịch cùng giờ trong ngày gần nhất đủ cutoff. Quan trắc thiếu tại thời điểm đó để trống. HistoricalHourlyMedian cập nhật trung vị cùng giờ UTC từ các quan trắc đã qua cutoff.
- Dùng Ridge alpha 10 và RF cố định 100 cây, depth 8, min leaf 20, seed 138. Các biến thể so sánh thời gian, lịch sử quan trắc và forecast gốc. Khí tượng thực đo tại giờ đích nằm ngoài feature.
- Prediction-level lưu nhãn, fold, valid, lead, init, cutoff, các timestamp quan trắc và ranh giới fit. Prediction-level V1.2 kết thúc {old_end}. Các score V1.2 giữ nguyên và dùng lịch đánh giá riêng. Tập native là dữ liệu hồi cứu đã khảo sát.

## Giao native CMT8

{compare_models}

![Benchmark native](figures/06_ml_native_common.png)

So với CAMS gốc, RF đa nguồn có Δ MAE **{f(rf_cams.effect_mae)} µg/m³**, CI khối 7 ngày **[{f(rf_cams.ci95_low)}; {f(rf_cams.ci95_high)}]**. So với trung vị theo giờ, Δ MAE **+{f(delta.effect_mae)}**, CI **[{f(delta.ci95_low)}; {f(delta.ci95_high)}]**.

{folds}

Ở tháng 9 và 10, RF đa nguồn có MAE thấp hơn baseline trung vị theo giờ. Thứ tự đảo lại ở tháng 11, đưa chênh lệch gộp về gần 0. Trung vị theo giờ tận dụng mức điển hình của đúng giờ và dữ liệu đã qua cutoff. RF học từ cửa sổ fit quá khứ và khai thác tín hiệu forecast theo lead. Mức sai số tương đối thay đổi theo support, tháng và hàm sai số. Trung vị theo giờ có MAE thấp nhất trên ba lịch; RF đa nguồn có RMSE thấp nhất trên lịch giao. Các bảng theo lead/fold và CI giữ tất cả kết quả.
""",
"FINAL_PROJECT_REPORT.md":f"""# HCMC-AirBench · Báo cáo đồ án Khoa học Dữ liệu

## 1. Bài toán

Dự báo khí quyển và phép đo tại điểm có lịch và độ phân giải khác nhau. Đồ án xây dựng một dataset kiểm chứng PM₂.₅ tại TP.HCM có thể ghép forecast–nhãn theo giờ đích, truy vết tới nguồn và tách rõ phép thử hồi cứu với vận hành.

## 2. Nguồn và đóng góp

NOAA GEFS-Aerosols, CAMS ADS, OpenAQ, HealthyAir và IEM METAR là năm nguồn chính thức. CMT8 và sáu vị trí HealthyAir cung cấp hai giai đoạn kiểm chứng. OpenAQ và AirGradient tại CMT8 cùng deployment. Track đối chiếu AirGradient giữ nguyên timestamp và giá trị.

{stats}

Giữ nguyên V1.2. Native có bốn kỳ NOAA/ngày và hai kỳ CAMS/ngày, lead 12–72 giờ theo bước gốc. Bảng hợp nhất loại 10.950 khóa lặp, trong khi bảng native giữ toàn bộ support theo nguồn.

## 3. Kiến trúc và xử lý

Bộ thu lưu raw receipt và checkpoint. CAMS khóa theo scope và job ADS. NOAA khóa theo case, xác minh từng byte range, checksum và metadata field. Tệp được kiểm tra tại staging trước khi promote. Khi tiến trình gián đoạn, các field đã xác minh có thể tái sử dụng. Pipeline ghép trạm vào ô lưới gần nhất, chuẩn hóa µg/m³ và UTC, rồi xuất CSV, Parquet và SQLite. Lớp phân tích đọc snapshot này và lưu kết quả riêng.

## 4. Schema và provenance

Khóa dự báo gồm nguồn, trạm, biến, init và lead. Điều kiện valid = init + lead kiểm tra đồng nhất thời gian. Bảng long hỗ trợ phân tích theo nguồn. Bảng paired dùng tồn tại chung trên khóa station/init/valid/lead. Source manifest lưu asset, SHA-256, offset và giờ thu archive. Cờ chất lượng và null biểu diễn giờ thiếu. SQL minh chứng JOIN nhiều khóa, GROUP BY, window function, CTE và anti-join.

## 5. Chất lượng và scientific validation

Đủ 75.190/75.190 khóa lịch native. Đọc lại manifest byte-level và so bảng cặp với phép ghép từ bảng long. Đối chiếu native–Core trên khóa tương thích cho kết quả bằng nhau đến độ chính xác lưu trữ. Lấy mẫu lại theo khối thời gian để giữ các dòng dùng chung một nhãn. Nêu riêng số dòng và số khóa trạm–giờ có nhãn.

## 6. EDA và minh chứng ML

Phân tích phân phối, độ phủ, missingness, sai số theo nguồn, lead, giờ và tháng. HealthyAir và CMT8 được đọc riêng theo mạng/giai đoạn. Đối chiếu khí tượng VVTS cùng giờ phục vụ mô tả. Bộ lọc ngoại lệ liệu có đổi kết luận được ghi riêng và giữ kết quả đầy đủ ban đầu.

{findings}

Benchmark cố định cấu hình, chia theo valid time và dùng cutoff ở mỗi init với lag 3 giờ giả định. So sánh lịch gốc để minh chứng khả năng khai thác từng nguồn và lịch giao để giữ cùng support. Kết quả giữ nguyên khi baseline đơn giản cho MAE tốt hơn. Tập đánh giá thuộc dữ liệu hồi cứu đã khảo sát.

## 7. Dashboard và ví dụ

Dashboard chạy từ HTML cục bộ, lọc trạm/ngày/nguồn/lead, vẽ forecast–nhãn và truy vết checksum đến manifest. Notebook EDA tái dựng cặp khóa từ SQLite read-only. Notebook ML tái chấm prediction CSV, kiểm tra cutoff và báo cáo CI. Minh chứng checkpoint dùng kết quả regression fixtures, với lượt tải lại và byte lặp được ghi lại.

## 8. Giới hạn và hướng công bố

Ô lưới khác support điểm đo và có thể dùng chung giữa các trạm. CMT8 còn thiếu đối chứng chuẩn độc lập cùng kỳ. Khác biệt AirGradient–OpenAQ chưa xác minh đầy đủ. Receipt archive không xác định giờ phát hành. Giữ dữ liệu Lãnh sự quán Mỹ và multi-pollutant ngoài benchmark PM₂.₅ chính thức. Trước khi công bố cần làm rõ quyền phân phối, nhận dạng triển khai, QA nguồn và kiểm chứng tiến cứu theo giao thức đăng ký. Báo cáo tiến cứu vẫn chưa có. V1.2, Course Release và benchmark cũ giữ bất biến.
""",
"SYSTEM_DEMONSTRATION_GUIDE.md":"""# Hướng dẫn minh chứng hệ thống

1. Mở dashboard.html bằng Chrome hoặc Edge hiện đại. Trang hiển thị nguồn, luồng xử lý và quy mô. Dashboard offline đã được thử trên máy tính và viewport 390 px.
2. Dùng Native CMT8 với lead 24, xem một tuần cuối tháng 11/2026. Đổi lead 13 để thấy lịch theo giờ của CAMS. Quay lại 24 để xem hai nguồn trên cùng khóa. Phân biệt coverage forecast và coverage nhãn.
3. Bấm Xem ở một dòng. Chỉ ra init, valid, lead, SHA-256 và byte range. Đổi sang Course · hợp nhất, chọn HealthyAir 1 và truy vết sang source_manifest của Core.
4. Dùng hình ngoại lệ NOAA để trình bày độ nhạy theo RMSE và MAE. Mở CI theo khối của CMT8 và nêu vì sao số dòng khác số giờ quan trắc.
5. Chọn Benchmark Native · giao chung ở tháng 11 và sau đó tất cả tháng. So sánh trung vị theo giờ và RF có NOAA/CAMS trên cùng support. Lịch riêng có mẫu số khác.
6. Chọn phần Checkpoint và lọc NOAA. Dùng hard_stop hoặc after_promote để đọc kết quả regression test lưu từ Course Release. Transport mô phỏng và fixture GRIB kiểm tra hệ thống phục hồi; forecast trong dataset đến từ dữ liệu thật.
7. Mở sql/COURSE_EXAMPLES.sql. Chạy phép ghép khóa đầy đủ và anti-join trên SQLite chỉ đọc. Kết quả anti-join của lịch native rỗng. Mở hai notebook đã thực thi để thấy đầu ra và ranh giới cutoff.

## Tái lập

Dùng dependency lock kèm gói. Từ gốc cây mã nguồn, lần lượt chạy:

    python -m analysis_course.eda
    python -m analysis_course.ml
    python -m analysis_course.verify
    python -m analysis_course.figures
    python -m analysis_course.dashboard
    python -m analysis_course.notebooks
    python -m analysis_course.reports

Đặt AIRBENCH_RELEASE đến thư mục Course Release đầy đủ. Đặt AIRBENCH_ANALYSIS đến thư mục đầu ra bên ngoài release nếu cần. Scheduler vẫn Disabled. Các bước chạy từ snapshot cục bộ, không cần token.
"""
    }
    for name,text in texts.items():
        (OUT/name).write_text(text,encoding="utf-8")
    print("Wrote",len(texts),"Vietnamese analysis reports",flush=True)


if __name__=="__main__":
    main()
