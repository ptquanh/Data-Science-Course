"""Freeze an independently verifiable, sparse global observation milestone."""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import timedelta
import gzip
import json
import re
import shutil
from time import monotonic
from uuid import uuid4

import duckdb
import pandas as pd
import pyarrow.parquet as pq

from .geography import SOURCE as GEOGRAPHY_SOURCE, audit_geography
from .global_catalog import export_sensor_details
from .global_collection import baseline_schema, verified_result
from .global_queue import queue_connect
from .http import LIMITS, utcnow
from .openaq import API, timestamp
from .processing import WEATHER
from .release import check_release, sha256
from .stations import POLLUTANTS
from .storage import canonical, exclusive, load, save, write

TABLE = "global_air_quality_hourly"
TABLE_GLOB = "table/year=*/month=*/*.parquet"
SCHEMA_VERSION = "1.1.0"
LAYOUT_VERSION = "global-sparse-1"
LAGS = (1, 3, 6, 12, 24, 48)
WINDOWS = (3, 6, 12, 24)
WEATHER_FIELDS = WEATHER + ["elevation", "weather_grid_latitude", "weather_grid_longitude",
                           "weather_model", "weather_product", "weather_run", "weather_fetched_at"]
HAS_AQ = " OR ".join(f"{p}_valid" for p in POLLUTANTS)


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def data_paths(paths):
    return "[" + ",".join(literal(p.as_posix()) for p in paths) + "]"


def pq_scan(paths):
    return f"read_parquet({data_paths(paths)}, hive_partitioning=false, union_by_name=true)"


def remove_temporary(directory, parent):
    if directory.resolve().parent != parent.resolve():
        raise ValueError("Temporary directory escaped its designated parent")
    shutil.rmtree(directory)


def sorted_partitions(root):
    for path in sorted((root / "partitions").rglob("result.json")):
        result = verified_result(path.parent)
        if result is None:
            raise ValueError(f"Could not verify acquisition checkpoint {path.relative_to(root)}")
        yield path.parent, result


def feature_sql():
    expressions = {}
    for lag in LAGS:
        offset = f"INTERVAL '{lag} hours' PRECEDING"
        expressions[f"pm25_lag{lag}"] = f"max(pm25) OVER (time_range RANGE BETWEEN {offset} AND {offset})"
    for size in WINDOWS:
        window = f"time_range RANGE BETWEEN INTERVAL '{size} hours' PRECEDING AND INTERVAL '1 hour' PRECEDING"
        condition = f"count(pm25) OVER ({window}) = {size}"
        expressions[f"pm25_rolling_mean_{size}h"] = f"CASE WHEN {condition} THEN avg(pm25) OVER ({window}) END"
        if size == 24:
            expressions["pm25_rolling_std_24h"] = f"CASE WHEN {condition} THEN stddev_samp(pm25) OVER ({window}) END"
    return expressions


