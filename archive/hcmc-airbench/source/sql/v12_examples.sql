-- SQLite: sqlite3 releases/v1.2/hcmc_airbench_v1_2.sqlite < sql/v12_examples.sql

-- Long-format counts and distinct observed station-hours.
SELECT v.forecast_source, COUNT(*) AS forecast_rows, SUM(v.label_present) AS labeled_rows,
       SUM(v.pm25_observed IS NULL) AS unlabeled_rows, COUNT(v.available_at_utc) AS known_availability,
       COUNT(DISTINCT CASE WHEN label_present THEN station_id || '/' || valid_time_utc END) AS labeled_station_hours
FROM forecast_verification v
GROUP BY v.forecast_source;

-- Equal support, by cohort and lead. Each row contains both forecasts.
SELECT CASE WHEN station_id='cmt8' THEN 'CMT8' ELSE 'HealthyAir' END AS cohort,
       lead_time_hours, COUNT(*) AS pairs,
       AVG(ABS(noaa_error)) AS mae_noaa, AVG(ABS(cams_error)) AS mae_cams
FROM paired_model_comparison
WHERE paired_label=1
GROUP BY cohort, lead_time_hours
ORDER BY cohort, lead_time_hours;

-- HealthyAir sensitivity on the same retained rows.
SELECT CASE WHEN noaa_pm25_forecast<=500 AND cams_pm25_forecast<=500 THEN 'both <=500'
            ELSE 'either >500' END AS stratum,
       COUNT(*) AS pairs, AVG(ABS(noaa_error)) AS mae_noaa, AVG(ABS(cams_error)) AS mae_cams
FROM paired_model_comparison
WHERE station_id LIKE 'healthyair_%' AND paired_label=1
GROUP BY stratum;

-- Assignments and source-specific extraction coordinates.
SELECT g.forecast_source, g.grid_latitude, g.grid_longitude, COUNT(*) AS stations
FROM grid_matches g
GROUP BY g.forecast_source, g.grid_latitude, g.grid_longitude
ORDER BY g.forecast_source, g.grid_longitude;

-- A CAMS message can be recovered from the verified ADS subset and offset.
SELECT v.station_id, v.init_time_utc, v.valid_time_utc, v.lead_time_hours,
       v.message_byte_start, v.message_byte_size, v.message_sha256,
       m.key AS request_id, m.path AS artifact, m.sha256 AS artifact_sha256
FROM forecast_verification v JOIN source_manifest m USING(source_id)
WHERE v.forecast_source='CAMS' AND v.station_id='cmt8'
ORDER BY v.init_time_utc, v.lead_time_hours LIMIT 10;

-- Coverage on the CAMS forecast schedule, with missing hours retained.
SELECT station_id, month, SUM(usable) AS labeled_rows, SUM(expected_slots) AS eligible_rows,
       1.0*SUM(usable)/SUM(expected_slots) AS coverage
FROM quality_report WHERE source='CAMS' AND coverage_kind='verified_label_on_forecast'
GROUP BY station_id, month ORDER BY station_id, month;
