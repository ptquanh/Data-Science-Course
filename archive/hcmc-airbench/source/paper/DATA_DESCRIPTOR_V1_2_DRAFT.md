# HCMC-AirBench: A multi-source dataset for particulate matter forecast verification in Ho Chi Minh City

*Data Descriptor, V1.2 internal review. Author and affiliation details and a public repository identifier are pending.*

## Abstract

HCMC-AirBench integrates archived NOAA GEFS-Aerosols and Copernicus Atmosphere Monitoring Service (CAMS) surface PM₂.₅ forecasts with observations from seven forecast-matched locations in Ho Chi Minh City, Vietnam. The two forecast sources contribute 71,300 and 35,650 station-level rows, respectively. The common schedule contains 35,650 matched forecast keys, of which 28,085 have an observed label, representing 5,617 distinct station–target hours. The dataset includes surface observations from the HealthyAir network and OpenAQ, airport meteorology from Iowa Environmental Mesonet, timestamped forecast identifiers, quality flags, and message-level provenance. We provide a long verification table, a paired wide table, and technical checks for temporal alignment, spatial extraction, missingness, and reproducibility. The matched historical comparisons show lower unadjusted mean absolute error (MAE) for NOAA at CMT8 and for CAMS in the HealthyAir cohort.

## Background & Summary

Forecast verification in cities requires a common observation, location, initialization, valid hour, and forecast horizon. Archive products may document an initialization but provide limited evidence about operational availability. HCMC-AirBench records its comparison support and joins each record to a source artifact. HealthyAir and CMT8 represent separate monitoring networks and periods. Airport meteorology supplies contextual and lagged predictors under an explicit timestamp rule. Prior dataset and evaluation examples include AQ-Bench for spatial ozone prediction, AirQualityBench for station-level multi-pollutant forecasts, OpenAQ Lake 2025 for layered observational data, and the CAMS European station-level verification system. The local archive record supports retrospective verification and comparison on explicitly aligned forecast keys without requiring users to reconstruct gridded products for every analysis.

## Methods

**Air observations and weather.** HealthyAir v1 local times were interpreted in Vietnam civil time and converted to UTC. CMT8 and the earlier One Verandah deployment were distinguished by their recorded coordinates and site descriptions, even though OpenAQ uses the same location identifier. Seven air sites are forecast-matched. The stations table also includes One Verandah and the VVTS airport METAR station. Reported, missing, and quality-flagged observations were kept according to the frozen V1 definitions. PM₂.₅ targets were neither interpolated nor imputed.

**Forecast extraction.** The NOAA archive provides GEFS-Aerosols surface PM₂.₅ fields from indexed GRIB byte ranges. The preserved station forecasts use the nearest NOAA 0.25° cell, with a bilinear estimate retained as an optional NOAA field. CAMS forecasts were retrieved from the ADS 0.4° product. Seven request batches supplied 11,510 verified PM₂.₅ messages. ecCodes checked the surface field, units, initialization, and valid time. CAMS values were converted from kg m⁻³ to µg m⁻³ and sampled at the nearest grid cell. The wide comparison uses the NOAA keys at 00:00 or 12:00 UTC for 12, 24, 36, 48, and 72 h leads and validates a one-to-one mapping to CAMS on station, init, valid time, lead, and variable.

**Timestamps and provenance.** Init and valid time refer to forecast semantics. A retrieval receipt for an ADS subset records the retrieval of that file. Original provider availability remains null because the archive does not establish it. A NOAA message offset is relative to an upstream object, and a CAMS offset is relative to the downloaded ADS GRIB subset. Hashes verify the message bytes. The source registry also lists the seven CAMS subset hashes and request identifiers. Weather joined at the target time describes the retrospective record. Analysis using weather or measurements as model inputs must use lagged data with a feature cutoff.

## Data Records