def merge_month(db, schema, scans, weather, begin, end, output, *, verified_minute_sensors=None):
    window = f"datetime_utc >= {literal(begin)}::TIMESTAMPTZ AND datetime_utc < {literal(end)}::TIMESTAMPTZ"
    fields = ", ".join(schema.names)
    rejected = {}
    for pollutant, sensor_ids in (verified_minute_sensors or {}).items():
        match = f"{pollutant}_aq_source='openaq_s3' AND {pollutant}_sensor_id IN {list(sensor_ids)}"
        for field in (pollutant,f"{pollutant}_valid",f"{pollutant}_sensor_id",f"{pollutant}_aq_source",
                      f"{pollutant}_source_key"):
            old = "false" if field == f"{pollutant}_valid" else "NULL"
            rejected[field] = f"CASE WHEN {match} THEN {old} ELSE {field} END AS {field}"
        if pollutant == "pm25":
            for field in ("pm25_fetched_at","pm25_archive_object_modified_at"):
                rejected[field] = f"CASE WHEN {match} THEN NULL ELSE {field} END AS {field}"
            rejected["qc_flag"] = f"CASE WHEN {match} THEN (qc_flag | 1)::SMALLINT ELSE qc_flag END AS qc_flag"
    screened = ", ".join(rejected.get(field,field) for field in schema.names)
    query = " UNION ALL ".join(
        f"SELECT {fields if frozen else screened}, {int(frozen)} AS frozen, filename AS file FROM "
        f"read_parquet({data_paths(paths)}, hive_partitioning=false, union_by_name=true, filename=true) WHERE {window}"
        for paths, frozen in scans if paths)
    db.execute("CREATE OR REPLACE TEMP TABLE month_source AS " + query)
    db.execute("""
        CREATE OR REPLACE TEMP TABLE duplicate_hours AS
        SELECT station_id, datetime_utc FROM month_source GROUP BY ALL HAVING count(*) > 1
        """)
    matches = "USING (station_id, datetime_utc)"
    dupes = "month_source INNER JOIN duplicate_hours " + matches
    ordering = "frozen DESC, aq_fetched_at DESC NULLS LAST, file"
    winner_ranks = [f"row_number() OVER (hour_key ORDER BY {ordering}) AS metadata_rank"]
    aggregate = {name: f"any_value({name}) FILTER (WHERE metadata_rank=1)" for name in schema.names}
    winner_licenses, unknown_licenses = [], []
    for key in ("station_id", "datetime_utc"):
        aggregate[key] = key
    for pollutant in POLLUTANTS:
        valid = f"{pollutant}_valid"
        source = f"{pollutant}_aq_source"
        order = f"{valid} DESC, frozen DESC, ({source}='openaq_s3') DESC NULLS LAST"
        receipt = "pm25_fetched_at" if pollutant == "pm25" else "aq_fetched_at"
        order += f", {receipt} DESC NULLS LAST, file"
        rank = f"{pollutant}_rank"
        winner_ranks.append(f"row_number() OVER (hour_key ORDER BY {order}) AS {rank}")
        related = [pollutant, source, f"{pollutant}_source_key", f"{pollutant}_sensor_id"]
        if pollutant == "pm25":
            related += ["pm25_fetched_at", "pm25_archive_object_modified_at"]
        for name in related:
            aggregate[name] = f"any_value({name}) FILTER (WHERE {valid} AND {rank}=1)"
        aggregate[valid] = f"bool_or({valid})"
        # Select the license with exactly the same ordering as the observation.
        # A course grid placeholder can win the metadata order but has no observation.
        winning = f"any_value(data_license) FILTER (WHERE {valid} AND {rank}=1)"
        winner_licenses.append(f"string_split({winning}, ' | ')")
        unknown_licenses.append(f"({aggregate[valid]} AND {winning} IS NULL)")
    license_list = f"list_sort(list_distinct(flatten([{', '.join(winner_licenses)}])))"
    aggregate["data_license"] = (f"CASE WHEN {' OR '.join(unknown_licenses)} THEN NULL "
                                 f"ELSE array_to_string({license_list}, ' | ') END")
    weather_order = ("(temperature IS NOT NULL) DESC, (weather_product='reanalysis') DESC, frozen DESC, "
                     "weather_fetched_at DESC NULLS LAST, file")
    if "temperature" in schema.names:
        winner_ranks.append(f"row_number() OVER (hour_key ORDER BY {weather_order}) AS weather_rank")
    for field in WEATHER_FIELDS:
        aggregate[field] = f"any_value({field}) FILTER (WHERE temperature IS NOT NULL AND weather_rank=1)"
    aggregate["aq_fetched_at"] = "max(aq_fetched_at)"
    aggregate["observation_age_minutes"] = "epoch(max(aq_fetched_at)-datetime_utc)/60"
    aggregate["qc_flag"] = ("CAST((bit_or(qc_flag) & ~1) | CASE WHEN bool_or(pm25_valid) THEN 0 ELSE 1 END AS SMALLINT)")
    merge_fields = ", ".join(f"{aggregate[field]} AS {field}" for field in schema.names)
    sql = f"""
        WITH ranked AS (
            SELECT month_source.*, {", ".join(winner_ranks)} FROM {dupes}
            WINDOW hour_key AS (PARTITION BY station_id, datetime_utc)
        ), merged AS (
            SELECT {fields} FROM month_source ANTI JOIN duplicate_hours {matches}
            UNION ALL SELECT {merge_fields} FROM ranked GROUP BY station_id, datetime_utc
        )
        SELECT {fields} FROM merged WHERE {HAS_AQ}
        """
    if weather:
        replaced = [f"CASE WHEN m.temperature IS NOT NULL THEN m.{col} ELSE w.{col} END AS {col}"
                    if col in WEATHER_FIELDS else f"m.{col}" for col in schema.names]
        sql = f"""
            WITH observations AS ({sql}), supplement AS (
                SELECT * FROM {pq_scan(weather)} WHERE {window} AND temperature IS NOT NULL
                QUALIFY row_number() OVER (PARTITION BY station_id,datetime_utc
                    ORDER BY (weather_model='era5') DESC,weather_fetched_at DESC,weather_run DESC)=1
            )
            SELECT {", ".join(replaced)} FROM observations m
            LEFT JOIN supplement w USING (station_id,datetime_utc)
            """
    db.execute(f"COPY ({sql}) TO {literal(output.as_posix())} (FORMAT PARQUET, COMPRESSION ZSTD)")


def materialize(db, stage, baseline, partitions, weather, *, parent=None, verified_minute_sensors=None):
    schema = baseline_schema(baseline)
    inputs = [(path / "hourly.parquet", timestamp(result["start"]), timestamp(result["end"]))
              for path, result in partitions if result["rows"]]
    inherited = parent or baseline
    baseline_files = sorted((inherited / "table").rglob("*.parquet"))
    frozen = load(inherited / "manifest.json")
    first = min([timestamp(frozen.get("start_utc") or frozen["first_utc"])] + [start for _, start, _ in inputs])
    final = max([timestamp(frozen.get("end_utc") or frozen["latest_utc"])] + [end for _, _, end in inputs])
    months = []
    intermediates = stage / ".monthly"
    intermediates.mkdir()
    for begin in pd.date_range(first.replace(day=1, hour=0), final, freq="MS"):
        end = begin + pd.offsets.MonthBegin()
        incoming = [path for path, start, stop in inputs if start < end and stop >= begin]
        supplements = [path for path, start, stop in weather if start < end and stop >= begin]
        if parent:
            course = [p for p in baseline_files
                      if p.parent.name == f"month={begin.month:02d}" and p.parent.parent.name == f"year={begin.year}"]
        else:
            course = [p for p in baseline_files if p.parent.name == f"year={begin.year}"]
        if not incoming and not course:
            continue
        if parent and len(course) == 1 and not incoming and not supplements:
            months.append((begin, end, course[0]))
            continue
        temp = intermediates / f"{begin:%Y-%m}.parquet"
        merge_month(db, schema, [(course, True), (incoming, False)], supplements, begin.isoformat(), end.isoformat(), temp,
                    verified_minute_sensors=verified_minute_sensors)
        months.append((begin, end, temp))
    features = feature_sql()
    select = ", ".join(f"{features[name]} AS {name}" if name in features else name for name in schema.names)
    geography = stage / "catalog" / "geography.parquet"
    attach = ""
    output_fields = "a.*"
    if geography.is_file():
        attach = f"LEFT JOIN {pq_scan([geography])} g USING(location_id)"
        output_fields += (" REPLACE (coalesce(g.country,a.country) AS country, "
                          "coalesce(g.continent,a.continent) AS continent)")
    for index, (begin, end, temp) in enumerate(months):
        if pq.ParquetFile(temp).metadata.num_rows == 0:
            continue
        inputs = [temp] if index == 0 else [months[index - 1][2], temp]
        target = stage / "table" / f"year={begin.year}" / f"month={begin.month:02d}" / "hourly.parquet"
        target.parent.mkdir(parents=True)
        lo, hi = [literal(t.isoformat()) + "::TIMESTAMPTZ" for t in (begin, end)]
        history = literal((begin - timedelta(hours=48)).isoformat()) + "::TIMESTAMPTZ"
        db.execute(f"""
            COPY (
                WITH exact_features AS (
                    SELECT {select} FROM {pq_scan(inputs)}
                    WHERE datetime_utc >= {history} AND datetime_utc < {hi}
                    WINDOW time_range AS (PARTITION BY station_id ORDER BY datetime_utc)
                )
                SELECT {output_fields} FROM exact_features a {attach}
                WHERE a.datetime_utc >= {lo} ORDER BY a.station_id,a.datetime_utc
            ) TO {literal(target.as_posix())} (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 32768)
            """)
    remove_temporary(intermediates, stage)


