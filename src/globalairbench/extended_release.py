"""Publish verified Extended History geographic and temporal milestones."""
from collections import Counter
import csv
import gzip
from hashlib import sha256 as digest
import json
import shutil
from uuid import uuid4

import duckdb

from .global_collection import checkpoint, verified_result
from .global_release import (TABLE, TABLE_GLOB, install_views, literal, materialize, preserved_observations,
                             release_metrics, remove_temporary, selection_snapshot, sql_views, verify, write_provenance)
from .http import utcnow
from .openaq import timestamp
from .release import check_release, sha256
from .stations import POLLUTANTS
from .storage import exclusive, load, save, write


def output_csv(db, query, path):
    db.execute(f"COPY ({query}) TO {literal(path.as_posix())} (FORMAT CSV, HEADER)")


def coverage(db, stage, course):
    by_pollutant = ", ".join(f"count_if({p}_valid) AS {p}_hours" for p in POLLUTANTS)
    members = "[" + ",".join(literal(s["station_id"]) for s in load(course / "stations.json")) + "]"
    db.execute(f"""
        CREATE TEMP TABLE station_year AS
        SELECT station_id,any_value(location_id) AS location_id,year(datetime_utc) AS year_utc,
               station_id IN {members} AS course_benchmark_station,
               min(datetime_utc) AS earliest_measured_utc,max(datetime_utc) AS latest_measured_utc,
               count(*) AS observed_hours,count(temperature) AS weather_joined_hours,{by_pollutant}
        FROM {TABLE} GROUP BY station_id,year(datetime_utc)
        """)
    output_csv(db, "SELECT * FROM station_year ORDER BY station_id,year_utc", stage / "station_year_coverage.csv")
    output_csv(db, """
        SELECT station_id,any_value(location_id) AS location_id,min(earliest_measured_utc) AS first_measured_utc,
               max(latest_measured_utc) AS last_measured_utc,count(*) AS years_with_observations,
               bool_or(course_benchmark_station) AS course_benchmark_station,
               string_agg(year_utc::VARCHAR, ',' ORDER BY year_utc) AS observed_years_utc,
               count_if(pm25_hours>0) AS years_with_pm25,
               string_agg(year_utc::VARCHAR, ',' ORDER BY year_utc) FILTER (WHERE pm25_hours>0) AS pm25_years_utc,
               sum(observed_hours) AS observed_hours,sum(pm25_hours) AS pm25_hours,
               sum(weather_joined_hours) AS weather_joined_hours
        FROM station_year GROUP BY station_id ORDER BY station_id
        """, stage / "station_history.csv")
    output_csv(db, """
        SELECT s.*,g.geography_id,g.geography_name FROM observed_sensor_coverage s
        JOIN station_geography g USING(location_id) ORDER BY station_id,pollutant,sensor_id
        """, stage / "sensor_coverage.csv")
    yearly = db.execute(f"""
        SELECT year_utc,count(*) AS stations,sum(observed_hours) AS station_hours,
               sum(pm25_hours) AS pm25_hours,sum(weather_joined_hours) AS weather_joined_hours
        FROM station_year GROUP BY year_utc ORDER BY year_utc
        """).fetchall()
    return {str(year): dict(stations=stations, station_hours=hours, pm25_hours=pm25, weather_joined_hours=weather)
            for year,stations,hours,pm25,weather in yearly}


def checkpoint_audit(stage, partitions):
    archive_audit = Counter()
    with (stage / "archive_rejections.csv").open("w", encoding="utf-8", newline="") as stream:
        fields = ("station_id","start_utc","end_utc","source_key","etag","reason")
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for directory, result in partitions:
            archive_audit.update(result.get("audit", {}))
            for counter in ("unrecognized_sensor_records","archive_rejected_objects"):
                archive_audit[counter] += result.get(counter, 0)
            if result.get("archive_rejected_objects"):
                with gzip.open(directory / "source.jsonl.gz", "rt", encoding="utf-8") as index:
                    for line in index:
                        obj = json.loads(line)
                        if obj.get("rejected"):
                            writer.writerow(dict(station_id=result["station_id"],start_utc=result["start"],
                                                 end_utc=result["end"],source_key=obj["key"],etag=obj["etag"],
                                                 reason=obj["rejected"]))
    return dict(archive_audit)