The V1.2 release contains ten tables in CSV, Parquet, and SQLite. The stations, air_observations, and weather_observations tables describe the sites and normalized observations. The air_forecasts and long-format forecast_verification tables share a forecast key of station, source, init, lead, and variable. Their 106,950 rows retain all 71,300 NOAA and 35,650 CAMS records. The wide-format paired_model_comparison table has 35,650 keys with a forecast from each system, including 7,565 keys with missing labels. The source_manifest table records checksums and retrieval metadata. The quality_report table summarizes missingness and coverage, benchmark_splits records chronological partitions, and grid_matches records station-to-cell assignments.

The long table has 84,485 labeled rows referring to 11,280 distinct station–target hours. The 28,085 labeled wide rows refer to 5,617 distinct station–target hours. Multiple leads and forecast systems can share an outcome. Repeated labels should be grouped by site and target hour for counting and handled as dependent when analyzing errors. Source-specific terms and attribution are documented with the data.

## Technical Validation

Validation covered input SHA-256, key uniqueness, forecast-time arithmetic, source-registry referential integrity, null masks, and equivalent joins between the long and wide tables. Exact numeric and timestamp round trips were checked for release formats, and SQLite integrity and foreign key checks passed. All seven matched sites use a single CAMS cell centred at 10.80° N and 106.80° E. NOAA uses two nearest cells centred at 10.75° N and 106.50° E or 106.75° E. Multiple sites sharing a grid value do not supply independent spatial forecast information.

On the same keys at CMT8, NOAA and CAMS MAE were 11.59 and 12.72 µg/m³ (6,345 labeled pairs). On HealthyAir, the respective values were 22.33 and 10.72 µg/m³ (21,740 pairs). Paired moving-block intervals based on full UTC calendar days, with a seven-day block, were [0.31, 2.14] and [−20.00, −6.42] µg/m³ for CAMS minus NOAA. Excluding 46 HealthyAir pairs with either forecast above 500 µg/m³ gave 18.14 and 10.71 µg/m³, respectively. The contrast is descriptive of the observed cohorts and historical periods. The temporal blocks retain shared labels and concurrent site effects within each resampled day. They do not make the two cohorts comparable in a causal design.

The supplementary coursework benchmark records feature timestamps, forecast keys, eligible labels, common-support indicators, and per-method predictions. Fixed and rolling-origin splits, an embargo, and multiple assumed reporting delays illustrate use of the dataset. Performance and calibration experiments are reported separately from the Data Descriptor.

## Usage Notes

Use station, target hour, and variable to identify one label. Compare baseline models on equal support, preserve the missing mask, group dependent errors, and report coverage alongside scores. Version and grid representativeness, incomplete observation coverage, and absence of a local reference calibration for CMT8 constrain interpretation. The monitoring cohorts span different periods. Initialization is a proxy for timing in retrospective analyses. The archive does not support conclusions about real-time feature availability or prospective performance.

## Data and Code Availability

Release artifacts, the dashboard, notebook, dependency lock, input and output checksums, and a Git source bundle are available for local review. The ADS product and HealthyAir have source identifiers below. A public dataset deposit and identifier for the integrated release are pending. Copernicus attribution applies to CAMS-derived fields. OpenAQ redistribution is subject to upstream provider terms.

## References

- [HealthyAir v1 data](https://doi.org/10.17632/pk6tzrjks8.1) and [HealthyAir data article](https://doi.org/10.1016/j.dib.2022.108774).
- [NOAA GEFS-Aerosols development and evaluation](https://doi.org/10.5194/gmd-15-5337-2022) and [CAMS global atmospheric composition forecasts](https://doi.org/10.24381/04a0b097).
- [OpenAQ AWS archive](https://docs.openaq.org/aws/about) and [IEM METAR archive](https://mesonet.agron.iastate.edu/request/download.phtml?network=VN__ASOS).
- [AQ-Bench](https://doi.org/10.5194/essd-13-3013-2021), [AirQualityBench v1](https://arxiv.org/html/2605.05854v1), and [OpenAQ Lake 2025](https://huggingface.co/datasets/vdmhth123/openaq-lake-2025).
- [CAMS European forecasts at observation sites](https://www.ecmwf.int/en/forecasts/datasets/cams-european-air-quality-forecasts-optimised-observation-sites).

Generated using Copernicus Atmosphere Monitoring Service Information 2026.