def sql_views(cutoff):
    asof = literal(cutoff) + "::TIMESTAMPTZ"
    counts = ", ".join(f"count_if({p}_valid) AS {p}_hours" for p in POLLUTANTS)
    cols = ", ".join(f"sum({p}_hours) AS {p}_hours, count_if({p}_hours>0) AS {p}_stations" for p in POLLUTANTS)
    by_sensor = "\nUNION ALL\n".join(f"""
SELECT station_id, location_id, {p}_sensor_id AS sensor_id, '{p}' AS pollutant,
       min(datetime_utc) AS first_valid_hour_utc,max(datetime_utc) AS latest_valid_hour_utc,count(*) AS valid_hours
FROM {TABLE} WHERE {p}_valid GROUP BY station_id,location_id,{p}_sensor_id
""".strip() for p in POLLUTANTS)
    monthly_cols = ", ".join(f"coalesce(m.{p}_hours,0) AS {p}_hours" for p in POLLUTANTS)
    return f"""SET TimeZone = 'UTC';
CREATE OR REPLACE VIEW {TABLE} AS
SELECT * FROM read_parquet('{TABLE_GLOB}', hive_partitioning=false);

CREATE OR REPLACE VIEW global_station_catalog AS
SELECT * FROM read_parquet('catalog/locations.parquet');

CREATE OR REPLACE VIEW station_geography AS
SELECT * FROM read_parquet('catalog/geography.parquet');

CREATE OR REPLACE VIEW global_sensor_catalog AS
SELECT s.*,c.first AS location_first_utc,c.latest AS location_latest_utc,
       d.first_utc AS sensor_first_utc,d.latest_utc AS sensor_latest_utc,
       d.checked_at_utc AS sensor_checked_at_utc,d.method AS sensor_details_method
FROM read_parquet('catalog/sensors.parquet') s
JOIN global_station_catalog c USING (location_id)
LEFT JOIN read_parquet('catalog/sensor_details.parquet') d USING(location_id,sensor_id);

CREATE OR REPLACE VIEW station_observation_coverage AS
SELECT station_id, location_id, any_value(station_name) AS station_name, any_value(country) AS country,
       any_value(continent) AS continent, any_value(latitude) AS latitude, any_value(longitude) AS longitude,
       min(datetime_utc) AS first_observation_utc, max(datetime_utc) AS latest_observation_utc,
       max(datetime_utc) FILTER (WHERE pm25_valid AND pm25_fetched_at <= {asof}) AS latest_received_pm25_utc,
       count(*) AS observed_hours, {counts}, count(temperature) AS weather_hours
FROM {TABLE} GROUP BY station_id, location_id;

CREATE OR REPLACE VIEW world_station_map AS
SELECT c.location_id, coalesce(o.station_id,c.station_id) AS station_id, c.station_name,
       coalesce(o.country,g.country,c.country) AS country, coalesce(o.continent,g.continent,c.continent) AS continent,
       g.reported_country, g.reported_continent, g.geography_status,
       g.geography_id, g.geography_name, g.geography_type,
       c.latitude, c.longitude, c.activity, c.eligibility, c.first, c.latest AS latest_metadata_utc,
       c.has_pm25 AS catalog_pm25, c.has_other_pollutants AS catalog_other_pollutants,
       coalesce(o.observed_hours,0) AS observed_hours, coalesce(o.pm25_hours,0) AS pm25_hours,
       o.latest_observation_utc
FROM global_station_catalog c LEFT JOIN station_geography g USING (location_id)
LEFT JOIN station_observation_coverage o USING (location_id);

CREATE OR REPLACE VIEW station_clusters_1_degree AS
SELECT CAST(floor(latitude) AS INTEGER) AS latitude_bin, CAST(floor(longitude) AS INTEGER) AS longitude_bin,
       count(*) AS discovered, count_if(observed_hours>0) AS observed
FROM world_station_map WHERE latitude IS NOT NULL AND longitude IS NOT NULL GROUP BY ALL;

CREATE OR REPLACE VIEW country_coverage AS
SELECT country, min(geography_id) AS geography_id, min(geography_name) AS geography_name,
       min(geography_type) AS geography_type,
       count(*) AS discovered_stations, count_if(eligibility='eligible_metadata') AS eligible_stations,
       count_if(observed_hours>0) AS observed_stations, count_if(pm25_hours>0) AS pm25_stations,
       count_if(observed_hours>0 AND geography_status IN ('confirmed_polygon','corrected_polygon'))
           AS station_coordinates_confirmed,
       count_if(observed_hours>0 AND geography_status IN ('confirmed_near_coast','corrected_near_coast'))
           AS station_coordinates_matched_near_coast,
       sum(observed_hours) AS observed_hours, avg(CAST(observed_hours>0 AS INT)) AS observed_share_of_catalog
FROM world_station_map GROUP BY country;

CREATE OR REPLACE VIEW continent_coverage AS
SELECT continent, count(DISTINCT country) AS countries_discovered,
       count(DISTINCT country) FILTER (WHERE observed_hours>0) AS countries_observed,
       count(*) AS discovered_stations, count_if(eligibility='eligible_metadata') AS eligible_stations,
       count_if(observed_hours>0) AS observed_stations, sum(observed_hours) AS station_hours
FROM world_station_map GROUP BY continent;

CREATE OR REPLACE VIEW pollutant_availability AS
SELECT country, {cols} FROM station_observation_coverage GROUP BY country;

CREATE OR REPLACE VIEW observed_sensor_coverage AS
{by_sensor};

CREATE OR REPLACE VIEW weather_collection_status AS
SELECT station_id, country, observed_hours, weather_hours,
       weather_hours::DOUBLE/observed_hours AS observed_hours_weather_share,
       CASE WHEN weather_hours=0 THEN 'PENDING_OR_UNAVAILABLE'
            WHEN weather_hours=observed_hours THEN 'TEMPERATURE_COMPLETE' ELSE 'PARTIAL' END AS collection_status
FROM station_observation_coverage;

CREATE OR REPLACE VIEW station_monthly_pm25 AS
SELECT station_id, date_trunc('month', datetime_utc) AS month_utc,
       avg(pm25) AS sampled_station_pm25_mean, count(pm25) AS valid_hours
FROM {TABLE} WHERE pm25_valid GROUP BY ALL;

CREATE OR REPLACE VIEW station_hourly_pm25_profile AS
SELECT station_id, local_hour, avg(pm25) AS sampled_station_pm25_mean, count(pm25) AS valid_hours
FROM {TABLE} WHERE pm25_valid GROUP BY ALL;

CREATE OR REPLACE VIEW station_freshness AS
SELECT station_id, location_id, latest_observation_utc, latest_received_pm25_utc,
       epoch({asof}-latest_received_pm25_utc)/3600 AS pm25_age_hours,
       CASE WHEN latest_received_pm25_utc IS NULL THEN 'UNAVAILABLE'
            WHEN {asof}-latest_received_pm25_utc <= INTERVAL '3 hours' THEN 'FRESH'
            WHEN {asof}-latest_received_pm25_utc <= INTERVAL '24 hours' THEN 'DELAYED'
            ELSE 'STALE' END AS freshness
FROM station_observation_coverage;

CREATE OR REPLACE VIEW forecast_availability AS
SELECT f.*, freshness='FRESH' AS persistence_candidate,
       b.historical_label_candidate AS course_v11_historical_label_candidate,
       b.eligible_configuration_horizons AS course_v11_eligible_configuration_horizons,
       b.live_forecast_test_status AS course_v11_operational_smoke_status,
       b.recommendation_ready AS course_v11_recommendation_ready
FROM station_freshness f LEFT JOIN (
    SELECT unnest(stations, recursive:=true) FROM read_json_auto('course_v11/station_eligibility.json')
) b USING (station_id);

CREATE OR REPLACE VIEW historical_completeness AS
WITH monthly AS (
    SELECT station_id, date_trunc('month', datetime_utc) AS month_utc,
           count(*) AS observed_hours, {counts}, count(temperature) AS weather_hours
    FROM {TABLE} GROUP BY ALL
), station_months AS (
    SELECT s.station_id, calendar.month_utc, date_diff('hour',greatest(calendar.month_utc,s.first_observation_utc),
           least(calendar.month_utc + INTERVAL '1 month',s.latest_observation_utc + INTERVAL '1 hour')) AS hours_within_observed_span
    FROM station_observation_coverage s CROSS JOIN LATERAL generate_series(
        date_trunc('month',s.first_observation_utc),date_trunc('month',s.latest_observation_utc),INTERVAL '1 month'
    ) AS calendar(month_utc)
), denominator AS (
    SELECT sm.*, coalesce(m.observed_hours,0) AS observed_hours, {monthly_cols},
           coalesce(m.weather_hours,0) AS weather_hours
    FROM station_months sm LEFT JOIN monthly m USING (station_id,month_utc)
)
SELECT *, observed_hours::DOUBLE/hours_within_observed_span AS observed_hour_share,
       pm25_hours::DOUBLE/hours_within_observed_span AS observed_pm25_share FROM denominator;
"""


