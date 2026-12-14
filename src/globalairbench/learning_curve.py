"""Compare fixed PM2.5 models on frozen Course v1.1 validation and test pairs."""
from datetime import timedelta
from math import sqrt

import duckdb
import numpy as np

from .global_release import TABLE_GLOB, literal
from .openaq import timestamp
from .release import check_release, sha256
from .storage import load, save

WINDOWS = (1, 2, 4, 6)
HORIZONS = (1, 6, 12, 24)
FEATURES = ("pm25", "pm25_lag1", "pm25_lag3", "pm25_lag6", "pm25_lag12", "pm25_lag24",
            "pm25_lag48", "pm25_rolling_mean_24h", "hour_sin", "hour_cos")
PARAMETERS = dict(n_estimators=80, num_leaves=15, learning_rate=.07, n_jobs=4, verbosity=-1,
                  random_state=2024, deterministic=True, force_col_wise=True)


def pairs(table, start, end, stride, *, warmup=0):
    select = ", ".join(f"a.{name}" for name in FEATURES)
    return f"""
        SELECT a.station_id,a.datetime_utc AS origin_utc,b.datetime_utc AS target_utc,
               {select},h.horizon_hours,b.pm25 AS target
        FROM {table} a CROSS JOIN (SELECT unnest({list(HORIZONS)}) AS horizon_hours) h
        JOIN {table} b ON a.station_id=b.station_id
                      AND b.datetime_utc=a.datetime_utc+INTERVAL '1 hour'*h.horizon_hours
        WHERE a.datetime_utc>={literal(start + timedelta(hours=warmup))}::TIMESTAMPTZ
          AND b.datetime_utc<{literal(end)}::TIMESTAMPTZ
          AND (epoch(a.datetime_utc)::BIGINT // 3600) % {stride}=0
        """


def score(db, table, model):
    columns = ", ".join((*FEATURES, "horizon_hours"))
    errors = {str(h): [0, 0., 0.] for h in HORIZONS}
    relation = db.sql(f"SELECT {columns},target FROM {table}")
    reader = relation.to_arrow_reader(65536) if hasattr(relation, "to_arrow_reader") else relation.fetch_record_batch(65536)
    for batch in reader:
        frame = batch.to_pandas()
        error = model.predict(frame[list(FEATURES) + ["horizon_hours"]]) - frame["target"].to_numpy()
        for horizon in HORIZONS:
            values = error[frame["horizon_hours"].eq(horizon).to_numpy()]
            out = errors[str(horizon)]
            out[0] += len(values)
            out[1] += float(np.abs(values).sum())
            out[2] += float(np.square(values).sum())
    total = [sum(v[index] for v in errors.values()) for index in range(3)]
    errors["all"] = total
    return {key: dict(pairs=n, mae=ae/n if n else None, rmse=sqrt(se/n) if n else None)
            for key,(n,ae,se) in errors.items()}


def run(snapshot, course, output):
    from lightgbm import LGBMRegressor

    if output.exists():
        raise FileExistsError("Choose a new learning-curve report path")
    check_release(course)
    splits = load(course / "splits.json")["splits"]
    end_training = timestamp(splits["train"][1])
    cohort = sorted(s["station_id"] for s in load(course / "stations.json"))
    training_file = literal((snapshot / TABLE_GLOB).resolve().as_posix())
    course_file = literal((course / "table/year=*/*.parquet").resolve().as_posix())
    members = "[" + ", ".join(literal(s) for s in cohort) + "]"
    columns = ", ".join(("station_id","datetime_utc", *FEATURES))
    evaluations, results = {}, []
    with duckdb.connect() as db:
        db.execute("SET TimeZone='UTC'; SET memory_limit='2GB'; SET threads=4")
        for name, path, when in (("training_source",training_file,"<"),("evaluation_source",course_file,">=")):
            db.execute(f"""
                CREATE TEMP TABLE {name} AS SELECT {columns} FROM read_parquet({path},hive_partitioning=false)
                WHERE pm25_valid AND station_id IN {members} AND datetime_utc {when} {literal(end_training)}::TIMESTAMPTZ
                """)
        for split in ("validation","test"):
            start, end = (timestamp(item) for item in splits[split])
            db.execute(f"CREATE TEMP TABLE {split} AS " + pairs("evaluation_source",start,end,1))
            n, sites, digest = db.execute(f"""
                SELECT count(*),count(DISTINCT station_id),
                       bit_xor(hash(station_id,origin_utc,target_utc,horizon_hours,target)) FROM {split}
                """).fetchone()
            evaluations[split] = dict(pairs=n,stations=sites,key_and_target_fingerprint=str(digest),bounds=splits[split])
        for years in WINDOWS:
            start = end_training.replace(year=end_training.year-years)
            train = db.execute(pairs("training_source",start,end_training,5,warmup=48)).fetchdf()
            if len(train) < 1500:
                raise ValueError(f"Insufficient observed training pairs for the {years}-year window")
            counts = train.groupby("horizon_hours").size()
            model = LGBMRegressor(**PARAMETERS)
            model.fit(train[list(FEATURES) + ["horizon_hours"]], train["target"])
            result = dict(years=years,start_utc=start.isoformat(),end_utc=end_training.isoformat(),
                          earliest_origin_utc=train.origin_utc.min().isoformat(),
                          observed_origin_years=sorted(map(int, train.origin_utc.dt.year.unique())),
                          stations=int(train.station_id.nunique()),train_pairs=len(train),
                          train_by_horizon={str(h):int(n) for h,n in counts.items()})
            del train
            result["scores"] = {split:score(db,split,model) for split in ("validation","test")}
            results.append(result)
            print(f"{years}-year window: {result['train_pairs']:,} train pairs",flush=True)
    report = dict(snapshot=snapshot.name, course=course.name, split_manifest_sha256=sha256(course / "splits.json"),
                  fixed_course_checksums_sha256=sha256(course / "SHA256SUMS"),
                  training_snapshot_checksums_sha256=sha256(snapshot / "SHA256SUMS"),
                  benchmark_station_ids=cohort,horizons_hours=HORIZONS,features=FEATURES,model=PARAMETERS,
                  origin_stride_hours_training=5,origin_stride_hours_evaluation=1,history_warmup_hours=48,
                  evaluation=evaluations,windows=results,
                  semantics="retrospective; exact UTC pairs with observed PM2.5 at origin and target")
    save(output, report)
    return report
