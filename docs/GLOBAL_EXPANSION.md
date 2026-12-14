# GlobalAirBench global expansion

The course uses the frozen Course v1.1 release and its existing test split for
ML. Global Expansion is a geographic coverage milestone based on the acquired
portion of OpenAQ history. Use it for geographic EDA and visualization. The
Rolling Dataset supports live forecasting and time recommendation. Catalog
locations, observed stations, course benchmark eligibility and live readiness
are separate measures. A milestone records the queue state and measurement
scope at freeze.

## Metadata correction for 2026-12-14

The metadata revision is published separately from the original milestone.
`license_evidence.json` and `license_attribution.json` record the location
license, validity dates and attribution for the five reviewed hours.
`reviewed_license_attribution` exposes those entries in DuckDB. The
geography catalog, coverage views and station GeoJSON retain OpenAQ's `-99`
and expose `territory:dhekelia` with the label **Dhekelia Sovereign Base Area**.
For visualization use `geography_id` and `geography_name`. Dhekelia's id
belongs to the local territory namespace for sovereign base areas.

```powershell
globalairbench-global metadata-correction releases/global-full/milestone-20261214-geography releases/global-full/milestone-20261214-geography-metadata-v1 --evidence configs/global-expansion-20261214-license-evidence.json
globalairbench-global verify releases/global-full/milestone-20261214-geography-metadata-v1
```