def install_views(db, root, cutoff):
    sql = sql_views(cutoff)
    for relative in (TABLE_GLOB, "catalog/locations.parquet", "catalog/sensors.parquet", "catalog/sensor_details.parquet",
                     "catalog/geography.parquet",
                     "course_v11/station_eligibility.json"):
        sql = sql.replace(literal(relative), literal((root / relative).resolve().as_posix()))
    db.execute(sql)


def write_provenance(stage, root, raw, partitions, *, include_discovery=True):
    runs = [load(path) for path in (root / "runs").glob("*.json")]
    logs = {run["log"] for run in runs if run and run.get("log")}
    run_windows = defaultdict(list)
    for run in runs:
        if run and run.get("log") and run.get("started") and run.get("finished"):
            run_windows[run["log"]].append((timestamp(run["started"]), timestamp(run["finished"])))
    benchmark = load(root / "weather_benchmark.json") or {}
    if benchmark.get("open_meteo_attempt_log"):
        logs.add(benchmark["open_meteo_attempt_log"])
    probe = load(root / "early_archive_probe.json") or {}
    if probe.get("requests_log"):
        logs.add(probe["requests_log"])
        checked = timestamp(probe["checked_utc"])
        started = timestamp(probe["started"]) if probe.get("started") else checked - timedelta(minutes=10)
        run_windows[probe["requests_log"]].append((started, checked))
    discovery_from = None
    if include_discovery:
        metadata_fetched = load(root / "catalog" / "countries.json")["downloaded_utc"]
        discovery_from = timestamp(metadata_fetched) - timedelta(minutes=10)
    discovery_urls = {API + name for name in ("locations", "countries", "providers", "licenses")}
    counts = defaultdict(Counter)
    with gzip.open(stage / "collection_requests.jsonl.gz", "wb") as stream:
        for path in sorted((raw / "logs").glob("requests-*.jsonl")):
            with path.open("rb") as log:
                for line in log:
                    try:
                        entry = json.loads(line)
                        params = entry.get("params") or {}
                        requested = timestamp(entry["time"])
                        is_discovery = discovery_from and entry["url"] in discovery_urls and requested >= discovery_from
                        is_benchmark = (discovery_from and entry["provider"] == "open-meteo" and benchmark.get("start")
                                        and params.get("start_date") == benchmark["start"][:10]
                                        and params.get("end_date") == benchmark["end"][:10]
                                        and requested >= discovery_from)
                        selected_run = (path.name in logs if include_discovery else
                                        any(begin <= requested <= end for begin,end in run_windows[path.name]))
                        if not (selected_run or is_discovery or is_benchmark):
                            continue
                    except (ValueError, KeyError):
                        continue
                    # Continuation tokens are opaque service state, unnecessary for review.
                    safe = {key: value for key, value in params.items()
                            if not any(x in key.lower() for x in ("key", "token", "authorization", "secret"))}
                    copied = {key: entry[key] for key in ("time", "provider", "url", "weight", "attempt", "status",
                                                          "bytes", "outcome", "remaining") if key in entry}
                    copied["params"] = safe
                    stream.write(canonical(copied) + b"\n")
                    counter = counts[entry["provider"]]
                    counter["attempts"] += 1
                    counter["weight"] += entry["weight"]
                    counter["response_bytes"] += entry.get("bytes") or 0
                    counter[f"http_{entry['status']}"] += 1
    with gzip.open(stage / "source_inventory.jsonl.gz", "wb") as inventory:
        for directory, result in partitions:
            with gzip.open(directory / "source.jsonl.gz", "rb") as stream:
                for line in stream:
                    record = dict(json.loads(line), task=directory.relative_to(root / "partitions").as_posix(),
                                  station_id=result["station_id"])
                    inventory.write(canonical(record) + b"\n")
    return {key: dict(values) for key, values in counts.items()}


