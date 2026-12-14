"""Publish verified Extended History geographic and temporal milestones."""
from collections import Counter
import csv
import gzip
import json
import shutil
from uuid import uuid4

import duckdb

from .global_collection import checkpoint, verified_result
from .global_release import (TABLE, install_views, literal, materialize, preserved_observations,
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


def freeze_extended(root, raw, course, parent, destination):
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with exclusive(destination.parent / "release.lock"), exclusive(root / "live.worker.lock", timeout=45):
        if destination.exists() or destination.is_relative_to(parent.resolve()) or destination.is_relative_to(course.resolve()):
            raise ValueError("Choose a new independent Extended History snapshot directory")
        verify(parent)
        course_state = check_release(course)
        stage = destination.parent / f".{destination.name}-{uuid4().hex}"
        stage.mkdir()
        try:
            status, published = selection_snapshot(root, stage)
            paths = [checkpoint(root, phase, identifier) for phase,identifier in sorted(published)]
            paths.extend(sorted(path.parent for path in (root / "partitions" / "LIVE").rglob("result.json")))
            partitions = [(path, verified_result(path)) for path in paths]
            if not partitions or any(result is None for _,result in partitions):
                raise ValueError("Completed queue checkpoints could not be verified")
            weather, inventory = [], []
            for marker in sorted((root / "weather-parts").glob("*.json")):
                row = load(marker)
                weather.append((marker.parent / row["file"], timestamp(row["start"]), timestamp(row["end"])))
                inventory.append(row)
            save(stage / "weather_inventory.json", inventory)
            shutil.copytree(parent / "catalog", stage / "catalog")
            shutil.copytree(parent / "course_v11", stage / "course_v11")
            for name in ("schema.json","catalog_summary.json","license_evidence.json","license_attribution.json"):
                if (parent / name).exists():
                    shutil.copyfile(parent / name, stage / name)
            for name in ("plan.json","early_archive_probe.json"):
                if (root / name).exists():
                    shutil.copyfile(root / name, stage / name)
            if (root / "runs").exists():
                shutil.copytree(root / "runs", stage / "runs")
            cutoff = utcnow().isoformat()
            write(stage / "views.sql", sql_views(cutoff).encode())
            with duckdb.connect() as db:
                db.execute("SET TimeZone='UTC'; SET memory_limit='2GB'; SET threads=4")
                spill = (stage / ".duckdb-spill").as_posix()
                db.execute(f"SET temp_directory={literal(spill)}")
                materialize(db, stage, course, partitions, weather, parent=parent)
                install_views(db, stage, cutoff)
                metrics = release_metrics(db, course)
                metrics["parent_observation_mismatches"] = preserved_observations(db, parent)
                metrics["unlicensed_hour_count"] = db.execute(
                    f"SELECT count(*) FROM {TABLE} WHERE data_license IS NULL").fetchone()[0]
                if metrics["unlicensed_hour_count"]:
                    raise ValueError("Valid observed hours must carry verified source licenses")
                metrics["actual_coverage_by_year"] = coverage(db, stage, course)
                for name in ("country_coverage","forecast_availability","weather_collection_status"):
                    output_csv(db, f"SELECT * FROM {name} ORDER BY ALL", stage / f"{name}.csv")
            if (stage / ".duckdb-spill").exists():
                remove_temporary(stage / ".duckdb-spill", stage)
            plan = load(root / "plan.json")
            request_counts = write_provenance(stage, root, raw, partitions, include_discovery=False)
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
            save(stage / "manifest.json", manifest)
            write(stage / "CHANGELOG.md", CHANGELOG.encode())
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