def freeze_extended(root, raw, course, parent, destination, *, inherit=None, test_report=None):
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with exclusive(destination.parent / "release.lock"), exclusive(root / "live.worker.lock", timeout=45), \
            exclusive(root / "weather.worker.lock", timeout=45):
        if destination.exists() or destination.is_relative_to(parent.resolve()) or destination.is_relative_to(course.resolve()):
            raise ValueError("Choose a new independent Extended History snapshot directory")
        verify(parent)
        if inherit is not None:
            verify(inherit)
        course_state = check_release(course)
        stage = destination.parent / f".{destination.name}-{uuid4().hex}"
        stage.mkdir()
        try:
            status, published = selection_snapshot(root, stage)
            if inherit is not None:
                catalogue = [(entry["state"],entry["tasks"]) for entry in status if entry["phase"]=="CATALOG"]
                previous = load(inherit / "manifest.json")
                expected = [(entry["state"],entry["tasks"]) for entry in previous["queue_status"] if entry["phase"]=="CATALOG"]
                if catalogue != expected or any(state != "pending" for state,_ in catalogue):
                    raise ValueError("Unapproved CATALOG acquisition was detected")
            paths = [checkpoint(root, phase, identifier) for phase,identifier in sorted(published)]
            paths.extend(sorted(path.parent for path in (root / "partitions" / "LIVE").rglob("result.json")))
            if inherit is not None:
                paths.extend(sorted(path.parent for path in (root / "partitions" / "SUBHOUR").rglob("result.json")))
            partitions = [(path, verified_result(path)) for path in paths]
            if not partitions or any(result is None for _,result in partitions):
                raise ValueError("Completed queue checkpoints could not be verified")
            inputs = partitions
            minute_sensors = None
            if inherit is not None:
                inputs, minute_sensors = prepare_final_inputs(root, stage, inherit, partitions)
            weather, inventory = [], []
            for marker in sorted((root / "weather-parts").glob("*.json")):
                row = load(marker)
                if row.get("sha256") and sha256(marker.parent / row["file"]) != row["sha256"]:
                    raise ValueError(f"Weather checkpoint digest changed: {marker.name}")
                weather.append((marker.parent / row["file"], timestamp(row["start"]), timestamp(row["end"])))
                inventory.append(row)
            save(stage / "weather_inventory.json", inventory)
            shutil.copytree(parent / "catalog", stage / "catalog")
            shutil.copytree(parent / "course_v11", stage / "course_v11")
            for name in ("schema.json","catalog_summary.json","license_evidence.json","license_attribution.json"):
                if (parent / name).exists():
                    shutil.copyfile(parent / name, stage / name)
            for name in (("plan.json",) if inherit is not None else ("plan.json","early_archive_probe.json")):
                if (root / name).exists():
                    shutil.copyfile(root / name, stage / name)
            if (root / "runs").exists():
                shutil.copytree(root / "runs", stage / "runs")
            cutoff = utcnow().isoformat()
            write(stage / "views.sql", sql_views(cutoff).encode())
            request_counts = write_provenance(stage, root, raw, partitions, include_discovery=False)
            print(f"Materializing {len(inputs):,} acquisition checkpoints", flush=True)
            with duckdb.connect() as db:
                db.execute("SET TimeZone='UTC'; SET memory_limit='2GB'; SET threads=4")
                spill = (stage / ".duckdb-spill").as_posix()
                db.execute(f"SET temp_directory={literal(spill)}")
                materialize(db, stage, course, inputs, weather, parent=inherit or parent,
                            verified_minute_sensors=minute_sensors)
                install_views(db, stage, cutoff)
                metrics = release_metrics(db, course)
                metrics["parent_observation_mismatches"] = preserved_observations(db, parent)
                metrics["unlicensed_hour_count"] = db.execute(
                    f"SELECT count(*) FROM {TABLE} WHERE data_license IS NULL").fetchone()[0]
                if metrics["unlicensed_hour_count"]:
                    raise ValueError("Valid observed hours must carry verified source licenses")
                metrics["actual_coverage_by_year"] = coverage(db, stage, course)
                if inherit is not None:
                    from .final_history_checks import (verify_all_features, verify_api_observations,
                                                       verify_minute_provenance, verify_provenance,
                                                       verify_weather_provenance)

                    print(f"Verifying every lag, rolling field and source across {metrics['row_count']:,} rows", flush=True)
                    metrics["extended_m02_observation_mismatches"] = preserved_observations(db, inherit)
                    metrics["full_feature_verification"] = verify_all_features(db)
                    lineage = stage/"lineage_inventory"
                    lineage.mkdir()
                    inventories = [stage/"source_inventory.jsonl.gz"]
                    for label,ancestor in (("global_expansion",parent),("course_v11",course),("extended_m02",inherit)):
                        path = lineage/f"{label}.jsonl.gz"
                        shutil.copyfile(ancestor/"source_inventory.jsonl.gz",path)
                        inventories.append(path)
                    metrics["full_observation_provenance"] = verify_provenance(db,inventories)
                    metrics["api_receipt_validation"] = verify_api_observations(
                        db,raw,stage/"api_receipt_inventory.jsonl.gz",stage/"verified_api_receipt_rows.jsonl.gz")
                    profile = load(stage/"offhour_audit.json")
                    metrics["minute_provenance_validation"] = verify_minute_provenance(
                        db,stage/"minute_provenance.jsonl.gz",profile["approved"],profile["minimum_distinct_minutes"])
                    metrics["weather_provenance_validation"] = verify_weather_provenance(db)
                    metrics["inherited_minute_samples"] = export_inherited_minute_sources(db,stage,inherit,minute_sensors)
                    permitted = load(parent / "manifest.json")["stations"]
                    if metrics["stations"] != permitted:
                        raise ValueError("Final release changed the approved station scope")
                for name in ("country_coverage","forecast_availability","weather_collection_status"):
                    output_csv(db, f"SELECT * FROM {name} ORDER BY ALL", stage / f"{name}.csv")
            if (stage / ".duckdb-spill").exists():
                remove_temporary(stage / ".duckdb-spill", stage)
            plan = load(root / "plan.json")
            audit = checkpoint_audit(stage, partitions)
            manifest = dict(metrics, generated_utc=cutoff, planned_start_utc=plan["start_utc"],
                            planned_archive_cutoff_utc=plan["cutoff_utc"], storage_version="global-sparse-1",
                            scope="Extended History progress milestone with measured partial history",
                            queue_status=status, request_counts=request_counts, historical_checkpoint_audit=audit,
                            schema_version="1.1.0",
                            partition_count=sum(1 for _ in (stage / "table").rglob("*.parquet")),
                            processed_parquet_bytes=sum(p.stat().st_size for p in (stage / "table").rglob("*.parquet")),
                            added_station_hours=metrics["row_count"] - load(parent / "manifest.json")["row_count"],
                            benchmark_course_rows=course_state["rows"], parent=parent.name,
                            parent_checksums_sha256=sha256(parent / "SHA256SUMS"),
                            course_checksums_sha256=sha256(course / "SHA256SUMS"),
                            evaluation_splits_sha256=sha256(course / "splits.json"))
            write(stage / "CHANGELOG.md", CHANGELOG.encode())
            if inherit is not None:
                from .final_history_checks import draw_curve
                from .learning_curve import run

                training_hashes = "".join(f"{sha256(path)}  {path.relative_to(stage).as_posix()}\n"
                                          for path in sorted((stage/"table").rglob("*.parquet"))).encode()
                manifest.update(scope="final course handoff for measured priority-station history",
                                inherit=inherit.name, inherit_checksums_sha256=sha256(inherit/"SHA256SUMS"),
                                training_partition_set_sha256=digest(training_hashes).hexdigest(),
                                station_scope="465 observed stations; CATALOG acquisition deferred")
                report = run(stage,course,stage/"learning_curve.json",snapshot_name=destination.name,
                             training_digest=manifest["training_partition_set_sha256"])
                draw_curve(report,stage/"learning_curve.png")
                shutil.copyfile(test_report,stage/"test_report.txt")
                write(stage / "CHANGELOG.md", (CHANGELOG + FINAL_CHANGELOG).encode())
            save(stage / "manifest.json", manifest)
            files = sorted(p for p in stage.rglob("*") if p.is_file())
            write(stage / "SHA256SUMS", "".join(f"{sha256(p)}  {p.relative_to(stage).as_posix()}\n" for p in files).encode())
            manifest["verification"] = verify(stage)
            if (sha256(course / "SHA256SUMS") != manifest["course_checksums_sha256"]
                    or sha256(parent / "SHA256SUMS") != manifest["parent_checksums_sha256"]):
                raise ValueError("Immutable source checksums changed")
            if stage.resolve().parent != destination.parent:
                raise ValueError("Invalid Extended History staging directory")
            stage.rename(destination)
        finally:
            if stage.exists():
                remove_temporary(stage, destination.parent)
    return manifest