def selection_snapshot(root, stage):
    with closing(queue_connect(root)) as db:
        db.execute("BEGIN")
        status = [dict(row) for row in db.execute("""
            SELECT phase,state,count(*) AS tasks FROM tasks GROUP BY phase,state ORDER BY phase,state
            """)]
        tasks = db.execute("""
            SELECT t.id,t.location_id,s.station_id,s.country,s.continent,t.phase,t.start_utc,t.end_utc,
                   t.state,t.attempts,t.summary FROM tasks t JOIN stations s ON t.location_id=s.id ORDER BY t.id
            """)
        with gzip.open(stage / "queue.jsonl.gz", "wb") as stream:
            for row in tasks:
                stream.write(canonical(dict(row)) + b"\n")
        save(stage / "queue_status.json", status)
        selections = db.execute("""
            SELECT s.station_id,x.payload FROM sensor_selection x JOIN stations s ON x.location_id=s.id ORDER BY s.station_id
            """)
        save(stage / "selected_sensors.json", {row["station_id"]: json.loads(row["payload"]) for row in selections})
        published = {(row["phase"], row["id"]) for row in db.execute(
            "SELECT phase,id FROM tasks WHERE state IN ('done','no_data')")}
    return status, published


def coverage_map(stage, reference_map, db):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.collections import PolyCollection

    polygons = []
    for feature in load(reference_map)["features"]:
        if feature["geometry"] is None:
            continue
        geometry = feature["geometry"]
        rings = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
        polygons.extend(polygon[0] for polygon in rings if polygon)
    observed = db.execute("SELECT * FROM station_observation_coverage ORDER BY continent, station_id").fetchdf()
    discovered = db.execute("SELECT longitude,latitude FROM world_station_map WHERE latitude IS NOT NULL").fetchdf()
    fig, axes = plt.subplots(figsize=(15, 8), layout="constrained")
    axes.add_collection(PolyCollection(polygons, facecolors="#e9edf1", edgecolors="#a9b8c5", linewidths=.32))
    axes.scatter(discovered.longitude, discovered.latitude, s=2.2, color="#536a7a", alpha=.13, label="OpenAQ catalog")
    for name, group in observed.groupby("continent", sort=True):
        axes.scatter(group.longitude, group.latitude, s=16, edgecolor="white", linewidth=.3, label=name, alpha=.85)
    axes.set(xlim=(-180, 180), ylim=(-88, 86), xlabel="Longitude (°)", ylabel="Latitude (°)")
    axes.set_aspect("equal")
    axes.set_title(f"GlobalAirBench milestone · {len(observed):,} stations with observations in "
                   f"{observed.country.nunique():,} countries and territories", loc="left", weight="bold")
    axes.grid(alpha=.16)
    axes.legend(loc="lower center", ncol=4, frameon=True, fontsize=9, markerscale=1.35)
    fig.savefig(stage / "coverage.png", dpi=150, facecolor="white")
    plt.close(fig)
    features = []
    for row in observed.itertuples(index=False):
        features.append(dict(type="Feature",
                             geometry=dict(type="Point", coordinates=[row.longitude, row.latitude]),
                             properties=dict(station_id=row.station_id, location_id=int(row.location_id),
                                             country=row.country, continent=row.continent,
                                             observed_hours=int(row.observed_hours), pm25_hours=int(row.pm25_hours))))
    save(stage / "observed_stations.geojson", dict(type="FeatureCollection", features=features))


