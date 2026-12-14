"""Compare fixed PM2.5 models on frozen Course v1.1 validation and test pairs."""
from datetime import timedelta

import duckdb
import numpy as np
import pandas as pd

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
BLOCK_DAYS = 7
BOOTSTRAP_REPEATS = 1000
BOOTSTRAP_SEED = 2026
PAIR_ORDER = ("station_id", "origin_utc", "horizon_hours")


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


def metrics(values):
    count, ae, se, reference = np.moveaxis(values, -1, 0)
    site_mae = np.divide(ae,count,out=np.full_like(ae,np.nan),where=count>0)
    totals = count.sum(axis=-1)
    mae = np.divide(ae.sum(axis=-1),totals,out=np.full_like(totals,np.nan),where=totals>0)
    macro = np.divide(np.nansum(site_mae,axis=-1),(count>0).sum(axis=-1),
                      out=np.full_like(totals,np.nan),where=totals>0)
    rmse = np.sqrt(np.divide(se.sum(axis=-1),totals,out=np.full_like(totals,np.nan),where=totals>0))
    ref = reference.sum(axis=-1)
    skill = 1-np.divide(se.sum(axis=-1),ref,out=np.full_like(ref,np.nan),where=ref>0)
    return {"mae":mae, "macro_mae":macro, "rmse":rmse, "mse_skill_vs_persistence":skill}


def bootstrap_weights(days, repeats=BOOTSTRAP_REPEATS, block=BLOCK_DAYS, seed=BOOTSTRAP_SEED):
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, days, size=(repeats,(days+block-1)//block))
    indices = ((starts[:,:,None] + np.arange(block)) % days).reshape(repeats,-1)[:,:days]
    weights = np.zeros((repeats,days),dtype=np.float64)
    np.add.at(weights,(np.arange(repeats)[:,None],indices),1)
    return weights


def score(db, table, model):
    columns = ", ".join((*FEATURES, "horizon_hours"))
    first, last = db.execute(f"SELECT min(epoch(origin_utc)::BIGINT//86400),max(epoch(origin_utc)::BIGINT//86400) FROM {table}").fetchone()
    stations = [item[0] for item in db.execute(f"SELECT DISTINCT station_id FROM {table} ORDER BY 1").fetchall()]
    if first is None:
        raise ValueError(f"No observed forecast pairs in {table}")
    days = last-first+1
    daily = np.zeros((days,len(stations),len(HORIZONS),4),dtype=np.float64)
    order = ", ".join(PAIR_ORDER)
    relation = db.sql(f"""
        SELECT {columns},target,station_id,epoch(origin_utc)::BIGINT//86400 AS utc_day
        FROM {table} ORDER BY {order}
        """)
    reader = relation.to_arrow_reader(65536) if hasattr(relation, "to_arrow_reader") else relation.fetch_record_batch(65536)
    for batch in reader:
        frame = batch.to_pandas()
        targets = frame["target"].to_numpy(dtype=float)
        error = np.asarray(model.predict(frame[list(FEATURES) + ["horizon_hours"]]),dtype=float) - targets
        persistence = frame["pm25"].to_numpy(dtype=float)-targets
        index = (frame["utc_day"].to_numpy()-first, pd.Categorical(frame["station_id"],categories=stations).codes,
                 pd.Categorical(frame["horizon_hours"],categories=HORIZONS).codes)
        for column, values in enumerate((np.ones(len(error)),np.abs(error),np.square(error),np.square(persistence))):
            np.add.at(daily[...,column],index,values)
    point = daily.sum(axis=0)
    samples = None
    if days >= 4*BLOCK_DAYS:
        weights = bootstrap_weights(days)
        samples = (weights @ daily.reshape(days,-1)).reshape(BOOTSTRAP_REPEATS,*daily.shape[1:])
    results = {}
    for key in (*map(str,HORIZONS),"all"):
        horizon = HORIZONS.index(int(key)) if key != "all" else None
        totals = point[:,horizon,:] if horizon is not None else point.sum(axis=1)
        result = dict(pairs=int(totals[:,0].sum()), stations=int((totals[:,0]>0).sum()))
        result.update({name:float(value) if np.isfinite(value) else None for name,value in metrics(totals).items()})
        intervals = {}
        if samples is not None:
            sampled = samples[:,:,horizon,:] if horizon is not None else samples.sum(axis=2)
            for name,values in metrics(sampled).items():
                finite = values[np.isfinite(values)]
                intervals[name] = np.quantile(finite,[.025,.975]).tolist() if len(finite) else None
        result["ci95"] = intervals
        results[key] = result
    return results


def run(snapshot, course, output, *, snapshot_name=None, training_digest=None):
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
            query = pairs("training_source",start,end_training,5,warmup=48)
            train = db.execute(query + " ORDER BY " + ", ".join(PAIR_ORDER)).fetchdf()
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
    report = dict(snapshot=snapshot_name or snapshot.name, course=course.name, split_manifest_sha256=sha256(course / "splits.json"),
                  fixed_course_checksums_sha256=sha256(course / "SHA256SUMS"),
                  benchmark_station_ids=cohort,horizons_hours=HORIZONS,features=FEATURES,model=PARAMETERS,
                  uncertainty=dict(method="paired circular moving UTC-day blocks shared by every station and horizon",
                                   block_days=BLOCK_DAYS,replicates=BOOTSTRAP_REPEATS,seed=BOOTSTRAP_SEED,
                                   scope="conditional on the fitted models and frozen evaluation pairs"),
                  skill_definition="1 - MSE(model) / MSE(persistence at the origin), same exact pairs",
                  origin_stride_hours_training=5,origin_stride_hours_evaluation=1,history_warmup_hours=48,
                  pair_order=PAIR_ORDER,
                  evaluation=evaluations,windows=results,
                  semantics="retrospective; exact UTC pairs with observed PM2.5 at origin and target")
    if training_digest:
        report["training_partition_set_sha256"] = training_digest
    else:
        report["training_snapshot_checksums_sha256"] = sha256(snapshot / "SHA256SUMS")
    save(output, report)
    return report