def prepare_final_inputs(root,stage,inherit,partitions):
    inherited = set()
    off_hour_by_location = Counter()
    with gzip.open(inherit/"queue.jsonl.gz","rt",encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["state"] in {"done","no_data"}:
                inherited.add((row["phase"],str(row["id"])))
            stats = json.loads(row["summary"]) if row.get("summary") else {}
            count = stats.get("audit", {}).get("off_utc_hour", 0)
            if count:
                off_hour_by_location[str(row["location_id"])] += count
    for name in ("offhour_raw_samples.json","offhour_api_samples.jsonl.gz","offhour_api_requests.jsonl.gz"):
        shutil.copyfile(root/name,stage/name)
    source_exclusions = root/"offhour_source_exclusions.json"
    if source_exclusions.is_file():
        shutil.copyfile(source_exclusions,stage/source_exclusions.name)
    profile = load(root/"offhour_audit.json")
    profile["inherited_checkpoint_off_hour_counts"] = dict(total=sum(off_hour_by_location.values()),
                                                            by_location=dict(off_hour_by_location))
    save(stage/"offhour_audit.json",profile)
    minute_sensors = {}
    for site in profile.get("documented_subhour_sensors",profile["approved"]).values():
        for sensor,pollutant in site.items():
            minute_sensors.setdefault(pollutant,[]).append(int(sensor))
    selected = [(path,result) for path,result in partitions if (path.parent.name,path.name) not in inherited]
    with gzip.open(stage/"minute_provenance.jsonl.gz","wt",encoding="utf-8") as out:
        for path,result in selected:
            if path.parent.name == "SUBHOUR":
                source = path/"minute_provenance.json"
                if sha256(source) != result["minute_provenance_sha256"]:
                    raise ValueError(f"Minute provenance checkpoint digest changed: {path.name}")
                for row in load(source):
                    out.write(json.dumps(row,ensure_ascii=False)+"\n")
    return selected,minute_sensors


def export_inherited_minute_sources(db,stage,inherit,minute_sensors):
    table = f"read_parquet({literal((inherit/TABLE_GLOB).resolve().as_posix())},hive_partitioning=false)"
    checks = [f"""SELECT station_id,location_id,datetime_utc,'{p}' AS pollutant,{p}_sensor_id AS sensor_id,
                    {p}_source_key AS source_key FROM {table}
                 WHERE {p}_valid AND {p}_aq_source='openaq_s3' AND {p}_sensor_id IN {list(ids)}"""
              for p,ids in sorted(minute_sensors.items())]
    if not checks:
        raise ValueError("Final course handoff is missing the minute-source validation")
    query = " UNION ALL ".join(checks)
    output_csv(db,query + " ORDER BY station_id,datetime_utc,pollutant",stage/"inherited_minute_samples.csv")
    return db.execute(f"SELECT count(*) FROM ({query})").fetchone()[0]


CHANGELOG = """# GlobalAirBench Extended History

This is a separate progress milestone with measured hours and a resumable
historical queue. The manifest distinguishes the requested interval from
the earliest and latest valid measurements. The station-year and station
history CSVs enumerate actual measured years, hours by pollutant, and
weather joins. Count the observed years for the station you use.

The release inherits verified pollutant values from Global Expansion and
Course Release v1.1. Newly collected hours use period-specific sensor
selection, the deployment-distance check, source units and effective
location license dates. Historical native ERA5 enriches eligible observed
hours and carries its own model, grid and run. Missing weather remains null.

Course Release v1.1 remains the frozen evaluation source. Run the
learning-curve command with this release for training history and the
original Course Release v1.1 for validation and test. Prediction pairs stay
within their original half-open split. Training ranges end before 2026 and
are independent of test outcomes.
"""

FINAL_CHANGELOG = """
## Final course handoff

This snapshot preserves every valid pollutant value from Extended History
Milestone 02, Global Expansion and Course Release v1.1. The queue and
station-year coverage report show completed ranges and remaining work.
The CATALOG phase remains pending.

Five source locations have validated minute streams. New recovered hours
are same-sensor UTC interval means with at least 45 distinct valid minutes.
The raw examples, API comparisons and minute-object provenance are bundled.
For the Almería PM sensors, the source audit identifies 12 flagged minutes
that are null in OpenAQ v3 and carry a repeated placeholder in S3. The
pipeline excludes those minutes before computing completeness and means.
The inherited-source audit lists prior accepted exact-hour samples from
these minute streams, with their frozen values preserved.

All lag and rolling fields were independently recomputed at every retained
station-hour. The learning curve holds the Course v1.1 evaluation pairs
fixed and reports station macro MAE, horizon RMSE and paired persistence
skill with UTC time-block confidence intervals.
"""
