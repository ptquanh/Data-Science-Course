"""Assemble the local V1.2 dataset from the verified V1.0 and V1.1 releases."""

from contextlib import closing
from datetime import date
from io import BytesIO
import json
import sqlite3
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from release_v1 import FKS, PK, sqlite_type
from sources import ADS_DATASET
from v1_common import FC_KEYS, ROOT, json_file, sha256

RELEASE = ROOT / "releases" / "v1.2"
V10 = ROOT / "releases" / "v1.0"
V11 = ROOT / "HCMC_AirBench_Review_V1_1.zip"
V11_SHA = "010e19543d523b56e2a76a225794d24506b06aedbd16c4e21331c3b10a5a3eb1"
V10_REVIEW = ROOT / "HCMC_AirBench_Review_V1.zip"
V10_REVIEW_SHA = "e7770e119ba8f05a875523098016d729ea2becfcb381df74f231ce19dd5d19f1"
V11_PREFIX = "review_v1_1_cams/"
WORK = ROOT / "data" / "v12_work"
PAIR = ["station_id", "init_time_utc", "valid_time_utc", "lead_time_hours", "variable"]
T, I, L = "valid_time_utc", "init_time_utc", "lead_time_hours"
ARTIFACT = "https://ads.atmosphere.copernicus.eu/datasets/" + ADS_DATASET
SCHEMAS = {**PK, "paired_model_comparison": PAIR, "grid_matches": ["station_id", "forecast_source"]}
RELATIONS = {**FKS, "grid_matches": {"station_id": ("stations", "station_id")},
             "paired_model_comparison": {
                 "station_id": ("stations", "station_id"),
                 "noaa_source_id": ("source_manifest", "source_id"),
                 "cams_source_id": ("source_manifest", "source_id"),
                 "observation_source_id": ("source_manifest", "source_id"),
             }}


