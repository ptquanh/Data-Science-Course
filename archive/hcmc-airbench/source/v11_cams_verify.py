"""Align verified CAMS messages to the frozen NOAA–observation rows."""

import argparse
from contextlib import closing
import hashlib
import json
import sqlite3

import pandas as pd

from benchmark_v1 import P, T, Y, L, day_block_ci
from noaa import POINTS
from v1_common import csv_file, json_file, load, metrics, sha256
from v11_cams import KEY, decode
from v11_cams_archive import OUTPUT, PILOT, REQUESTS, days, path_for

RESULTS = OUTPUT / "paired"
LEADS = (12, 24, 36, 48, 72)
FORECASTS = {"NOAA": "pm25_forecast", "CAMS": "cams_pm25_ug_m3"}


def archive_fields(allow_partial):
    decoded, log = [], []
    for start, stop in sorted((*REQUESTS, PILOT)):
        file = path_for(start, stop)
        expected = {(pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=hour), lead)
                    for day in days(start, stop) for hour in (0, 12) for lead in LEADS}
        if not file.is_file():
            if not allow_partial:
                raise FileNotFoundError(file.name)
            log.append(dict(start=start, stop=stop, file=file.name, decoded_messages=0,
                            expected_messages=len(expected), status="missing"))
            continue
        stations = [k for k in POINTS if k.startswith("healthyair_")] if start < "2023" else ["cmt8"]
        fields = decode(file, stations, provenance=True)
        identities = set(fields[["init_time_utc", L]].itertuples(index=False, name=None))
        if identities - expected:
            raise ValueError(f"Unexpected initializations or leads in {file.name}")
        if identities != expected and not allow_partial:
            raise ValueError(f"{file.name} contains {len(identities)} of {len(expected)} expected fields")
        unique_messages = fields.drop_duplicates("cams_message_offset")
        assert len(unique_messages) == len(identities)
        assert len(fields) == len(identities) * len(stations)
        assert unique_messages.cams_message_size.sum() == file.stat().st_size
        with file.open("rb") as handle:
            for row in unique_messages.itertuples(index=False):
                handle.seek(row.cams_message_offset)
                payload = handle.read(row.cams_message_size)
                assert hashlib.sha256(payload).hexdigest() == row.cams_message_sha256
        manifest_path = file.with_suffix(".json")
        job = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        digest = sha256(file)
        recorded_sha = job.get("sha256")
        pilot_status = OUTPUT / "status.json"
        if (start, stop) == PILOT and pilot_status.exists():
            pilot = json.loads(pilot_status.read_text(encoding="utf-8"))
            if legacy_sha := pilot.get("grib_sha256"):
                assert digest == legacy_sha
                recorded_sha = recorded_sha or legacy_sha
        if recorded_sha is None and not allow_partial:
            raise ValueError(f"No recorded SHA-256 for {file.name}")
        assert recorded_sha is None or digest == recorded_sha
        decoded.append(fields)
        log.append(dict(start=start, stop=stop, file=file.name, decoded_messages=len(identities),
                        expected_messages=len(expected), station_rows=len(fields), sha256=digest,
                        file_bytes=file.stat().st_size, request_id=job.get("request_id"),
                        downloaded_at_utc=job.get("downloaded_at_utc"),
                        status="verified" if identities == expected else "partial_fields"))
    if not decoded:
        raise ValueError("There are no CAMS GRIB files to compare")
    result = pd.concat(decoded, ignore_index=True)
    assert not result.duplicated(KEY).any()
    result["cams_available_at_utc"] = pd.Series(pd.NaT, index=result.index, dtype="datetime64[ns, UTC]")
    return result.sort_values(KEY).reset_index(drop=True), log


def cohorts(join):
    t = join[T]
    modern = join.station_id.eq("cmt8")
    core = modern & t.between(pd.Timestamp(P["start"], tz="UTC"),
                              pd.Timestamp(P["end_exclusive"], tz="UTC"), inclusive="left")
    return {
        "august_pilot": join.loc[modern & t.dt.strftime("%Y-%m").eq("2026-08")],
        "cmt8_core": join.loc[core], "cmt8_all": join.loc[modern],
        "healthyair": join.loc[~modern],
    }


