-- 1. Join forecast fields, their exact source and station metadata.
SELECT s.name, f.valid_time_utc, f.lead_time_hours, f.pm25_forecast,
       f.pm25_observed, p.byte_start, p.byte_end, p.sha256
FROM forecast_verification AS f
JOIN stations AS s ON s.station_id = f.station_id
JOIN source_manifest AS p ON p.source_id = f.source_id
WHERE f.station_id = 'cmt8' AND f.valid_time_utc >= '2026-08-01'
  AND f.valid_time_utc < '2026-09-01'
ORDER BY f.valid_time_utc, f.lead_time_hours LIMIT 15;

-- 2. Count missing observations at unique station–target hours.
SELECT station_id, substr(valid_time_utc, 1, 7) AS month,
       COUNT(DISTINCT CASE WHEN label_present=0 THEN valid_time_utc END) AS missing_hours,
       COUNT(DISTINCT valid_time_utc) AS target_hours
FROM forecast_verification GROUP BY station_id, month ORDER BY station_id, month;

-- 3. Use a subquery to evaluate on target hours with all five lead records and labels.
SELECT f.station_id, f.forecast_source, f.lead_time_hours,
       COUNT(*) AS n, AVG(ABS(f.forecast_error)) AS mae, AVG(f.forecast_error) AS bias
FROM forecast_verification AS f
WHERE f.label_present=1 AND (f.station_id, f.valid_time_utc) IN (
  SELECT station_id, valid_time_utc FROM forecast_verification
  WHERE label_present=1 GROUP BY station_id, valid_time_utc
  HAVING COUNT(DISTINCT lead_time_hours)=5
)
GROUP BY f.station_id, f.forecast_source, f.lead_time_hours;

-- 4. Audit the frequency of QC flags by source, month and lead.
SELECT forecast_source, substr(valid_time_utc,1,7) AS month, lead_time_hours,
       forecast_quality_flag, COUNT(*) AS frequency,
       COUNT(DISTINCT valid_time_utc) AS unique_hours
FROM air_forecasts
GROUP BY forecast_source, month, lead_time_hours, forecast_quality_flag
ORDER BY month, lead_time_hours;

-- 5. A release that contains both sources can compare them on exactly common keys.
WITH paired AS (
  SELECT n.station_id, n.valid_time_utc, n.lead_time_hours,
         ABS(n.forecast_error) AS noaa_ae, ABS(c.forecast_error) AS cams_ae
  FROM forecast_verification AS n
  JOIN forecast_verification AS c ON c.station_id=n.station_id
    AND c.init_time_utc=n.init_time_utc AND c.valid_time_utc=n.valid_time_utc
    AND c.lead_time_hours=n.lead_time_hours AND c.variable=n.variable
  WHERE n.forecast_source='NOAA' AND c.forecast_source='CAMS'
    AND n.label_present=1 AND c.label_present=1
)
SELECT station_id, lead_time_hours, COUNT(*) AS n,
       AVG(noaa_ae) AS noaa_mae, AVG(cams_ae) AS cams_mae
FROM paired GROUP BY station_id, lead_time_hours;