def preserved_observations(db, snapshot):
    source = pq_scan(sorted((snapshot / "table").rglob("*.parquet")))
    preserve = " OR ".join(f"(a.{p}_valid AND a.{p} IS DISTINCT FROM b.{p})" for p in POLLUTANTS)
    check = db.execute(f"""
        SELECT count_if({preserve}) FROM {source} a LEFT JOIN {TABLE} b USING(station_id,datetime_utc)
        """).fetchall()[0][0]
    if check:
        raise ValueError(f"Release changed {check} valid observations from {snapshot.name}")
    return check


def release_metrics(db, baseline):
    counts = ", ".join(f"count_if({p}_valid) AS {p}" for p in POLLUTANTS)
    masks = " OR ".join(f"{p}_valid IS DISTINCT FROM ({p} IS NOT NULL)" for p in POLLUTANTS)
    invalid_values = " OR ".join(f"{p}_valid AND ({p}<0 OR NOT isfinite({p}))" for p in POLLUTANTS)
    counts_weather = ", ".join(f"count({p}) AS {p}" for p in WEATHER)
    row = db.execute(f"""
        SELECT count(*) AS row_count,count(DISTINCT station_id) AS stations,
               count(DISTINCT country) AS countries,count(DISTINCT continent) AS continents,
               count(*)-count(DISTINCT (station_id,datetime_utc)) AS duplicate_keys,
               count_if({masks}) AS invalid_masks,count_if(NOT ({HAS_AQ})) AS empty_hours,
               count_if({invalid_values}) AS invalid_pollutant_values,
               count_if(station_id IS NULL OR datetime_utc IS NULL) AS null_keys,
               count_if(date_trunc('hour',datetime_utc)!=datetime_utc) AS off_hour,
               count_if(pm25_valid AND pm25_fetched_at IS NULL) AS pm25_missing_receipt,
               min(datetime_utc)::VARCHAR AS first_utc,max(datetime_utc)::VARCHAR AS latest_utc
        FROM {TABLE}
        """).fetchdf().iloc[0].to_dict()
    for field in ("duplicate_keys", "invalid_masks", "invalid_pollutant_values", "empty_hours", "null_keys",
                  "off_hour", "pm25_missing_receipt"):
        if row[field]:
            raise ValueError(f"Global milestone violates {field}: {row[field]}")
    value_counters = db.execute(f"SELECT {counts} FROM {TABLE}").fetchdf().iloc[0].to_dict()
    weather_counters = db.execute(f"SELECT {counts_weather} FROM {TABLE}").fetchdf().iloc[0].to_dict()
    by_region = db.execute("""
        SELECT continent, count(*), count(DISTINCT country) FROM station_observation_coverage GROUP BY continent
        """).fetchall()
    freshness = db.execute("SELECT freshness,count(*) FROM station_freshness GROUP BY freshness").fetchall()
    weather_products = db.execute(f"SELECT weather_model,count(*) FROM {TABLE} GROUP BY ALL").fetchall()
    geo = db.execute("""
        SELECT geography_status,count(*) FROM world_station_map WHERE observed_hours>0 GROUP BY ALL
        """).fetchall()
    spatial_countries = db.execute("""
        SELECT count(DISTINCT country) FROM world_station_map WHERE observed_hours>0
        AND geography_status IN ('confirmed_polygon','corrected_polygon')
        """).fetchone()[0]
    spatial_countries_coastal = db.execute("""
        SELECT count(DISTINCT country) FROM world_station_map WHERE observed_hours>0
        AND geography_status IN ('confirmed_polygon','corrected_polygon','confirmed_near_coast','corrected_near_coast')
        """).fetchone()[0]
    # Check all six valid baseline fields at their original keys, including overlapping live rows.
    check = preserved_observations(db, baseline)
    return dict(row, columns=len(db.execute(f"DESCRIBE {TABLE}").fetchall()), valid_by_pollutant=value_counters,
                weather_by_variable=weather_counters, baseline_observation_mismatches=check,
                weather_products={k or "missing": v for k, v in weather_products},
                by_continent={key: dict(stations=n,countries=c) for key,n,c in by_region}, freshness=dict(freshness),
                geography_observed_stations=dict(geo), countries_with_polygon_verified_observations=spatial_countries,
                countries_with_polygon_or_coastal_match=spatial_countries_coastal)


