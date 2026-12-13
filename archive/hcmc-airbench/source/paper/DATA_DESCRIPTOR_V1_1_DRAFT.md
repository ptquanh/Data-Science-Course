# HCMC-AirBench: A Multi-Source Dataset for Air Quality Forecast Verification in Ho Chi Minh City, Vietnam

*Data Descriptor working draft, 11 December 2026. Authors, affiliations, a public repository identifier, and prospective evaluation are pending.*

## Abstract

HCMC-AirBench pairs archived NOAA GEFS-Aerosols surface PM₂.₅ forecasts with air-quality measurements from seven sites in Ho Chi Minh City. It contains 71,300 station-level forecasts and 56,400 observation-matched rows across 11,280 distinct station–target hours. Two non-contemporaneous cohorts retain their separate monitoring networks. The release records initialization and valid times, five forecast leads, source message checksums and byte ranges, quality flags, and temporal partitions. An independent ecCodes check confirmed extreme values in historical source messages. A separate prospective protocol specifies receipt logging, pre-target forecast issuance, and a warm-up based on the longest lead. The historical dataset supports retrospective verification and uncertainty analysis under explicit data-availability limitations.

## Background & Summary

AQ-Bench targets spatial prediction of aggregate ozone metrics. AirQualityBench evaluates multi-pollutant station forecasts on chronological splits with observed-value masks. OpenAQ Lake 2025 documents layered observation records, standardized units and quality rules. The CAMS European operational system offers a precedent for station-level verification and statistical post-processing. HCMC-AirBench focuses on reconstructing local station–forecast pairs from physical-model messages and communicating their temporal and source constraints. The comparison does not establish priority.

## Methods

HealthyAir v1 timestamps were interpreted in Vietnam civil time and converted to UTC. Source coordinates and names distinguish the One Verandah and CMT8 deployments under the same OpenAQ location identifier. From publicly archived GEFS-Aerosols products, we used index records to retrieve total surface PM₂.₅ messages at 12, 24, 36, 48 and 72 h leads. The primary extraction uses the nearest grid cell. Bilinear values support sensitivity analysis. VVTS observations aligned with target hours serve descriptive analysis. Missing target measurements were retained as missing.

## Data Records

Eight related tables in CSV, Parquet and SQLite cover stations, air observations, forecast point extractions, weather, verification, source lineage, quality reporting and evaluation splits. The forecast identity includes station, source, initialization, lead and variable. Checksums and offsets permit a second extraction from a specific source message. V1.1 is an audit and experimental supplement to the frozen V1.0 tables. It includes prediction-level outputs with cutoffs, feature timestamps and common-support flags. Live receipt and prediction ledgers are separate from the historical dataset.

## Technical Validation

We checked initialization-to-valid-time arithmetic, join cardinality, referential integrity, missing masks, and checksums. Independent decoding of fourteen historical GRIB messages confirmed a maximum sampled value of 5,380.10 µg/m³. Extreme values remain flagged. A paired sensitivity analysis showed that the historical RMSE depends strongly on the episode. Comparisons use equal support, and bootstrap blocks retain observations sharing targets and daily model conditions. The supplementary audit recomputes scores from prediction-level exports. The coursework report contains the feature ablations and calibration results.

## Usage Notes

Use station and target time to group repeated labels across leads. Treat CMT8 and HealthyAir as separate measurement networks. The historical availability field is unverified. Model initialization is a proxy for decision time in the retrospective experiment. In the prospective ledger, first receipt bounds availability at the observed endpoint, and effective lead is measured from actual issuance to target time. Raw AirGradient map snapshots and daily OpenAQ archive receipts are tracked separately. The near-real-time map reading has not been established as equivalent to the historical OpenAQ hourly measurements.

## Data Availability

The dataset and review artifacts remain in a versioned local workspace. A public deposit, DOI, and clearance of the attribution scope for the older One Verandah deployment are pending. Different licenses apply to OpenAQ observations and direct AirGradient map snapshots. CAMS ADS has not supplied fields to this release.

## Code Availability

The source-only review bundle identifies the Git revision, dependency lock, extraction and validation scripts, and frozen input checksums. A versioned public software deposit is pending.

## Limitations

CMT8 is one low-cost monitor, its local calibration is unverified, and the historical HealthyAir stations cover only two nearest NOAA cells. The networks are non-contemporaneous. Historical forecast publication times cannot be inferred from archive metadata. The retrospective test was previously used for exploratory work. The reserved prospective window has not been evaluated. Collector-test forecasts are identified separately.

## References

- [HealthyAir data article](https://doi.org/10.1016/j.dib.2022.108774) and [v1 data](https://doi.org/10.17632/pk6tzrjks8.1).
- [AirQualityBench preprint, v1](https://arxiv.org/html/2605.05854v1) and [AQ-Bench](https://doi.org/10.5194/essd-13-3013-2021).
- [OpenAQ Lake 2025 dataset card](https://huggingface.co/datasets/vdmhth123/openaq-lake-2025) and [OpenAQ AWS archive](https://docs.openaq.org/aws/about).
- [GEFS-Aerosols development and evaluation](https://doi.org/10.5194/gmd-15-5337-2022) and [CAMS European station forecasts](https://www.ecmwf.int/en/forecasts/datasets/cams-european-air-quality-forecasts-optimised-observation-sites).
- [CAMS European EMOS post-processing](https://arxiv.org/abs/2201.13355).
