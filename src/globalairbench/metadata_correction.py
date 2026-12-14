"""Publish a metadata-only revision of a verified GlobalAirBench milestone."""
from datetime import timedelta
import json
from pathlib import Path
import shutil
from uuid import uuid4
from zoneinfo import ZoneInfo

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from .geography import add_geography_identity
from .global_release import install_views, literal, remove_temporary, sql_views, verify
from .http import utcnow
from .openaq import API, timestamp
from .release import check_release, sha256
from .stations import POLLUTANTS
from .storage import exclusive, load, save, write


def supported_license(row, frozen, refreshed, registry, frozen_registry, hour):
    location_id = row["location_id"]
    if (frozen["id"] != location_id or refreshed["id"] != location_id or
            frozen["timezone"] != row["timezone"] or refreshed["timezone"] != row["timezone"] or
            refreshed["source"]["url"] != f"{API}locations/{location_id}" or refreshed["source"]["http_status"] != 200):
        raise ValueError(f"Location evidence disagrees at {location_id}")
    period_start = hour - timedelta(hours=1)
    zone = ZoneInfo(row["timezone"])
    first = period_start.astimezone(zone).date().isoformat()
    last = (hour - timedelta(microseconds=1)).astimezone(zone).date().isoformat()

    def overlapping(location):
        return [item for item in location["licenses"]
                if (not item["dateFrom"] or item["dateFrom"] <= last)
                and (not item["dateTo"] or item["dateTo"] >= first)]

    active = overlapping(frozen)
    if len(active) != 1 or active != overlapping(refreshed):
        raise ValueError(f"Concordant single location license unavailable at {location_id}")
    entry = active[0]
    if not entry["dateFrom"] or entry["dateFrom"] > first or (entry["dateTo"] and entry["dateTo"] < last):
        raise ValueError(f"License does not cover the whole measurement interval at {location_id}")
    license_id = entry["id"]
    terms = registry[license_id]
    same_terms = {key: value for key, value in terms.items() if key != "source"} == frozen_registry[license_id]
    if (not same_terms or terms["name"] != entry["name"] or terms["source"]["url"] != f"{API}licenses/{license_id}"
            or terms["source"]["http_status"] != 200 or terms["redistributionAllowed"] is not True
            or terms["modificationAllowed"] is not True or not terms["sourceUrl"]):
        raise ValueError(f"Redistribution terms could not be verified at {location_id}")
    attribution = entry.get("attribution") or {}
    if terms["attributionRequired"] and not (attribution.get("name") or attribution.get("url")):
        raise ValueError(f"Required source attribution missing at {location_id}")
    old_sensors = {(item["id"], item["parameter"]["name"]) for item in frozen["sensors"]}
    new_sensors = {(item["id"], item["parameter"]) for item in refreshed["sensors"]}
    selected = []
    for pollutant in POLLUTANTS:
        if row[f"{pollutant}_valid"]:
            sensor = row[f"{pollutant}_sensor_id"]
            if row[f"{pollutant}_aq_source"] != "openaq_v3" or (sensor, pollutant) not in old_sensors & new_sensors:
                raise ValueError(f"OpenAQ observation provenance disagrees at {location_id}")
            selected.append({"pollutant": pollutant, "sensor_id": sensor})
    if not selected:
        raise ValueError(f"No eligible measurement at {location_id}")
    return dict(location_id=location_id, station_id=row["station_id"], datetime_utc=hour.isoformat(),
                period_start_utc=period_start.isoformat(), local_first_day=first, local_last_day=last,
                timezone=row["timezone"], license_id=license_id, data_license=entry["name"],
                license_start_date=entry["dateFrom"], license_end_date=entry["dateTo"],
                attribution=attribution, attribution_required=terms["attributionRequired"],
                license_url=terms["sourceUrl"], location_evidence=refreshed["source"],
                terms_evidence=terms["source"], sensors=selected)


