-- Open hcmc_airbench_course.sqlite read-only.
-- 1. Expected vs actual per source. An exact forecast key covers one field on this station.
SELECT forecast_source, COUNT(*) AS expected_fields, SUM(released) AS released_fields
FROM native_expected_actual_coverage
GROUP BY forecast_source
ORDER BY forecast_source;

-- 2. Distinguish forecast rows from unique station-valid labels.
SELECT COUNT(*) AS forecast_rows, SUM(label_present) AS labeled_forecast_rows,
       (SELECT COUNT(*) FROM (
          SELECT DISTINCT station_id, valid_time_utc
          FROM course_forecast_verification WHERE label_present=1
        )) AS distinct_labeled_station_hours
FROM course_forecast_verification;

-- 3. Exact paired verification by network and lead, using the same rows for both sources.
SELECT CASE WHEN station_id='cmt8' THEN 'CMT8' ELSE 'HealthyAir' END AS network,
       lead_time_hours, COUNT(*) AS labeled_pairs,
       AVG(ABS(pm25_forecast_noaa-pm25_observed)) AS noaa_mae,
       AVG(ABS(pm25_forecast_cams-pm25_observed)) AS cams_mae
FROM course_paired_model_comparison
WHERE label_present=1
GROUP BY network,lead_time_hours
ORDER BY network,lead_time_hours;

-- 4. Trace a native asset to its source receipt using the compound identity.
SELECT f.forecast_source, f.init_time_utc, f.valid_time_utc, f.lead_time_hours,
       f.message_sha256, f.message_byte_start, f.message_byte_size,
       p.asset_id, p.asset_sha256, p.collected_at_utc, p.origin
FROM native_forecasts AS f
JOIN native_source_manifest AS p USING (forecast_source,asset_id,asset_sha256)
WHERE f.station_id='cmt8' AND f.init_time_utc='2026-07-01T00:00:00Z'
  AND f.lead_time_hours IN (12,24,72)
ORDER BY f.forecast_source,f.lead_time_hours;

-- 5. Missing labels by group on the integrated table. Forecast existence and label existence differ.
SELECT station_id,forecast_source,observation_quality_flag,COUNT(*) AS forecast_rows,
       SUM(label_present) AS with_label
FROM course_forecast_verification
GROUP BY station_id,forecast_source,observation_quality_flag
ORDER BY station_id,forecast_source,forecast_rows DESC;

-- 6. Window function with a separate row per station-hour.
WITH by_hour AS (
    SELECT station_id, valid_time_utc, AVG(ABS(forecast_error)) AS mean_absolute_error
    FROM v_course_labeled_forecasts
    GROUP BY station_id,valid_time_utc
), ranked AS (
    SELECT *, ROW_NUMBER() OVER(PARTITION BY station_id ORDER BY mean_absolute_error DESC,valid_time_utc) AS position
    FROM by_hour
)
SELECT * FROM ranked WHERE position<=3 ORDER BY station_id,position;

-- 7. Check the expected schedule for missing fields without filtering by observations.
SELECT e.forecast_source,e.init_time_utc,e.lead_time_hours
FROM native_expected_actual_coverage AS e
LEFT JOIN native_forecasts AS f
  ON e.forecast_source=f.forecast_source AND e.init_time_utc=f.init_time_utc
  AND e.lead_time_hours=f.lead_time_hours AND f.station_id='cmt8' AND f.variable='pm25'
WHERE e.released=1 AND f.station_id IS NULL;