def freeze(root, raw, baseline, destination, natural_earth, map_units):
    if destination.exists():
        raise FileExistsError("Choose a new immutable milestone directory")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]+", destination.name):
        raise ValueError("Milestone name must contain lowercase letters, numbers or hyphens")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = destination.parent / f".{destination.name}-{uuid4().hex}"
    started = monotonic()
    with exclusive(destination.parent / "release.lock"), exclusive(root / "archive.worker.lock", timeout=4), \
            exclusive(root / "live.worker.lock", timeout=4), exclusive(root / "weather.worker.lock", timeout=4), \
            exclusive(root / "sensor-detail.worker.lock", timeout=4):
        if destination.exists():
            raise FileExistsError(destination)
        stage.mkdir()
        try:
            status, published = selection_snapshot(root, stage)
            partitions = [(p, r) for p, r in sorted_partitions(root)
                          if p.relative_to(root / "partitions").parts[0] == "LIVE" or (p.parent.name, int(p.name)) in published]
            weather = []
            weather_inventory = []
            for marker in sorted((root / "weather-parts").glob("*.json")):
                parsed = load(marker)
                weather.append((marker.parent / parsed["file"], timestamp(parsed["start"]), timestamp(parsed["end"])))
                weather_inventory.append(parsed)
            save(stage / "weather_inventory.json", weather_inventory)
            summary = load(root / "catalog_summary.json")
            course = check_release(baseline)
            cutoff = utcnow().isoformat()
            (stage / "catalog").mkdir()
            for name in ("locations.parquet", "sensors.parquet", "countries.json", "providers.json", "licenses.json"):
                shutil.copyfile(root / "catalog" / name, stage / "catalog" / name)
            audit_geography(stage / "catalog" / "locations.parquet", map_units, stage / "catalog" / "geography.parquet")
            summary["sensor_details"] = export_sensor_details(root, stage / "catalog" / "sensor_details.parquet")
            with duckdb.connect() as audit:
                n, links, ids = audit.execute("""
                    SELECT count(*),count(DISTINCT (location_id,sensor_id)),count(DISTINCT sensor_id)
                    FROM read_parquet(?)
                    """, [str(stage / "catalog" / "sensors.parquet")]).fetchone()
            if n != summary["sensor_records"] or links != n:
                raise ValueError("Catalog sensor count or unique station-sensor keys do not match")
            summary["sensor_ids"] = ids
            save(stage / "catalog_summary.json", summary)
            (stage / "course_v11").mkdir()
            for name in ("station_eligibility.json", "station_eligibility_by_horizon.csv", "splits.json", "SHA256SUMS"):
                shutil.copyfile(baseline / name, stage / "course_v11" / name)
            schema = load(baseline / "schema.json")
            save(stage / "schema.json", dict(schema, storage_version=LAYOUT_VERSION, sparsity="valid observed AQ hours only",
                                             geography="OpenAQ and Natural Earth point-in-polygon concordance; original "
                                             "reported codes are in catalog/geography.parquet"))
            if (root / "weather_benchmark.json").exists():
                shutil.copyfile(root / "weather_benchmark.json", stage / "weather_benchmark.json")
            if (root / "runs").exists():
                shutil.copytree(root / "runs", stage / "runs")
            write(stage / "views.sql", sql_views(cutoff).encode())
            write(stage / "README.md", RELEASE_README.encode())
            with duckdb.connect() as db:
                db.execute("SET TimeZone='UTC'; SET memory_limit='2GB'; SET threads=4")
                spill = (stage / ".duckdb-spill").resolve()
                db.execute(f"SET temp_directory={literal(spill.as_posix())}")
                materialize(db, stage, baseline, partitions, weather)
                install_views(db, stage, cutoff)
                metrics = release_metrics(db, baseline)
                for name in ("station_observation_coverage", "world_station_map", "station_freshness", "country_coverage",
                             "continent_coverage", "forecast_availability", "weather_collection_status",
                             "observed_sensor_coverage"):
                    path = (stage / f"{name}.csv").as_posix()
                    db.execute(f"COPY (SELECT * FROM {name} ORDER BY ALL) TO {literal(path)} (HEADER, FORMAT CSV)")
                path = (stage / "observed_geography_audit.csv").as_posix()
                db.execute(f"""COPY (
                    SELECT s.station_id,s.latitude,s.longitude,g.* FROM station_observation_coverage s
                    JOIN station_geography g USING(location_id) ORDER BY s.station_id
                    ) TO {literal(path)} (HEADER, FORMAT CSV)""")
                coverage_map(stage, natural_earth, db)
            if spill.exists():
                remove_temporary(spill, stage)
            request_counts = write_provenance(stage, root, raw, partitions)
            parquet_bytes = sum(p.stat().st_size for p in (stage / "table").rglob("*.parquet"))
            manifest = dict(metrics, schema_version=SCHEMA_VERSION, storage_version=LAYOUT_VERSION,
                            acquisition_scope="geographic coverage milestone; historical and weather backfill pending",
                            generated_utc=cutoff, queue_status=status, catalog=summary, processed_parquet_bytes=parquet_bytes,
                            raw_bytes=sum(p.stat().st_size for p in raw.rglob("*") if p.is_file()),
                            global_weather_cache_bytes=sum(p.stat().st_size for p in (root / "weather").rglob("*") if p.is_file()),
                            free_disk_bytes=shutil.disk_usage(raw).free, request_limits=LIMITS, request_counts=request_counts,
                            partition_count=len(list((stage / "table").rglob("*.parquet"))),
                            elapsed_seconds=round(monotonic()-started, 2), baseline_rows=course["rows"],
                            baseline_sha256sums=sha256(baseline / "SHA256SUMS"),
                            observed_station_map_source="https://www.naturalearthdata.com/about/terms-of-use/",
                            geography_source=GEOGRAPHY_SOURCE, geography_source_sha256=sha256(map_units),
                            map_background_sha256=sha256(natural_earth))
            save(stage / "manifest.json", manifest)
            paths = sorted(path for path in stage.rglob("*") if path.is_file())
            write(stage / "SHA256SUMS", "".join(f"{sha256(path)}  {path.relative_to(stage).as_posix()}\n"
                                                for path in paths).encode())
            if stage.resolve().parent != destination.resolve().parent:
                raise ValueError("Milestone staging and destination directories have different parents")
            stage.rename(destination)
        finally:
            if stage.exists():
                remove_temporary(stage, destination.parent)
    return manifest