def repair_release(source, destination, baseline, evidence_path):
    source, destination = source.resolve(), destination.resolve()
    if destination.is_relative_to(source) or destination.exists():
        raise ValueError("Choose a new destination separate from the frozen source")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = destination.parent / f".{destination.name}-{uuid4().hex}"
    with exclusive(destination.parent / "release.lock"):
        if destination.exists():
            raise FileExistsError(destination)
        verify(source)
        course = check_release(baseline)
        original_checksums = sha256(source / "SHA256SUMS")
        baseline_checksums = sha256(baseline / "SHA256SUMS")
        evidence = load(evidence_path)
        hour = timestamp(evidence["hour_end_utc"])
        locations = {row["id"]: row for row in evidence["locations"]}
        registry = {row["id"]: row for row in evidence["licenses"]}
        frozen_registry = {row["id"]: row for row in load(source / "catalog" / "licenses.json")["records"]}
        catalog = pq.read_table(source / "catalog" / "locations.parquet", columns=["location_id", "raw_location_json"])
        frozen = {row["location_id"]: json.loads(row["raw_location_json"]) for row in catalog.to_pylist()
                  if row["location_id"] in locations}
        partition = Path(f"table/year={hour:%Y}/month={hour:%m}/hourly.parquet")
        original = pq.ParquetFile(source / partition).read()
        licenses = original["data_license"].to_pylist()
        reviewed = {}
        for idx, (location_id, at) in enumerate(zip(original["location_id"].to_pylist(), original["datetime_utc"].to_pylist())):
            if location_id not in locations or at != hour:
                continue
            if licenses[idx] is not None or location_id in reviewed:
                raise ValueError(f"Expected one unresolved license at {location_id}")
            row = {column: original[column][idx].as_py() for column in original.column_names}
            result = supported_license(row, frozen[location_id], locations[location_id], registry, frozen_registry, hour)
            licenses[idx] = result["data_license"]
            reviewed[location_id] = result
        if reviewed.keys() != locations.keys():
            raise ValueError("Reviewed locations and frozen observation keys differ")
        try:
            shutil.copytree(source, stage)
            index = original.schema.get_field_index("data_license")
            license_field = original.schema.field(index)
            revised = original.set_column(index, license_field, pa.array(licenses, type=license_field.type))
            pq.write_table(revised, stage / partition, compression="zstd", row_group_size=32768)
            rebuilt = pq.ParquetFile(stage / partition).read()
            if not revised.equals(rebuilt) or not original.drop(["data_license"]).equals(rebuilt.drop(["data_license"])):
                raise ValueError("An unreviewed field changed in the corrected partition")
            unchanged = [path for path in (source / "table").rglob("*.parquet") if path.relative_to(source) != partition]
            if any(sha256(path) != sha256(stage / path.relative_to(source)) for path in unchanged):
                raise ValueError("Another hourly partition was altered")

            geo_path = stage / "catalog" / "geography.parquet"
            countries = load(stage / "catalog" / "countries.json")["records"]
            geographies = add_geography_identity(pq.read_table(geo_path), countries)
            pq.write_table(geographies, geo_path, compression="zstd")
            by_location = {r["location_id"]: r for r in geographies.to_pylist()}
            points = load(stage / "observed_stations.geojson")
            for point in points["features"]:
                props = point["properties"]
                geo = by_location[props["location_id"]]
                props.update({key: geo[key] for key in ("reported_country", "geography_id", "geography_name", "geography_type")})
            save(stage / "observed_stations.geojson", points)
            save(stage / "license_evidence.json", evidence)
            save(stage / "license_attribution.json", list(reviewed.values()))

            manifest = load(source / "manifest.json")
            cutoff = manifest["generated_utc"]
            with duckdb.connect() as db:
                install_views(db, stage, cutoff)
                for view in ("country_coverage", "world_station_map"):
                    output = literal((stage / f"{view}.csv").as_posix())
                    db.execute(f"COPY (SELECT * FROM {view} ORDER BY ALL) TO {output} (HEADER, FORMAT CSV)")
                output = literal((stage / "observed_geography_audit.csv").as_posix())
                db.execute(f"""COPY (
                    SELECT s.station_id,s.latitude,s.longitude,g.* FROM station_observation_coverage s
                    JOIN station_geography g USING(location_id) ORDER BY s.station_id
                    ) TO {output} (HEADER, FORMAT CSV)""")
                null_licenses = db.execute("SELECT count(*) FROM global_air_quality_hourly WHERE data_license IS NULL").fetchone()[0]
                if null_licenses:
                    raise ValueError("The corrected milestone still has unverified observation licenses")
            attribution_view = """
CREATE OR REPLACE VIEW reviewed_license_attribution AS
SELECT * REPLACE (datetime_utc::TIMESTAMPTZ AS datetime_utc, period_start_utc::TIMESTAMPTZ AS period_start_utc)
FROM read_json_auto('license_attribution.json');
"""
            write(stage / "views.sql", (sql_views(cutoff) + attribution_view).encode())
            counts = load(stage / "course_v11" / "station_eligibility.json")["counts"]
            manifest.update(acquisition_scope="geographic coverage milestone; partial OpenAQ history",
                            processed_parquet_bytes=sum(p.stat().st_size for p in (stage / "table").rglob("*.parquet")),
                            metadata_revision=dict(parent=source.name, parent_checksums_sha256=original_checksums,
                                                   revised_utc=utcnow().isoformat(), corrected_data_license_rows=len(reviewed),
                                                   null_data_license_rows=null_licenses, changed_observation_values=0,
                                                   byte_identical_partitions=len(unchanged), compared_columns=len(original.schema)-1,
                                                   corrected_partition=partition.as_posix()),
                            cohorts=dict(catalog_locations=manifest["catalog"]["locations"],
                                         catalog_eligible_metadata=manifest["catalog"]["eligible_locations"],
                                         observed_stations=manifest["stations"], course_ml_stations=counts["dataset_station"],
                                         course_historical_label_candidates=counts["historical_label_candidate"],
                                         course_live_smoke_passed=counts["live_forecast_smoke_passed"],
                                         snapshot_fresh_pm25_candidates=manifest["freshness"]["FRESH"]))
            save(stage / "manifest.json", manifest)
            readme = (stage / "README.md").read_text(encoding="utf-8")
            write(stage / "README.md", (readme + REVISION_README).encode())
            files = sorted(p for p in stage.rglob("*") if p.is_file() and p != stage / "SHA256SUMS")
            write(stage / "SHA256SUMS", "".join(f"{sha256(p)}  {p.relative_to(stage).as_posix()}\n" for p in files).encode())
            verified = verify(stage)
            if sha256(source / "SHA256SUMS") != original_checksums or sha256(baseline / "SHA256SUMS") != baseline_checksums:
                raise ValueError("A source checksum list changed during correction")
            if stage.resolve().parent != destination.parent:
                raise ValueError("Invalid metadata staging directory")
            stage.rename(destination)
        finally:
            if stage.exists():
                remove_temporary(stage, destination.parent)
    return dict(verified, baseline_rows=course["rows"], corrected_license_rows=len(reviewed),
                all_other_hourly_columns_unchanged=True, checksums_sha256=sha256(destination / "SHA256SUMS"))


REVISION_README = """
## Metadata revision

The geographic coverage milestone represents acquired subsets of OpenAQ
history. Course Release v1.1 serves ML and its frozen benchmark split. This
Global Expansion snapshot serves geographic EDA and visualization. The Rolling
Dataset serves live forecasting and time recommendation. The catalog,
observed-station coverage, course benchmark eligibility and snapshot freshness
are separate cohorts. Freshness here is measured at the original freeze.

The five verified observation licenses are documented in license_attribution.json
and the reviewed_license_attribution view. Attribution placeholders follow
OpenAQ's published metadata. The visualization identifier territory:dhekelia
names the Dhekelia Sovereign Base Area. The original OpenAQ code -99 remains
in the catalog and geography audit as a source code.
"""