def write_csv(frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    stage = path.with_suffix(".csv.partial")
    frame.to_csv(stage, index=False, date_format="%Y-%m-%dT%H:%M:%SZ", float_format="%.17g")
    stage.replace(path)


def read_csv(path, **kwargs):
    return pd.read_csv(path, float_precision="round_trip", low_memory=False,
                       keep_default_na=False, na_values=[""], **kwargs)


def v11_csv(archive, entry):
    return read_csv(BytesIO(archive.read(V11_PREFIX + entry)))


def inputs():
    assert sha256(V10_REVIEW) == V10_REVIEW_SHA and sha256(V11) == V11_SHA
    manifest_path = V10 / "release_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for name, digest in manifest["file_sha256"].items():
        assert sha256(V10 / name) == digest, name
    return {"v1.0": manifest["file_sha256"], "v1.0_manifest": sha256(manifest_path),
            "v1.0_review": V10_REVIEW_SHA, "v1.1_review": V11_SHA}


def cams_artifacts(manifest, columns):
    dates = pd.to_datetime(manifest.downloaded_at_utc, utc=True, format="mixed")
    result = pd.DataFrame(dict(
        source_id="cams-" + manifest.request_id, source="CAMS", licence="Copernicus licence (see ADS)",
        url=ARTIFACT, path=manifest.file, sha256=manifest.sha256, bytes=manifest.file_bytes,
        mode="ads_grib_subset", key=manifest.request_id, start=manifest.start,
        end_exclusive=manifest.stop.map(lambda value: (date.fromisoformat(value)
                                                       + pd.Timedelta(days=1)).isoformat()),
        collected_at_utc=dates,
    )).reindex(columns=columns)
    assert manifest.status.eq("verified").all()
    assert len(result) == 7 and result.source_id.is_unique
    return result


def unify(tables, raw, registry):
    old = tables["air_forecasts"].copy()
    lookup = tables["source_manifest"].set_index("source_id")
    known = lookup.loc[old.source_id].reset_index(drop=True)
    assert old.forecast_source.eq("NOAA").all() and known.bytes.gt(0).all()
    lineage = ["message_sha256", "message_byte_start", "message_byte_size",
               "message_offset_reference", "native_units", "grid_resolution_deg"]
    old["message_sha256"] = known.sha256
    old["message_byte_start"] = known.byte_start
    old["message_byte_size"] = known.bytes
    old["message_offset_reference"] = "upstream_noaa_grib_object"
    old["native_units"] = "kg m**-3"
    old["grid_resolution_deg"] = 0.25
    for col in [I, T]:
        raw[col] = pd.to_datetime(raw[col], utc=True).astype(old[col].dtype)
    raw["variable"] = "pm25"
    raw[L] = raw[L].astype(old[L].dtype)
    raw["cams_source_id"] = raw.cams_source_file.map(registry.set_index("path").source_id)
    assert raw.cams_source_id.notna().all() and raw.cams_available_at_utc.isna().all()
    assert raw.cams_message_offset.ge(0).all() and raw.cams_message_size.gt(0).all()
    artifact_size = raw.cams_source_id.map(registry.set_index("source_id").bytes)
    assert raw.cams_message_offset.add(raw.cams_message_size).le(artifact_size).all()
    upper = old[I].dt.hour.isin([0, 12])
    aligned = old.loc[upper].merge(raw, on=PAIR, how="left", suffixes=("", "_v11"), validate="one_to_one")
    assert len(raw) == len(aligned) == 35650 and aligned.cams_source_id.notna().all()
    assert aligned.source_id.eq(aligned.source_id_v11).all()
    np.testing.assert_allclose(aligned.pm25_forecast, aligned.pm25_forecast_v11, rtol=1e-9)
    observed = tables["forecast_verification"]
    noaa_verify = observed.merge(old[FC_KEYS + lineage], on=FC_KEYS, validate="one_to_one")
    pd.testing.assert_frame_equal(noaa_verify[observed.columns], observed, check_exact=True)
    context = [column for column in observed if column not in old and column != "forecast_error"]
    aligned = aligned.merge(observed[PAIR + context], on=PAIR, validate="one_to_one", suffixes=("_v11", ""))
    assert aligned.pm25_observed.isna().equals(aligned.pm25_observed_v11.isna())
    np.testing.assert_allclose(aligned.pm25_observed, aligned.pm25_observed_v11, rtol=1e-9, equal_nan=True)
    assert aligned.paired_label.equals(aligned.label_present)
    assert aligned.observation_source_id.fillna("").equals(aligned.observation_source_id_v11.fillna(""))
    cams = aligned[PAIR].assign(
        forecast_source="CAMS", model_version="CAMS Global operational (message-level cycle unverified)",
        available_at_utc=pd.Series(pd.NaT, index=aligned.index, dtype=old.available_at_utc.dtype),
        units="µg/m³", pm25_forecast=aligned.cams_pm25_ug_m3, pm25_bilinear=np.nan,
        grid_latitude=aligned.cams_grid_latitude, grid_longitude=aligned.cams_grid_longitude,
        grid_distance_km=aligned.distance_km, grid_method="nearest_cell_0.4deg",
        forecast_quality_flag="verified_grib", source_id=aligned.cams_source_id,
        collected_at_utc=aligned.cams_source_id.map(registry.set_index("source_id").collected_at_utc)
        .astype(old.collected_at_utc.dtype),
        message_sha256=aligned.cams_message_sha256, message_byte_start=aligned.cams_message_offset,
        message_byte_size=aligned.cams_message_size, message_offset_reference="downloaded_ads_subset",
        native_units=aligned.native_units, grid_resolution_deg=0.4,
    ).reindex(columns=old.columns)
    cams_verify = pd.concat([cams, aligned[context]], axis=1)
    cams_verify["forecast_error"] = cams.pm25_forecast - aligned.pm25_observed
    forecasts = pd.concat([old, cams], ignore_index=True)
    verification = pd.concat([noaa_verify, cams_verify], ignore_index=True)
    assert len(noaa_verify) == len(old) == 71300
    np.testing.assert_array_equal(old.pm25_forecast.to_numpy(), tables["air_forecasts"].pm25_forecast.to_numpy())
    assert noaa_verify.label_present.sum() == 56400 and cams_verify.label_present.sum() == 28085
    assert forecasts.available_at_utc.isna().all()
    assert (forecasts[I] + pd.to_timedelta(forecasts[L], unit="h")).eq(forecasts[T]).all()
    assert forecasts.message_sha256.str.fullmatch(r"[0-9a-f]{64}").all()
    cam_cells = [I, L, "grid_latitude", "grid_longitude"]
    assert cams.groupby(cam_cells).pm25_forecast.nunique().eq(1).all()

    paired = aligned[PAIR + ["pm25_observed", "observation_quality_flag", "observation_source_id", "paired_label"]].copy()
    for name, frame in (("noaa", aligned), ("cams", cams)):
        for column in ("source_id", "pm25_forecast", "grid_latitude", "grid_longitude",
                       "grid_distance_km", "message_sha256", "message_byte_start", "message_byte_size"):
            paired[name + "_" + column] = frame[column]
        paired[name + "_error"] = frame.pm25_forecast - paired.pm25_observed
    map_cols = ["station_id", "forecast_source", "grid_latitude", "grid_longitude", "grid_distance_km",
                "grid_resolution_deg", "grid_method"]
    grid = forecasts[map_cols].drop_duplicates().reset_index(drop=True)
    assert len(grid) == 14 and grid.station_id.nunique() == 7
    cells = {name: len(group[["grid_latitude", "grid_longitude"]].drop_duplicates())
             for name, group in grid.groupby("forecast_source")}
    assert cells == {"CAMS": 1, "NOAA": 2}, cells
    for column in ("message_byte_start", "message_byte_size"):
        for frame in (forecasts, verification):
            frame[column] = frame[column].astype("Int64")
        for name in ("noaa", "cams"):
            key = name + "_" + column
            paired[key] = paired[key].astype("Int64")
    return forecasts, verification, paired, grid


def quality(previous, verification):
    cams = verification.loc[verification.forecast_source.eq("CAMS")].copy()
    cams["month"] = cams[T].dt.strftime("%Y-%m")
    cams["label_reported"] = ~cams.observation_quality_flag.eq("hour_absent")
    cams["label_invalid"] = cams.observation_quality_flag.isin(["invalid_range", "conflicting_duplicates"])
    cams["label_flagged"] = cams.observation_quality_flag.str.startswith("review_", na=False)
    groups = ["station_id", "variable", "month", L]
    by = cams.groupby(groups, as_index=False).agg(expected_slots=("label_present", "size"),
                                                reported=("label_reported", "sum"), usable=("label_present", "sum"),
                                                invalid=("label_invalid", "sum"), flagged=("label_flagged", "sum"))
    by["source"] = "CAMS"
    by["coverage_kind"] = "verified_label_on_forecast"
    by["coverage"] = by.usable / by.expected_slots
    return pd.concat([previous, by.reindex(columns=previous.columns)], ignore_index=True)


def write_sqlite(tables, path):
    temporary = path.with_suffix(".sqlite.partial")
    if temporary.exists():
        temporary.unlink()
    with closing(sqlite3.connect(temporary)) as con, con:
        con.execute("PRAGMA foreign_keys=ON")
        for name, frame in tables.items():
            keys = SCHEMAS[name]
            fields = [f'"{column}" {sqlite_type(dtype)}' + (" NOT NULL" if column in keys else "")
                      for column, dtype in frame.dtypes.items()]
            fields.append(f"PRIMARY KEY ({', '.join(keys)})")
            for column, (target, field) in RELATIONS.get(name, {}).items():
                fields.append(f'FOREIGN KEY ("{column}") REFERENCES "{target}"("{field}")')
            if name == "forecast_verification":
                identity = ", ".join(FC_KEYS)
                fields.append(f"FOREIGN KEY ({identity}) REFERENCES air_forecasts({identity})")
            con.execute(f'CREATE TABLE "{name}" ({", ".join(fields)})')
            data = frame.copy()
            for col in data:
                if isinstance(data[col].dtype, pd.DatetimeTZDtype):
                    data[col] = data[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            data.to_sql(name, con, index=False, if_exists="append", chunksize=10000)
        con.execute("CREATE INDEX verify_station_target ON forecast_verification(station_id, valid_time_utc, forecast_source)")
        con.execute("CREATE INDEX pair_station_target ON paired_model_comparison(station_id, valid_time_utc, lead_time_hours)")
        assert con.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not con.execute("PRAGMA foreign_key_check").fetchall()
        for name, frame in tables.items():
            assert con.execute(f"SELECT COUNT(*) FROM {name}").fetchone() == (len(frame),)
        assert con.execute("SELECT COUNT(*) FROM forecast_verification WHERE available_at_utc IS NOT NULL"
                           ).fetchone() == (0,)
        assert con.execute("SELECT COUNT(*) FROM paired_model_comparison WHERE paired_label=1").fetchone() == (28085,)
        for name in ("noaa", "cams"):
            sql = f"""SELECT COUNT(*) FROM paired_model_comparison AS p
                      JOIN forecast_verification v USING(station_id, init_time_utc, valid_time_utc, lead_time_hours, variable)
                      WHERE v.forecast_source=? AND p.{name}_pm25_forecast=v.pm25_forecast
                        AND p.{name}_source_id=v.source_id AND p.{name}_message_sha256=v.message_sha256
                        AND p.pm25_observed IS v.pm25_observed"""
            assert con.execute(sql, (name.upper(),)).fetchone() == (35650,)
        con.execute("PRAGMA user_version=120")
    temporary.replace(path)


def evidence(tables):
    v, p, g = (tables[name] for name in ("forecast_verification", "paired_model_comparison", "grid_matches"))
    counts = {}
    for name, frame in v.groupby("forecast_source"):
        counts[name] = {"forecast_rows": len(frame), "label_rows": int(frame.label_present.sum()),
                        "missing_labels": int(frame.pm25_observed.isna().sum()),
                        "unique_labeled_station_hours": len(frame.loc[frame.label_present, ["station_id", T]].drop_duplicates()),
                        "original_availability_known": int(frame.available_at_utc.notna().sum()),
                        "archive_collected_at_known": int(frame.collected_at_utc.notna().sum())}
    labels = v.loc[v.label_present, ["station_id", T, "pm25_observed"]]
    assert labels.groupby(["station_id", T]).pm25_observed.nunique().eq(1).all()
    return dict(forecasts=counts, total_forecasts=len(v), matched_long_rows=len(labels),
                unique_labeled_station_hours=len(labels[["station_id", T]].drop_duplicates()),
                paired_rows=len(p), paired_label_rows=int(p.paired_label.sum()),
                paired_missing_labels=int((~p.paired_label).sum()),
                distinct_labeled_paired_station_hours=len(p.loc[p.paired_label, ["station_id", T]].drop_duplicates()),
                grid_cells={k: f[["grid_latitude", "grid_longitude"]].drop_duplicates().values.tolist()
                            for k, f in g.groupby("forecast_source")})


def main():
    fingerprints = inputs()
    with ZipFile(V11) as archive:
        raw = v11_csv(archive, "evidence/cams_noaa_verification.csv")
        manifest = v11_csv(archive, "evidence/cams_source_manifest.csv")
    order = ["stations", "source_manifest", *(name for name in PK if name not in ("stations", "source_manifest"))]
    tables = {name: pd.read_parquet(V10 / "parquet" / f"{name}.parquet") for name in order}
    registry = cams_artifacts(manifest, tables["source_manifest"].columns)
    new = unify(tables, raw, registry)
    for name, frame in zip(("air_forecasts", "forecast_verification", "paired_model_comparison", "grid_matches"), new):
        tables[name] = frame
    tables["source_manifest"] = pd.concat([tables["source_manifest"], registry], ignore_index=True)
    for name in ("bytes", "byte_start", "byte_end"):
        tables["source_manifest"][name] = tables["source_manifest"][name].astype("Int64")
    tables["quality_report"] = quality(tables["quality_report"], tables["forecast_verification"])
    hashes, schema = {}, {}
    for name, frame in tables.items():
        for column in frame:
            if frame[column].dtype == object:
                frame[column] = frame[column].astype("str")
        keys = SCHEMAS[name]
        assert not frame[keys].isna().any().any() and not frame.duplicated(keys).any(), name
        csv = RELEASE / "csv" / f"{name}.csv"
        parquet = RELEASE / "parquet" / f"{name}.parquet"
        write_csv(frame, csv)
        parquet.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(parquet, index=False, compression="zstd")
        pd.testing.assert_frame_equal(frame, pd.read_parquet(parquet), check_exact=True)
        back = read_csv(csv)
        assert list(back) == list(frame) and len(back) == len(frame)
        for column, series in frame.items():
            assert np.array_equal(series.isna(), back[column].isna()), (name, column)
            if isinstance(series.dtype, pd.DatetimeTZDtype):
                assert series.eq(pd.to_datetime(back[column], utc=True)).where(series.notna(), True).all()
            elif pd.api.types.is_numeric_dtype(series.dtype):
                mask = series.notna()
                np.testing.assert_array_equal(series.loc[mask].to_numpy(), back.loc[mask, column].to_numpy())
            else:
                # CSV type inference can treat identifier-like strings as numbers.
                vals = read_csv(csv, usecols=[column], dtype={column: "str"})[column] if not pd.api.types.is_string_dtype(back[column]) and series.notna().any() else back[column]
                assert series.eq(vals).where(series.notna(), True).all(), (name, column)
        schema[name] = dict(rows=len(frame), primary_key=keys, foreign_keys=RELATIONS.get(name, {}),
                            fields=[dict(name=field.name, dtype=str(field.type), nulls=int(frame[field.name].isna().sum()))
                                    for field in pq.read_schema(parquet)])
        for file in (csv, parquet):
            hashes[file.relative_to(RELEASE).as_posix()] = sha256(file)
        print(f"{name}: {len(frame):,}", flush=True)
    database = RELEASE / "hcmc_airbench_v1_2.sqlite"
    write_sqlite(tables, database)
    json_file(RELEASE / "schema.json", schema)
    json_file(RELEASE / "dataset_audit.json", evidence(tables))
    for file in (database, RELEASE / "schema.json", RELEASE / "dataset_audit.json"):
        hashes[file.name] = sha256(file)
    json_file(RELEASE / "release_manifest.json", dict(version="v1.2", inputs=fingerprints, file_sha256=hashes,
              rows={name: len(frame) for name, frame in tables.items()},
              checks=["primary keys", "source coverage", "CSV values/nulls", "Parquet values/dtypes",
                      "SQLite integrity and foreign keys", "long-to-wide SQL joins"]))
    print(evidence(tables), flush=True)


if __name__ == "__main__":
    main()
