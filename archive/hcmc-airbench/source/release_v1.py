"""Write and cross-check Scientific Dataset V1 as CSV, Parquet and SQLite."""

from contextlib import closing
import csv
import sqlite3
from time import perf_counter

import pandas as pd
import pyarrow.parquet as pq

from v1_common import (FC_KEYS, OBS_KEYS, RELEASE, SNAPSHOT, WORK, csv_file, json_file, load, sha256)

PK = {
    "stations": ["station_id"], "source_manifest": ["source_id"],
    "air_observations": OBS_KEYS, "weather_observations": OBS_KEYS,
    "air_forecasts": FC_KEYS, "forecast_verification": FC_KEYS,
    "quality_report": ["coverage_kind", "source", "station_id", "variable", "month", "lead_time_hours"],
    "benchmark_splits": ["design", "fold", "station_id", "valid_time_utc"],
}
FKS = {
    "air_observations": {"station_id": ("stations", "station_id"), "source_id": ("source_manifest", "source_id")},
    "weather_observations": {"station_id": ("stations", "station_id"), "source_id": ("source_manifest", "source_id")},
    "air_forecasts": {"station_id": ("stations", "station_id"), "source_id": ("source_manifest", "source_id")},
    "forecast_verification": {
        "station_id": ("stations", "station_id"), "source_id": ("source_manifest", "source_id"),
        "weather_station_id": ("stations", "station_id"), "weather_source_id": ("source_manifest", "source_id"),
        "observation_source_id": ("source_manifest", "source_id"),
    },
    "quality_report": {"station_id": ("stations", "station_id")},
    "benchmark_splits": {"station_id": ("stations", "station_id")},
}
INTEGER_COLUMNS = {"sensor_id", "bytes", "byte_start", "byte_end", "lead_time_hours"}


def data_tables():
    out = {}
    for name in PK:
        if name == "benchmark_splits":
            frame = load(name, WORK)
            for col in ("evaluation_start_utc", "training_end_exclusive_utc"):
                frame[col] = pd.to_datetime(frame[col], utc=True)
        else:
            frame = load(name)
        if name == "quality_report":
            frame["lead_time_hours"] = 0
            frame["coverage_kind"] = "source_slot_coverage"
            frame = pd.concat([frame, load("coverage_by_lead", WORK)], ignore_index=True)
        if name in ("air_forecasts", "forecast_verification", "source_manifest"):
            frame["collected_at_utc"] = pd.Series(pd.NaT, index=frame.index, dtype="datetime64[ns, UTC]")
        if name == "forecast_verification":
            frame["label_present"] = frame.pm25_observed.notna()
            frame["weather_at_target_only"] = True
        for col in INTEGER_COLUMNS & set(frame):
            frame[col] = frame[col].astype("Int64")
        cols = PK[name]
        assert not frame[cols].isna().any().any() and not frame.duplicated(cols).any(), name
        out[name] = frame
    return out


def sqlite_type(dtype):
    if pd.api.types.is_integer_dtype(dtype) or pd.api.types.is_bool_dtype(dtype):
        return "INTEGER"
    if pd.api.types.is_float_dtype(dtype):
        return "REAL"
    return "TEXT"


def write_sqlite(tables, path):
    temporary = path.with_suffix(".partial")
    if temporary.exists():
        temporary.unlink()
    with closing(sqlite3.connect(temporary)) as con, con:
        con.execute("PRAGMA foreign_keys=ON")
        for name, frame in tables.items():
            keys = PK[name]
            columns = [f'"{col}" {sqlite_type(frame[col].dtype)}' for col in frame]
            for i, col in enumerate(frame.columns):
                if col in keys:
                    columns[i] += " NOT NULL"
            columns.append("PRIMARY KEY (" + ", ".join(keys) + ")")
            columns.extend(f'FOREIGN KEY ("{col}") REFERENCES "{to}"("{target}")'
                           for col, (to, target) in FKS.get(name, {}).items())
            if name == "forecast_verification":
                columns.append(f"FOREIGN KEY ({', '.join(FC_KEYS)}) REFERENCES air_forecasts({', '.join(FC_KEYS)})")
            con.execute(f'CREATE TABLE "{name}" ({", ".join(columns)})')
            data = frame.copy()
            for col in data:
                if isinstance(data[col].dtype, pd.DatetimeTZDtype):
                    data[col] = data[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            data.to_sql(name, con, index=False, if_exists="append", chunksize=10000)
        con.execute("CREATE INDEX verify_target ON forecast_verification(station_id, valid_time_utc, lead_time_hours)")
        con.execute("CREATE INDEX verify_missing ON forecast_verification(label_present, station_id)")
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not con.execute("PRAGMA foreign_key_check").fetchall()
        for name, frame in tables.items():
            assert con.execute(f"SELECT count(*) FROM {name}").fetchone()[0] == len(frame)
        assert con.execute("SELECT count(*) FROM forecast_verification WHERE label_present=1").fetchone()[0] == 56400
        assert con.execute("SELECT count(*) FROM air_forecasts WHERE available_at_utc IS NOT NULL").fetchone()[0] == 0
        con.execute("PRAGMA user_version=100")
    temporary.replace(path)


def main():
    start = perf_counter()
    tables = data_tables()
    hashes, schema = {}, {}
    for name, frame in tables.items():
        csv_path = RELEASE / "csv" / f"{name}.csv"
        parquet_path = RELEASE / "parquet" / f"{name}.parquet"
        csv_file(frame, csv_path)
        parquet_path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(parquet_path, index=False, compression="zstd")
        loaded = pd.read_parquet(parquet_path)
        pd.testing.assert_frame_equal(frame, loaded)
        with csv_path.open(newline="", encoding="utf-8") as stream:
            reader = csv.reader(stream)
            assert next(reader) == list(frame)
            assert sum(1 for _ in reader) == len(frame)
        arrow = pq.read_schema(parquet_path)
        schema[name] = dict(rows=len(frame), primary_key=PK[name], foreign_keys=FKS.get(name, {}),
                            fields=[dict(name=field.name, dtype=str(field.type),
                                         nulls=int(frame[field.name].isna().sum())) for field in arrow])
        for file in (csv_path, parquet_path):
            hashes[file.relative_to(RELEASE).as_posix()] = sha256(file)
        print(name, frame.shape, flush=True)
    sql = RELEASE / "hcmc_airbench_v1.sqlite"
    write_sqlite(tables, sql)
    hashes[sql.name] = sha256(sql)
    json_file(RELEASE / "schema.json", schema)
    hashes["schema.json"] = sha256(RELEASE / "schema.json")
    json_file(RELEASE / "release_manifest.json", dict(
        version="v1.0", source_snapshot_sha256=sha256(SNAPSHOT / "snapshot.json"),
        file_sha256=hashes, records=sum(len(t) for t in tables.values()),
        release_bytes=sum((RELEASE / name).stat().st_size for name in hashes),
        elapsed_s=round(perf_counter()-start, 2), noaa_cams_paired=False,
        checks=dict(csv_rows_and_columns=True, parquet_values_and_dtypes=True,
                    sqlite_integrity_and_foreign_keys=True, noninterpolated_labels=True),
    ))


if __name__ == "__main__":
    main()