def comparison(name, frame):
    groups = [("all", None, frame)]
    groups.extend(("lead", key, part) for key, part in frame.groupby(L))
    groups.extend(("station", key, part) for key, part in frame.groupby("station_id"))
    groups.extend(("month", key, part) for key, part in frame.groupby(frame[T].dt.strftime("%Y-%m")))
    for dimension, subgroup, candidates in groups:
        labels = candidates[Y].notna()
        ready = candidates.loc[candidates.paired_label]
        for method, field in FORECASTS.items():
            yield dict(
                cohort=name, dimension=dimension, group=subgroup, source=method,
                candidate_rows=len(candidates), label_rows=int(labels.sum()),
                cams_rows=int(candidates[FORECASTS["CAMS"]].notna().sum()),
                paired_rows=len(ready), target_hours=ready[T].nunique(),
                station_hours=ready[["station_id", T]].drop_duplicates().shape[0],
                **metrics(ready[Y], ready[field]),
            )


def assess(fields, manifest):
    noaa = load("forecast_verification")
    eligible = noaa.loc[noaa.init_time_utc.dt.hour.isin([0, 12])]
    columns = KEY + ["grid_latitude", "grid_longitude", "source_id", "forecast_quality_flag",
                     "pm25_observed", "pm25_forecast", "observation_quality_flag", "observation_source_id"]
    aligned = eligible[columns].merge(fields, on=KEY, how="left", validate="one_to_one")
    assert len(aligned) == len(eligible) and aligned[Y].notna().equals(eligible[Y].notna().reset_index(drop=True))
    aligned["paired_label"] = aligned[Y].notna() & aligned[FORECASTS["CAMS"]].notna()
    if all(batch["status"] == "verified" for batch in manifest):
        assert aligned[FORECASTS["CAMS"]].notna().all()
    aligned.sort_values(KEY, inplace=True, ignore_index=True)
    results, confidence, sensitivity = [], [], []
    for name, frame in cohorts(aligned).items():
        results.extend(comparison(name, frame))
        common = frame.loc[frame.paired_label].copy()
        if common.empty:
            continue
        for method, col in FORECASTS.items():
            common[method] = (common[col]-common[Y]).abs()
        for lead, stratum in [("all", common), *common.groupby(L)]:
            confidence.extend(dict(cohort=name, lead=lead, **row) for row in day_block_ci(
                stratum, "CAMS", "NOAA", "delta_mae_ug_m3", P["bootstrap_block_days"],
                P["bootstrap_reps"], P["bootstrap_seed"],
            ))
        if name == "healthyair":
            # Fixed threshold carried forward from the V1 scientific review.
            normal = common.loc[common[list(FORECASTS.values())].le(500).all(axis=1)]
            for label, stratum in (("all_pairs", common), ("both_at_most_500", normal)):
                for method, field in FORECASTS.items():
                    sensitivity.append(dict(criterion=label, source=method, n=len(stratum),
                                            **metrics(stratum[Y], stratum[field])))
    RESULTS.mkdir(parents=True, exist_ok=True)
    fields.to_parquet(RESULTS / "cams_forecasts.parquet", index=False)
    aligned.to_parquet(RESULTS / "cams_noaa_verification.parquet", index=False)
    csv_file(aligned, RESULTS / "cams_noaa_verification.csv")
    csv_file(pd.DataFrame(results), RESULTS / "cams_noaa_metrics.csv")
    csv_file(pd.DataFrame(confidence), RESULTS / "cams_noaa_paired_ci.csv")
    csv_file(pd.DataFrame(sensitivity), RESULTS / "healthyair_sensitivity.csv")
    csv_file(pd.DataFrame(manifest), RESULTS / "cams_source_manifest.csv")
    sql = RESULTS / "cams_verification.sqlite"
    temp = sql.with_suffix(".partial.sqlite")
    with closing(sqlite3.connect(temp)) as conn:
        for name, df in (("air_forecasts_cams", fields), ("forecast_verification_cams_noaa", aligned)):
            table = df.copy()
            for col in (T, "init_time_utc", "cams_available_at_utc"):
                table[col] = table[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            table.to_sql(name, conn, if_exists="replace", index=False)
            conn.execute(f"CREATE UNIQUE INDEX idx_{name}_key ON {name} ({', '.join(KEY)})")
            assert conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] == len(df)
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        conn.commit()
    temp.replace(sql)
    summary = dict(
        chunks_verified=sum(item["status"] == "verified" for item in manifest), chunks_planned=len(manifest),
        cams_messages=sum(item["decoded_messages"] for item in manifest),
        expected_messages=sum(item["expected_messages"] for item in manifest),
        noaa_compatible_rows=len(aligned), paired_rows=int(aligned.paired_label.sum()),
        unidentified_publication_times_preserved=True,
    )
    json_file(RESULTS / "verification_audit.json", summary)
    print(summary, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-partial", action="store_true", help="Label missing archive batches explicitly")
    args = parser.parse_args()
    assess(*archive_fields(args.allow_partial))
