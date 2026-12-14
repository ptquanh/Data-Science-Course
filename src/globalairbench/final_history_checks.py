"""Independent all-row checks and packaging for the Extended History handoff."""
from collections import Counter
from contextlib import ExitStack
import gzip
import hashlib
import json
import re
from zipfile import ZIP_STORED, ZipFile

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
import pandas as pd

from .global_release import TABLE, feature_sql
from .openaq import timestamp
from .processing import check_value, features, HOUR
from .release import sha256
from .stations import POLLUTANTS
from .storage import write


def verify_all_features(db):
    fields = list(feature_sql())
    cols = ", ".join(fields)
    relation = db.sql(f"SELECT station_id,datetime_utc,pm25,{cols} FROM {TABLE} ORDER BY station_id,datetime_utc")
    reader = relation.to_arrow_reader(32768) if hasattr(relation, "to_arrow_reader") else relation.fetch_record_batch(32768)
    pending = []
    previous = None
    metrics = Counter()
    max_difference = dict.fromkeys(fields,0.)

    def check(parts):
        frame = pd.concat(parts,ignore_index=True).set_index("datetime_utc")
        dense = pd.date_range(frame.index[0],frame.index[-1],freq="h")
        aligned = frame[["pm25"]].reindex(dense)
        expected = features(aligned)
        # A two-pass sample standard deviation avoids variance drift after
        # long nearly constant runs in a rolling update implementation.
        windowed = aligned.pm25.shift(1).to_numpy()
        expected["pm25_rolling_std_24h"] = np.nan
        if len(windowed) >= 24:
            expected.loc[dense[23:],"pm25_rolling_std_24h"] = sliding_window_view(windowed,24).std(axis=1,ddof=1)
        expected = expected.reindex(frame.index)
        for field in fields:
            a,b = frame[field].to_numpy(dtype=float),expected[field].to_numpy(dtype=float)
            if not np.allclose(a,b,rtol=1e-8,atol=1e-7,equal_nan=True):
                raise ValueError(f"Exact feature mismatch in {frame.station_id.iloc[0]}: {field}")
            present = np.isfinite(a) & np.isfinite(b)
            if present.any():
                max_difference[field] = max(max_difference[field],float(np.max(np.abs(a[present]-b[present]))))
        metrics["rows"] += len(frame)
        metrics["stations"] += 1

    for batch in reader:
        for station, part in batch.to_pandas().groupby("station_id",sort=False):
            if pending and station != previous:
                check(pending)
                pending.clear()
            pending.append(part)
            previous = station
    if pending:
        check(pending)
    return dict(metrics, features=len(fields), max_absolute_differences=max_difference, rtol=1e-8,atol=1e-7)


