# HCMC-AirBench: A Multi-Source Dataset for Air Quality Forecast Verification and Improvement in Ho Chi Minh City, Vietnam

*Working Data Descriptor, 9 December 2026. Author list, affiliations, repository DOI and prospective validation are pending.*

## Abstract

HCMC-AirBench links archived initialization-specific NOAA GEFS-Aerosols surface PM₂.₅ forecasts to observations from seven sites in Ho Chi Minh City over two non-contemporaneous periods. Five lead times produce 71,300 station forecasts and 56,400 observation-matched rows across 11,280 distinct station–target hours. Hourly air quality and airport meteorological records, forecast provenance, quality flags and temporal splits are available in a locally versioned release. In a retrospective CMT8 experiment using 363 identical evaluation hours and a three-hour assumed reporting delay, random forest calibration reduced MAE from 9.76 to 8.22 µg/m³. Historical publication latency and low-cost sensor calibration remain unresolved.

## Background & Summary

HealthyAir provides city air observations and previous Ho Chi Minh City studies have evaluated WRF forecasts. CAMS verification in Malaysia also establishes regional precedent. Our contribution is a reusable station-scale archive with explicit init–valid–lead keys, message-level byte and checksum provenance, and matched-support verification. A bounded related-work search did not establish priority across all public datasets.

## Methods

HealthyAir v1 timestamps were interpreted in Vietnam civil time and normalized to UTC. OpenAQ location 3276359 was separated into One Verandah and CMT8 deployments based on source coordinates and names. GEFS index records were parsed to retrieve total surface PM₂.₅ messages only. Across target times 00, 06, 12 and 18 UTC we retained 12, 24, 36, 48 and 72 h leads. Nearest-cell collocation is primary; bilinear samples are stored for sensitivity. VVTS meteorology was matched on target time for descriptive analyses.

## Data Records

Eight related tables cover station metadata, air and weather observations, operational forecast fields, verification rows, source manifest, QC and benchmark splits. The current v1.0 files are stored as CSV, Parquet and SQLite. The forecast key includes station, source, initialization, lead and variable. Quality flags and nullable labels are preserved.

## Technical Validation

Cardinality, foreign keys, timestamp arithmetic and checksums were validated. Fourteen historical messages were independently decoded using ecCodes. The largest sampled value was 5380.10 µg/m³ and remains flagged. HealthyAir nearest-grid RMSE is 99.69 µg/m³ on the full set and 23.90 in the synchronized outlier sensitivity analysis. Calendar-day block bootstrap retained repeated leads and simultaneous station observations within calendar-day clusters. In the retrospective CMT8 calibration comparison, the seven-day moving-block interval for random forest minus NOAA MAE was [-2.18, -0.95] µg/m³.

## Usage Notes

Use station and target keys to group shared labels, and retain the historical and contemporary cohorts as distinct networks. Use the lookup schema and source manifest to reproduce specific forecast messages. The model initialization is a retrospective proxy for decision time under explicit latency assumptions. Use only observations and weather staged before this proxy for modeling.

## Code Availability

The local repository contains extraction code, the protocol JSON, a runnable notebook, SQL examples and release validation. Public repository URL, tagged archival commit and code DOI are pending.

## Data Availability

V1.0 is in the local workspace with a release manifest and SHA-256 checksums. Public deposit, final attribution clearance for the older AirGradient deployment and repository identifier are pending. CAMS ADS requires an authenticated request and returned HTTP 401 in the current environment.

## Limitations

The contemporary benchmark uses one low-cost sensor. Calibration and within-hour completeness could not be confirmed, and the public reference archive checked lacks current overlap. Six historical stations occupy only two nearest NOAA grid cells. The two networks are non-contemporaneous and forecast-system changes confound direct comparisons. The current retrospective test was exposed to prior exploratory analysis. Prospective labels and their first receipt times are still required for independent testing. Historical forecast publication timestamps cannot be inferred from archive object metadata.

## References

- Rakholia et al. HealthyAir. [Data article](https://doi.org/10.1016/j.dib.2022.108774) · [Dataset v1](https://doi.org/10.17632/pk6tzrjks8.1)
- Local WRF and regional CAMS verification. [Ho Chi Minh City](https://doi.org/10.4209/aaqr.210108) · [Malaysia](https://doi.org/10.4209/aaqr.220444)
- [NOAA GEFS archive](https://registry.opendata.aws/noaa-gefs/) · [OpenAQ CMT8 metadata](https://explore.openaq.org/locations/3276359) · [IEM METAR](https://mesonet.agron.iastate.edu/request/download.phtml)
- [WeatherBench 2](https://doi.org/10.1029/2023MS004019) · [Forecast bias correction](https://pmc.ncbi.nlm.nih.gov/articles/PMC7788047/)