The correction works offline from the frozen snapshots and the versioned
evidence. [OpenAQ location licenses](https://docs.openaq.org/resources/locations) · [UK Overseas Territories information paper](https://assets.publishing.service.gov.uk/media/69b1718558d4ef5adaf0e46a/UK_Overseas_Territories_Information_paper.pdf)

## Acquisition

Install the core project with `pip install -e .`. The map renderer uses the
`global-map` extra and the native ERA5 adapter uses the `global-weather` extra.
Set `OPENAQ_API_KEY` via the environment or an untracked `.env` file.

```powershell
globalairbench-global discover
globalairbench-global sensor-details --tasks 100
globalairbench-global plan
globalairbench-global archive P0 --wave seed --tasks 180
globalairbench-global archive P0 --wave uncovered --tasks 180
globalairbench-global archive P0 --tasks 300
globalairbench-global archive P1 --underserved --tasks 150
globalairbench-global archive P2 --wave uncovered --tasks 120
globalairbench-global archive P2 --tasks 300
globalairbench-global status
```

Each number bounds a single invocation. The eligible station catalog has no
per-country or total station cap. The queue clips phases against provider
metadata and breaks history into ranges of up to 90 days. `--retry` includes
failed and blocked tasks in the next batch. Use a new `--root` with the same
`--raw` to start a discovery generation at another cutoff and reuse cached
OpenAQ objects. `split-history` migrates older, unattempted P2 work.

The authenticated catalog includes every paginated location, embedded sensor,
country, provider and license returned by OpenAQ. Location first and last
timestamps are provider metadata. For individual verified sensors, the
`observed_sensor_coverage` view reports bounds and counts from imported
measurements. The sensor-details queue records authenticated individual sensor
timestamps when available and reuses existing live inventory. The catalog never
uses a location timestamp as a sensor timestamp. A fixed
deployment with usable coordinates and a compatible hourly mass-concentration
sensor can enter the queue after the redistribution and modification flags and
license terms pass the catalog gate. The observation checks still apply
per record. The archive cache validates object length, version fingerprints,
gzip structure and station identity before reuse.

The free API ledger is shared with the course workflow. Limits are 50 OpenAQ
attempts per rolling minute and 1,800 per rolling hour. Archive workers reuse
connections and use at most 32 concurrent jobs with a 32-request-per-second
S3 budget. The archive collector stops claiming batches near its 10 GiB
free-space floor. Archive listings and raw objects are shared with Course v1.1.

[OpenAQ pagination](https://docs.openaq.org/using-the-api/pagination) ·
[OpenAQ rate limits](https://docs.openaq.org/using-the-api/rate-limits) ·
[OpenAQ S3 archive](https://docs.openaq.org/aws/about)

## Live refresh

```powershell
globalairbench-global live priority
globalairbench-global live scheduled --limit 25
globalairbench-global live reconcile --station 3276359 --limit 1
globalairbench-global forecast openaq-3276359-cmt8
```

`priority` defaults to the four course demos. `scheduled` means one
budget-bounded pass, ordered by last checked time across active stations.
`reconcile` compares recent cached API observations with verified S3 objects.
`forecast` refreshes one station on request, with a 20-minute cache window,
then builds an operational feature window for that station only. It emits the
existing forecast response for the existing recommendation interface after the
PM2.5-specific receipt and three-hour freshness checks. Default predictions use
the persistence baseline. Persistence produces tied PM2.5 recommendation
scores by design. The collector neither creates an operating system schedule
nor requires a resident process.

## Weather

```powershell
globalairbench-global weather-benchmark
globalairbench-global weather open-meteo P0 --tasks 32
globalairbench-global weather native P2 --tasks 6
```

The benchmark aligns 48 UTC hours at four v1.1 demos. Open-Meteo uses ERA5
with nearest-cell selection and the provider's elevation handling. The
Earthmover product samples the native 0.25° ERA5 cell, derives native elevation
from geopotential, and applies no station-height correction. Samples can be
reused when the snapshot, grid cell, method, native height and time range match.
The adapter verifies units and timestamps and leaves precipitation and
solar radiation null pending independent accumulation and label validation.
The benchmark records pair counts, bias, MAE, RMSE, spatial coordinates,
elevations, chunk dimensions and local or retrieval time for the cached or
remote operations. Icechunk does not expose transfer byte counts in this
implementation. The request logs record decoded Open-Meteo HTTP body sizes.

Copernicus's standard ERA5 service supports subset extraction jobs. The
time-series product and its ARCO store are better aligned with point reads.
The ARCO metadata probe returned HTTP 401 without credentials, so timing and
numeric comparison for the authenticated products are unavailable. Google
ARCO's full time-chunked store groups global spatial planes and was reviewed
as a lower-priority layout for point reads. The Earthmover mirror is publicly
readable and its measured time coverage governs backfill. Open-Meteo is the
bounded recent fallback. Missing weather is explicit in
`weather_collection_status`. Unmeasured air quality remains absent.

[Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) ·
[CDS ERA5 hourly](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels) ·
[CDS ERA5 time-series](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries) ·
[ECMWF ARCO guide](https://confluence.ecmwf.int/pages/viewpage.action?navigatingVersions=true&pageId=699689222) ·
[Earthmover public ERA5 archive](https://registry.opendata.aws/earthmover-era5/) ·
[Google ARCO ERA5 layouts](https://github.com/google-research/arco-era5)

## Freeze and verify

```powershell
Invoke-WebRequest 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson' -OutFile data/global-full/natural-earth.geojson
Invoke-WebRequest 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_map_units.geojson' -OutFile data/global-full/natural-earth-map-units.geojson
globalairbench-global freeze releases/global-full/<milestone> --natural-earth data/global-full/natural-earth.geojson --map-units data/global-full/natural-earth-map-units.geojson
globalairbench-global verify releases/global-full/<milestone>
```

Run the freeze between acquisition batches. It partitions
`global_air_quality_hourly` by UTC year and month and sorts row groups by
station and UTC timestamp. It uses DuckDB query and spill limits with prior
48-hour context at partition boundaries. Lags require exact offsets, and
rolling statistics require all preceding hours. A station-hour exists because
at least one pollutant has a valid observation. The course snapshot remains
available for callers that require the original dense grid or its exact test
cohort.

Run `.read views.sql` in DuckDB from inside the milestone directory. Views
provide observed station maps, one-degree bins, country and continent coverage,
sensor and pollutant availability, station PM2.5 trends, freshness, forecast
candidates and monthly completeness. The completeness denominator uses each
station's measured time span and shows intervening months without observations.
Country and continent statistics describe the archived network. The monthly
and hourly PM2.5 views calculate station-level statistics. The map uses
public-domain Natural Earth polygons. The geography audit exposes source and
effective country labels separately. For a different label within a mapped
unit, a correction requires at least 0.04 degrees of boundary clearance or
at least one degree of separation from the reported unit. The latter also
allows a unique coastal match within 0.025 degrees of a polygon. Disputed
units and inconclusive disagreements keep their source labels with explicit
statuses. Geographic thresholds use angular distance in the source CRS.

The freeze records source inventory, request logs with credentials omitted,
the catalog, weather benchmark, attribution, acquisition job states and
run statistics. It verifies all validity masks and the uniqueness of UTC
station-hour keys, and compares all valid inherited observations against the
original snapshot. The verify command checks every file digest and independently
checks the lag and rolling columns on deterministic anchors across the table.

[Natural Earth map units](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/) ·
[Natural Earth terms of use](https://www.naturalearthdata.com/about/terms-of-use/)
