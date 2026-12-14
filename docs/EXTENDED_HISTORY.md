# GlobalAirBench Extended History

Extended History adds measured historical records to a separate snapshot.
It inherits pollutant observations from the metadata-corrected Global
Expansion. Course Release v1.1 is the benchmark source for 2026 validation
and test. Global Expansion remains the geographic EDA snapshot, and the
Rolling Dataset serves live forecasts and recommendations.

## Acquisition and coverage

`H20` plans 2020–2023 for the 66 course deployments. `H24` plans the
remaining 2024–present ranges for the 465 observed deployments. Run bounded
batches of both priority phases before loading the remaining eligible
station history in `CATALOG`. Archive batches share the existing S3 cache
and version checkpoints. New phases use their own SQLite queue and preserve
the Global Expansion queue and snapshot.

```powershell
python -m pip install -e ".[forecast,global-weather]"
globalairbench-history plan
globalairbench-history archive H20 --tasks 90 --retry
globalairbench-history archive H24 --tasks 90 --retry
globalairbench-history probe-early --limit 18
globalairbench-history weather H20 --tasks 20
globalairbench-history weather H24 --tasks 20
globalairbench-history live --eligible-observed --limit 28
globalairbench-history status
```

Jobs are bounded by provider first and last measurement metadata, dated
redistribution terms, and station activity. The planner skips verified time
ranges inherited from Global Expansion. S3 lists establish whether daily
files are actually present. Hours are period-ending UTC labels. Source
records must match the location, known sensor and pollutant, deployment
coordinates, verified license for the local measurement interval, and a
convertible concentration unit. Within a bounded period, the collector
prefers a previously selected sensor with valid observations and otherwise
uses measured hour coverage among known sensors. A location-ID mismatch in
an archive object is recorded in the source inventory and excluded. The
acquisition probe for 2017–2019 validates example records separately from
the production range.

Native ERA5 caches shared grid points by source snapshot, grid cell and
time range. The historical adapter requests calendar-year slices so
quarters within the same grid cell can reuse those responses. The
reanalysis product, run and coordinates remain explicit. Weather is
attached to measured hours. The release preserves existing Open-Meteo
or native-grid observations at overlapping hours, and missing fields stay null.

[OpenAQ archive structure](https://docs.openaq.org/aws/about) ·
[OpenAQ hour-ending timestamps](https://docs.openaq.org/using-the-api/dates-datetimes) ·
[Earthmover native ERA5 archive](https://registry.opendata.aws/earthmover-era5/)

## Snapshot and Learning Curve

```powershell
globalairbench-history freeze releases/extended-history/<milestone>
globalairbench-global verify releases/extended-history/<milestone>
globalairbench-history learning-curve releases/extended-history/<milestone> data/extended-history/learning-curve.json
```

`station_history.csv` lists actual measured years per station and
`station_year_coverage.csv` records valid hours by pollutant and weather
coverage. The manifest records source checksums, queue states, measured
time bounds and the count of unchanged inherited pollutant values verified
at their original keys. The changelog identifies the milestone as partial
while acquisition remains pending.

The learning curve uses the course station list for all windows and the
original Course v1.1 Parquet for all validation and test pairs. The training
windows begin in 2025, 2024, 2022 and 2020 and each ends at the 2026 train
cutoff. The experiment fixes PM2.5 and calendar features, a LightGBM
configuration, horizons 1, 6, 12 and 24 hours and a five-hour training stride
set by the UTC epoch. Evaluation uses every observed origin hour with a valid
target at the exact horizon in its frozen split. The report lists actual
training years, pair counts and fixed evaluation fingerprints. It reports
every window, with dataset selection independent of the test scores.

## Course handoff

Use the previous Extended History milestone as the immutable input for a
course handoff. The builder also checks the original Course v1.1 and Global
Expansion values. It recomputes every retained lag and rolling value with an
independent hourly index and traces every valid observation to its source.
The package includes the capture-hour manifest, station-year coverage,
archive rejections, API receipt inventory, test report and changelog.

```powershell
python -m pip install -e ".[forecast,global-map]"
globalairbench-history freeze releases/extended-history/course-final-20261214 `
  --inherit releases/extended-history/milestone-20261214-02 `
  --test-report data/extended-history/course-final-tests.txt `
  --zip releases/extended-history/GlobalAirBench_Extended_History_Course_Final.zip
```

The five investigated OpenAQ locations use minute-ending timestamps. The
aggregate groups unique valid minute periods within an exact UTC hour using
one sensor, pollutant and original unit. At least 45 distinct valid minutes
are required. Each accepted mean is linked to the underlying S3 objects and
count. S3 minute measurements were matched to API raw responses, and sampled
means were checked against the API hourly observed counts and summary means.
Other sampled subhour feeds with different durations or irregular timestamps
remain outside this aggregation rule. Measurements with a documented hourly
period at a shifted wall-clock boundary retain their original intervals.
`inherited_minute_samples.csv` identifies exact-hour minute samples already
accepted in the frozen input. Those inherited values are preserved.
`offhour_source_exclusions.json` records the Almería PM minutes with a
numeric placeholder in S3 and a matching null, flagged minute in v3. The
aggregate excludes that source value before measuring completeness.

The expanded learning report adds station-macro MAE and per-horizon RMSE.
MSE skill is one minus model MSE divided by persistence MSE on the same
forecast pairs. Persistence uses PM2.5 observed at the origin. The 95%
intervals resample paired, circular seven-day UTC blocks shared across all
stations and horizons, with 1,000 replicates and a fixed seed. These
intervals describe the fitted models evaluated on the frozen pairs.
The fitting and scoring inputs use a stable order by station, UTC origin
and horizon so repeated runs with the same data retain the same pair order.

The queue keeps CATALOG pending. A bounded archive invocation can finish its
current batch and pause by consuming `pause-H20.json` or `pause-H24.json`
from the history workspace. Later runs reuse the committed SQLite entries and
raw object versions. The manifest records the exact acquisition state at
freeze.

[OpenAQ measurements and hourly aggregation](https://docs.openaq.org/resources/measurements) ·
[OpenAQ period-ending timestamp standard](https://docs.openaq.org/using-the-api/dates-datetimes)