def inventory_keys(paths):
    keys = set()
    for path in paths:
        with gzip.open(path,"rt",encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                key = row.get("key")
                if not key or row.get("rejected") or not row.get("station_id"):
                    continue
                if key.startswith("records/") and not re.fullmatch("[a-f0-9]{64}",row.get("sha256") or ""):
                    continue
                keys.add((row["station_id"],key))
    return keys


def verify_provenance(db, inventory=()):
    keys = inventory_keys(inventory) if inventory else None
    stats = {}
    for p in POLLUTANTS:
        rows = db.execute(f"""
            SELECT station_id,location_id,{p}_sensor_id,{p}_aq_source,{p}_source_key,count(*)
            FROM {TABLE} WHERE {p}_valid GROUP BY ALL
        """).fetchall()
        counts = Counter()
        for station,location,sensor,source,key,total in rows:
            if not (location and sensor and key):
                raise ValueError(f"Missing {p} provenance at {location}")
            if source in {"openaq_s3","openaq_s3_1min_mean"}:
                for token in key.split(" | "):
                    match = re.fullmatch(r"records/csv[.]gz/locationid=([0-9]+)/year=[0-9]{4}/month=[0-9]{2}/location-([0-9]+)-[0-9]{8}[.]csv[.]gz",token)
                    if not match or any(int(value) != location for value in match.groups()):
                        raise ValueError(f"Source archive location disagrees at {location}: {token}")
            elif source == "openaq_v3":
                if key != f"sensors/{sensor}/hours":
                    raise ValueError(f"Unexpected API source key for sensor {sensor}: {key}")
            else:
                raise ValueError(f"Unknown validated source {source!r}")
            if keys is not None and source != "openaq_v3" and any((station,token) not in keys for token in key.split(" | ")):
                raise ValueError(f"Missing source inventory reference for {station}: {key}")
            counts[source] += total
        stats[p] = dict(counts)
    return stats


def verify_minute_provenance(db, path, approved, minimum):
    """Check each published minute mean against its acquisition evidence."""
    evidence = set()
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            location, sensor, pollutant = (row[key] for key in ("location_id", "sensor_id", "pollutant"))
            end = timestamp(row["datetime_utc"])
            start = timestamp(row["window_start_utc"])
            sources = row["source_keys"]
            if (approved.get(str(location), {}).get(str(sensor)) != pollutant or end-start != HOUR
                    or not minimum <= row["minute_count"] <= 60 or not sources or sorted(set(sources)) != sources):
                raise ValueError(f"Invalid minute aggregation evidence at {location}, sensor {sensor}, {end}")
            evidence.add((location, sensor, pollutant, end, " | ".join(sources)))
    counts = {}
    for pollutant in POLLUTANTS:
        rows = db.execute(f"""
            SELECT location_id,{pollutant}_sensor_id,datetime_utc,{pollutant}_source_key
            FROM {TABLE} WHERE {pollutant}_valid AND {pollutant}_aq_source='openaq_s3_1min_mean'
            """).fetchall()
        for location, sensor, end, source in rows:
            if (location, sensor, pollutant, end, source) not in evidence:
                raise ValueError(f"Missing minute aggregation evidence at {location}, sensor {sensor}, {end}")
        counts[pollutant] = len(rows)
    return dict(verified_values=counts, acquisition_evidence=len(evidence))


def verify_weather_provenance(db):
    rows = db.execute(f"""
        SELECT weather_model,weather_product,count(*),count_if(
            weather_model IS NULL OR weather_product IS NULL OR weather_fetched_at IS NULL
            OR weather_grid_latitude IS NULL OR NOT isfinite(weather_grid_latitude)
            OR weather_grid_longitude IS NULL OR NOT isfinite(weather_grid_longitude)
            OR (weather_model='era5-earthmover-native-0p25' AND weather_run IS NULL)
        ) AS bad_provenance
        FROM {TABLE} WHERE temperature IS NOT NULL GROUP BY ALL ORDER BY 1,2
        """).fetchall()
    counts = []
    for model, product, hours, invalid in rows:
        if invalid:
            raise ValueError(f"Incomplete weather provenance for {invalid} rows of {model}/{product}")
        counts.append(dict(model=model, product=product, verified_hours=hours))
    return counts


def verify_api_observations(db, raw, output, matched_output=None):
    """Match v3 values directly to persisted hourly response versions."""
    needed = {}
    for p in POLLUTANTS:
        for location,sensor,end,value in db.execute(f"""
            SELECT location_id,{p}_sensor_id,datetime_utc,{p}
            FROM {TABLE} WHERE {p}_valid AND {p}_aq_source='openaq_v3'
            """).fetchall():
            needed.setdefault((location,sensor,p),set()).add((end,value))
    expected = sum(map(len,needed.values()))
    files = 0
    with ExitStack() as stack:
        stream = stack.enter_context(gzip.open(output,"wt",encoding="utf-8"))
        sample = stack.enter_context(gzip.open(matched_output,"wt",encoding="utf-8")) if matched_output else None
        for (location,sensor,pollutant), values in needed.items():
            directory = raw/"live"/str(location)/"responses"/str(sensor)
            for path in sorted(directory.glob("*.json")):
                data = json.loads(path.read_bytes())
                matched = 0
                for row in data["response"]:
                    try:
                        period = row["period"]
                        first,end = (timestamp(period[name]["utc"]) for name in ("datetimeFrom","datetimeTo"))
                        value,error = check_value(row["value"],row["parameter"]["units"])
                        if error or row["parameter"]["name"]!=pollutant or end-first!=HOUR:
                            continue
                    except (TypeError,KeyError,ValueError):
                        continue
                    if (end,value) in values:
                        values.remove((end,value))
                        matched += 1
                        if sample:
                            sample.write(json.dumps(dict(location_id=location,sensor_id=sensor,receipt=path.name,
                                                         response_row=row),ensure_ascii=False)+"\n")
                if matched:
                    files += 1
                    stream.write(json.dumps(dict(location_id=location,sensor_id=sensor,pollutant=pollutant,
                                                 source_key=f"sensors/{sensor}/hours",receipt=path.name,
                                                 receipt_sha256=sha256(path),matched_rows=matched))+"\n")
                if not values:
                    break
            if values:
                raise ValueError(f"{len(values)} API observations lack a matching cached hourly receipt at sensor {sensor}")
    return dict(verified_rows=expected,receipt_files=files)


def draw_curve(report, path):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.ticker import FuncFormatter

    labels = [x["years"] for x in report["windows"]]
    fig, (error_plot, count_plot) = plt.subplots(2,1,sharex=True,layout="constrained",figsize=(8,7),
                                             gridspec_kw={"height_ratios":[2,1]})
    for split,color in [("validation","#17668c"),("test","#ab4b24")]:
        values = [x["scores"][split]["all"] for x in report["windows"]]
        error_plot.plot(labels,[v["macro_mae"] for v in values],marker="o",label=split.title(),color=color)
        for label,value in zip(labels,values):
            low,high = value["ci95"]["macro_mae"]
            error_plot.vlines(label,low,high,color=color,alpha=.55)
    error_plot.set(title="GlobalAirBench PM2.5 learning curve",ylabel="Station-macro MAE (µg/m³)")
    error_plot.legend(loc="upper left")
    error_plot.grid(axis="y",alpha=.25)
    count_plot.bar(labels,[x["train_pairs"] for x in report["windows"]],color="#466f82",width=.48)
    count_plot.set(xlabel="Training window (years)",ylabel="Observed training pairs",xticks=labels)
    count_plot.yaxis.set_major_formatter(FuncFormatter(lambda n,_: f"{n/1000:,.0f}k" if n else "0"))
    count_plot.grid(axis="y",alpha=.25)
    fig.savefig(path,dpi=150,facecolor="white")
    plt.close(fig)


def final_zip(root, output):
    if output.exists():
        raise FileExistsError(output)
    staged = output.with_suffix(".zip.tmp")
    lines = (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    expected = {}
    for line in lines:
        digest, relative = line.split("  ",1)
        expected[f"{root.name}/{relative}"] = digest
    prefix = f"{root.name}/SHA256SUMS"
    expected[prefix] = hashlib.sha256((root / "SHA256SUMS").read_bytes()).hexdigest()
    with ZipFile(staged,"x",compression=ZIP_STORED) as archive:
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            archive.write(path,f"{root.name}/{path.relative_to(root).as_posix()}")
    with ZipFile(staged) as archive:
        if set(expected) != set(archive.namelist()) or len(expected) != len(archive.namelist()):
            raise ValueError("ZIP entries differ from the verified snapshot")
        for entry,digest in expected.items():
            with archive.open(entry) as stream:
                if hashlib.file_digest(stream,"sha256").hexdigest() != digest:
                    raise ValueError(f"ZIP checksum failure: {entry}")
    staged.rename(output)
    with output.open("rb") as stream:
        digest = hashlib.file_digest(stream,"sha256").hexdigest()
    write(output.with_suffix(".zip.sha256"),f"{digest}  {output.name}\n".encode())
    return dict(zip=output.as_posix(),bytes=output.stat().st_size,verified_entries=len(expected),sha256=digest)
