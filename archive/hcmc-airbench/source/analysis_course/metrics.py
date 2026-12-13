"""Metrics and paired moving-block inference on valid-time calendar days."""
import numpy as np
import pandas as pd
from scipy.stats import rankdata

from analysis_course.common import LABEL, STATION, TIME


def corr(a, b):
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return np.nan
    return float(np.corrcoef(a, b)[0, 1])


def scores(frame, prediction, target=LABEL):
    valid = frame.loc[frame[[prediction, target]].notna().all(axis=1)]
    a = valid[prediction].to_numpy(dtype=float)
    b = valid[target].to_numpy(dtype=float)
    e = a-b
    return dict(candidate_rows=len(frame), label_rows=int(frame[target].notna().sum()), scored_rows=len(e),
                unique_station_hours=valid[[STATION, TIME]].drop_duplicates().shape[0],
                coverage=len(e)/len(frame) if len(frame) else np.nan,
                label_conditioned_coverage=len(e)/frame[target].notna().sum() if frame[target].notna().any() else np.nan,
                mae=float(np.abs(e).mean()) if len(e) else np.nan,
                rmse=float(np.sqrt(np.mean(e**2))) if len(e) else np.nan,
                median_absolute_error=float(np.median(np.abs(e))) if len(e) else np.nan,
                bias=float(e.mean()) if len(e) else np.nan, pearson=corr(a,b),
                spearman=corr(rankdata(a),rankdata(b)))


def grouped(frame, columns, prediction, **fixed):
    for keys, group in frame.groupby(columns, sort=True, observed=True, dropna=False):
        if not isinstance(keys,tuple):
            keys=(keys,)
        yield dict(**fixed,**dict(zip(columns,keys)),**scores(group,prediction))


def paired_blocks(frame, candidate, reference, *, reps=1500, sizes=(3,7,14), seed=138):
    """Keep all stations and leads from each UTC day together in every resample."""
    keep = frame.dropna(subset=[LABEL,candidate,reference])
    points = (keep[candidate]-keep[LABEL]).abs()-(keep[reference]-keep[LABEL]).abs()
    daily = points.groupby(keep[TIME].dt.floor("D")).agg(["sum","size"])
    if daily.empty:
        return []
    days = pd.date_range(daily.index.min(), daily.index.max(),freq="D")
    daily = daily.reindex(days, fill_value=0)
    a = daily["sum"].to_numpy()
    n = daily["size"].to_numpy()
    effect = a.sum()/n.sum()
    results=[]
    for size in sizes:
        if len(days)<size or (n>0).sum()<size:
            continue
        rng=np.random.default_rng(seed)
        blocks=int(np.ceil(len(days)/size))
        start=rng.integers(0,len(days)-size+1,size=(reps,blocks))
        indices=(start[:,:,None]+np.arange(size)).reshape(reps,-1)[:,:len(days)]
        sums=n[indices].sum(axis=1)
        ratios=np.divide(a[indices].sum(axis=1),sums,where=sums>0,out=np.full(reps,np.nan))
        ci=np.nanquantile(ratios,[.025,.975])
        results.append(dict(candidate=candidate, reference=reference, effect_mae=float(effect),ci95_low=ci[0],
                            ci95_high=ci[1],block_days=size,calendar_days=len(days),
                            nonempty_days=int((n>0).sum()), n_pairs=len(keep),
                            unique_station_hours=keep[[STATION,TIME]].drop_duplicates().shape[0],
                            replicates=int(np.isfinite(ratios).sum())))
    return results
