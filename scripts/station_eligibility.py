"""Count historical station/origin/target eligibility without scoring models."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from globalairbench.processing import WEATHER
from globalairbench.release import VIEW, view
from globalairbench.stations import POLLUTANTS
from globalairbench.storage import load, save

SPLITS = ("train","validation","test")
PM_HISTORY = ("pm25_lag1","pm25_lag3","pm25_lag6","pm25_lag12","pm25_lag24","pm25_lag48","pm25_rolling_mean_24h")


def coverage(snapshot, split_file):
    with duckdb.connect() as c:
        c.execute("SET TimeZone='UTC'")
        view(c,snapshot)
        blocks=[]
        params=[]
        for name in SPLITS:
            first,last=map(pd.Timestamp,split_file["splits"][name])
            blocks.append(f"count(pm25) FILTER (WHERE datetime_utc>=? AND datetime_utc<?) AS {name}")
            params.extend([first,last])
        values=c.execute(f"SELECT station_id,{','.join(blocks)} FROM {VIEW} GROUP BY 1 ORDER BY 1",params).fetchall()
    labels={sid:dict(zip(SPLITS,numbers)) for sid,*numbers in values}
    return labels,dict(has_labels={s:sum(x[s]>0 for x in labels.values()) for s in SPLITS},
                       no_test_labels=sum(x["test"]==0 for x in labels.values()),
                       at_least_720_each=sum(all(x[s]>=720 for s in SPLITS) for x in labels.values()))


def masks(frame):
    pm=frame.pm25_valid.to_numpy(dtype=bool)
    persistence=np.zeros(len(pm),dtype=bool)
    for h in range(4):
        persistence[h:]|=pm[:len(pm)-h] if h else pm
    calendar=frame[["hour_sin","hour_cos"]].notna().all(axis=1).to_numpy()
    history=frame[list(PM_HISTORY)].notna().all(axis=1).to_numpy()
    other=frame[[f"{p}_valid" for p in POLLUTANTS[1:]]].astype(bool)
    gases=[other.shift(h,fill_value=False).to_numpy() for h in (1,6)]
    any_gas=np.logical_or.reduce([a.any(axis=1) for a in gases])
    all_gases=np.logical_and.reduce([a.all(axis=1) for a in gases])
    reanalysis=frame.weather_product.eq("reanalysis").fillna(False).to_numpy(dtype=bool)
    weather=frame[list(WEATHER)].notna()
    e1=pm&calendar
    e2=e1&any_gas
    e3=e2&reanalysis&weather.any(axis=1).to_numpy()
    strict1=e1&history
    strict2=strict1&all_gases
    strict3=strict2&reanalysis&weather.all(axis=1).to_numpy()
    return {
        "E0":(persistence,persistence), "E1":(e1,strict1), "E2":(e2,strict2), "E3":(e3,strict3),
        "E4_E1":(e1,strict1), "E4_E2":(e2,strict2), "E4_E3":(e3,strict3),
        "E5_30d":(e1,strict1), "E5_90d":(e1,strict1),
    }


def station_rows(snapshot,sid,split_file,horizons,minimum):
    columns=["datetime_utc","pm25_valid","hour_sin","hour_cos","weather_product",
             *PM_HISTORY,*(f"{p}_valid" for p in POLLUTANTS[1:]),*WEATHER]
    frame=pd.concat([pd.read_parquet(p,columns=columns) for p in sorted((snapshot/"table").glob(f"year=*/{sid}.parquet"))],
                    ignore_index=True)
    clock=pd.to_datetime(frame.datetime_utc,utc=True)
    observed=frame.pm25_valid.to_numpy(dtype=bool)
    bounds={name:tuple(map(pd.Timestamp,split_file["splits"][name])) for name in SPLITS}
    inside={name:(clock.ge(start)&clock.lt(end)).to_numpy() for name,(start,end) in bounds.items()}
    options=masks(frame)
    stamp=clock.to_numpy(dtype="datetime64[us]")
    results=[]
    for horizon in horizons:
        pair=(stamp[horizon:]-stamp[:-horizon]==np.timedelta64(horizon,"h")) & observed[horizon:]
        split_pairs={name:pair&complete[:-horizon]&complete[horizon:] for name,complete in inside.items()}
        for feature,(normal,complete) in options.items():
            counts={}
            for name,pair_mask in split_pairs.items():
                if name=="train" and feature.startswith("E5"):
                    days=int(feature[3:-1])
                    cutoff=bounds["train"][1]-pd.Timedelta(days=days)
                    pair_mask=pair_mask&clock.ge(cutoff).to_numpy()[:-horizon]
                counts[f"{name}_pairs"]=int(np.count_nonzero(pair_mask&normal[:-horizon]))
                counts[f"{name}_complete_feature_pairs"]=int(np.count_nonzero(pair_mask&complete[:-horizon]))
            established=not feature.startswith("E5")
            eligible=established and all(counts[f"{name}_pairs"]>=minimum for name in SPLITS)
            results.append(dict(station_id=sid,horizon_hours=horizon,feature_configuration=feature,
                                eligibility="eligible" if eligible else "insufficient_pairs" if established else "planned",
                                **counts))
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("baseline",type=Path)
    parser.add_argument("evidence",type=Path)
    parser.add_argument("--minimum-pairs",type=int,default=720)
    args=parser.parse_args()
    if args.minimum_pairs<1:
        raise ValueError("Minimum pair count must be positive")
    config=load(Path("configs/experiments.json"))
    horizons=config["horizons_hours"]
    snapshot=args.snapshot
    split=load(snapshot/"splits.json")
    labels,label_summary=coverage(snapshot,split)
    _,base_summary=coverage(args.baseline,load(args.baseline/"splits.json"))
    ops=load(args.evidence/"operational_forecast.json")["stations"]
    rec=load(args.evidence/"recommendation_smoke.json")
    fresh=pd.read_csv(snapshot/"freshness.csv").set_index("station_id")
    stations=load(snapshot/"stations.json")
    rows, station_entries=[],[]
    for item in stations:
        sid=item["station_id"]
        batch=station_rows(snapshot,sid,split,horizons,args.minimum_pairs)
        rows.extend(batch)
        windows=rec.get(sid)
        technical=isinstance(windows,list)
        distinct=technical and any(len({slot["mean_pm25"] for slot in outcome["top3"]})>1 for outcome in windows)
        station_entries.append(dict(station_id=sid,country=item["country"],dataset_station=True,
            historical_label_candidate=all(v>=720 for v in labels[sid].values()),labels_by_split=labels[sid],
            eligible_configuration_horizons=sum(row["eligibility"]=="eligible" for row in batch),
            snapshot_pm25_freshness=str(fresh.at[sid,"status"]),
            live_forecast_candidate=fresh.at[sid,"status"]=="FRESH",
            live_forecast_test_status=ops.get(sid,{}).get("status","NOT_TESTED"),
            recommendation_ready=technical,recommendation_top3_distinct_scores=distinct))
    table=pd.DataFrame(rows)
    table.to_csv(args.evidence/"station_eligibility_by_horizon.csv",index=False)
    counts=defaultdict(dict)
    groups=table.loc[table.eligibility.eq("eligible")].groupby(["feature_configuration","horizon_hours"]).size()
    for bundle in sorted(table.feature_configuration.unique()):
        for h in horizons:
            counts[bundle][str(h)]=int(groups.get((bundle,h),0))
    totals={key:sum(bool(s[key]) for s in station_entries) for key in
            ("dataset_station","historical_label_candidate","live_forecast_candidate","recommendation_ready",
             "recommendation_top3_distinct_scores")}
    totals["live_forecast_smoke_passed"]=sum(s["live_forecast_test_status"]=="OK" for s in station_entries)
    evidence=dict(schema="globalairbench.station_eligibility/1",baseline_label_coverage=base_summary,
        snapshot_label_coverage=label_summary,minimum_pairs_each_split=args.minimum_pairs,
        split_manifest=split["splits"],counts=totals,eligible_stations_by_configuration_horizon=counts,
        horizons_hours=horizons,counts_are_retrospective=True,
        rules={
            "pairs":"Exact UTC target = origin + horizon; PM2.5 validity at target; origin and target in same frozen split.",
            "E0":"PM2.5 measurement at origin or in the three previous hours; receipt at historical origin is unknown.",
            "E1":"PM2.5 observed at origin and calendar present; missing history can be modeled with masks.",
            "E2":"E1 plus at least one observed auxiliary pollutant at lag 1 or 6, with missing features allowed.",
            "E3":"E2 plus at least one ERA5 variable at origin; retrospective only.",
            "E4":"Pooled settings share the respective E1-E3 per-station label and feature eligibility.",
            "E5":"Pair counts for the last 30/90 label-train days at the station; planned analysis without eligibility claim.",
            "complete_feature_pairs":"Require all lag/rolling fields in E1; all auxiliary lags in E2; all weather in E3.",
            "historical_label_candidate":"At least 720 observed PM2.5 labels in each fixed split.",
            "live_forecast_candidate":"Fresh observed PM2.5 at snapshot evaluation time; actual smoke status is separate.",
            "recommendation_ready":"Technical readiness: operational forecast and both duration checks passed at the recorded issuance.",
            "recommendation_top3_distinct_scores":"At least one duration had different PM2.5 scores within its top 3.",
        },
        stations=station_entries)
    save(args.evidence/"station_eligibility.json",evidence)
    print(base_summary,label_summary,totals,len(rows),flush=True)


if __name__=="__main__":
    main()