def verify(root):
    seen = set()
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        checksum, relative = line.split("  ", 1)
        path = root / relative
        if not path.resolve().is_relative_to(root.resolve()) or relative in seen or sha256(path) != checksum:
            raise ValueError(f"Invalid release checksum entry {relative}")
        seen.add(relative)
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()} - {"SHA256SUMS"}
    if actual != seen:
        raise ValueError("Release has unchecked or absent files")
    with duckdb.connect() as db:
        manifest = load(root / "manifest.json")
        db.execute("SET TimeZone='UTC'")
        pattern = literal((root / TABLE_GLOB).resolve().as_posix())
        db.execute(f"CREATE VIEW {TABLE} AS SELECT * FROM read_parquet({pattern}, hive_partitioning=false)")
        row = db.execute(f"SELECT count(*), count(DISTINCT (station_id,datetime_utc)) FROM {TABLE}").fetchone()
        if row != (manifest["row_count"], manifest["row_count"]):
            raise ValueError("Frozen manifest row count or key uniqueness is incorrect")
        sample_count = verify_features(db)
    return dict(files=len(seen), row_count=row[0], duplicate_keys=row[0]-row[1], exact_feature_samples=sample_count)


def verify_features(db, modulus=8192):
    names = list(feature_sql())
    expected = {}
    for lag in LAGS:
        expected[f"pm25_lag{lag}"] = f"max(value) FILTER (WHERE delta={lag})"
    for hours in WINDOWS:
        within = f"FILTER (WHERE delta<={hours})"
        expected[f"pm25_rolling_mean_{hours}h"] = f"CASE WHEN count(value) {within}={hours} THEN avg(value) {within} END"
    expected["pm25_rolling_std_24h"] = "CASE WHEN count(value) FILTER (WHERE delta<=24)=24 " \
                                      "THEN stddev_samp(value) FILTER (WHERE delta<=24) END"
    aggregates = ",".join(f"{expression} AS {name}" for name, expression in expected.items())
    errors = " OR ".join(f"(a.{name} IS NULL) != (e.{name} IS NULL) OR abs(a.{name}-e.{name})>1e-7"
                         for name in names)
    fields = ", ".join(names)
    n, errs = db.execute(f"""
        WITH anchors AS (
            SELECT station_id,datetime_utc,{fields} FROM {TABLE}
            WHERE hash(station_id,datetime_utc)%{int(modulus)}=0 OR
                  (day(datetime_utc)=1 AND hour(datetime_utc)=0 AND hash(station_id)%8=0)
        ), probes AS (
            SELECT a.station_id,a.datetime_utc,r.delta,p.pm25 AS value
            FROM anchors a CROSS JOIN range(1,49) r(delta)
            LEFT JOIN {TABLE} p ON p.station_id=a.station_id
                        AND p.datetime_utc=a.datetime_utc-r.delta*INTERVAL '1 hour'
        ), expected AS (
            SELECT station_id,datetime_utc,{aggregates} FROM probes GROUP BY station_id,datetime_utc
        )
        SELECT count(*),count_if({errors}) FROM anchors a JOIN expected e USING (station_id,datetime_utc)
        """).fetchone()
    if errs:
        raise ValueError(f"Exact UTC lag or rolling check failed on {errs} sampled rows")
    return n


RELEASE_README = """# GlobalAirBench Global Expansion

This immutable progress milestone contains measured station hours in one logical
table. It inherits the Course v1.1 column schema and preserves its verified
observations at overlapping keys. Course v1.1 remains the benchmark snapshot.

Run from this directory with DuckDB.

```sql
.read views.sql
SELECT * FROM continent_coverage ORDER BY continent;
SELECT * FROM country_coverage ORDER BY observed_stations DESC;
```

`manifest.json` describes the freeze and `SHA256SUMS` covers every shipped file.
`queue.jsonl.gz` holds the planned ranges and the completion state at freeze.
`source_inventory.jsonl.gz` records cache fingerprints and receipt times for
global tasks. The Course v1.1 checksums and benchmark metadata are under
`course_v11/`. Its data remains in its original release.

Period-ending AQ labels, masks, units and columns retain the v1.1 conventions.
A timestamp appears only when at least one supported pollutant is valid. Lag
and rolling features use exact prior UTC hours. Weather can be null. Use the
weather model, run, grid coordinates and elevation to distinguish native-grid
ERA5 from the Open-Meteo product. The native adapter does not validate
precipitation and radiation, so they stay null in that product.

`world_station_map` includes discovered stations and identifies those with
observations. The geography audit retains original OpenAQ labels and checks
coordinates against Natural Earth 1:10m map units. It corrects supported cases
and marks unresolved boundary, coast and unmatched cases.
Station coordinates in `observed_stations.geojson` are measured
deployments. Country and continent coverage counts apply to the observed
network. Monthly and hourly PM2.5 views aggregate readings within each station.
Freshness uses the freeze time, not the current system clock.

Sources are OpenAQ, Open-Meteo and Earthmover's ERA5 mirror of Copernicus Climate
Change Service information. OpenAQ license names, attribution text and source
terms are in the catalog. The map background is Natural Earth public-domain
geography. The weather benchmark contains direct provenance links.
"""
