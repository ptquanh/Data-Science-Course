"""Validate the existing LightGBM model and rank live station windows."""
import argparse
from collections import Counter
from datetime import timedelta
from itertools import chain
from math import isclose
from pathlib import Path
from statistics import pvariance
from zoneinfo import ZoneInfo

from globalairbench.forecast import forecast
from globalairbench.http import utcnow
from globalairbench.live import live_rows
from globalairbench.openaq import archive_rows, timestamp
from globalairbench.processing import last_complete, station_hour
from globalairbench.recommendation import recommend
from globalairbench.release import sha256
from globalairbench.storage import load, save

DEMO = {3276359, 1100, 4937213, 5522}


def verify_windows(result, zone, duration):
    target_values = {timestamp(p["target_utc"]): p["pm25"] for p in result["predictions"]}
    issue = timestamp(result["issued_at_utc"])
    start = last_complete(issue) + timedelta(hours=2)
    end = start + timedelta(hours=12)
    args = dict(timezone=zone, start=start.astimezone(ZoneInfo(zone)), end=end.astimezone(ZoneInfo(zone)),
                duration_hours=duration, top_k=3)
    ranked = recommend(result, **args)
    assert len(ranked) == 3
    assert [s["mean_pm25"] for s in ranked] == sorted(s["mean_pm25"] for s in ranked)
    possible = []
    for hour in sorted(target_values):
        beginning = hour - timedelta(hours=1)
        finishing = beginning + timedelta(hours=duration)
        hours = [beginning + timedelta(hours=i) for i in range(1, duration+1)]
        if beginning >= max(start, issue) and finishing <= end and all(h in target_values for h in hours):
            possible.append((sum(target_values[h] for h in hours)/duration, beginning))
    for slot, (mean, beginning) in zip(ranked, sorted(possible)[:3], strict=True):
        assert timestamp(slot["start"]) == beginning and isclose(mean, slot["mean_pm25"])
        assert timestamp(slot["end"]) - beginning == timedelta(hours=duration)
        assert slot["start"] == beginning.astimezone(ZoneInfo(zone)).isoformat()
    remove = ranked[0]["end"]
    sparse = dict(result, predictions=[p for p in result["predictions"] if timestamp(p["target_utc"]) != timestamp(remove)])
    assert all(not (timestamp(s["start"]) < timestamp(remove) <= timestamp(s["end"]))
               for s in recommend(sparse, **args))
    guard = dict(args, start=issue-timedelta(hours=2))
    assert all(timestamp(s["start"]) >= issue for s in recommend(result, **guard))
    assert recommend(dict(result, status="STALE"), **args) == []
    return dict(request_start=args["start"].isoformat(), request_end=args["end"].isoformat(), timezone=zone,
                duration_hours=duration, top3=ranked, excludes_missing=True, excludes_past=True, rejects_stale=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    args = parser.parse_args()
    results, slots = {}, {}
    for s in load(args.snapshot/"stations.json"):
        if s["location_id"] not in DEMO:
            continue
        end = last_complete(utcnow())
        start = end-timedelta(hours=72)
        aq = chain(archive_rows(args.raw/"s3",s,start,end), live_rows(args.raw/"live",s))
        frame, _, _ = station_hour(s,start,end,aq,[])
        issued=utcnow()
        if last_complete(issued) != end:
            end=last_complete(issued)
            aq=chain(archive_rows(args.raw/"s3",s,start,end), live_rows(args.raw/"live",s))
            frame, _, _ = station_hour(s,start,end,aq,[])
            issued=utcnow()
        result=forecast(frame,issued,model=args.model)
        name=s["station_id"]
        results[name]=result
        if result["status"]=="OK":
            assert result["mode"]=="operational" and len(result["predictions"])==24
            assert timestamp(result["newest_pm25_received_utc"]) <= issued
            assert all(timestamp(p["target_utc"])>issued for p in result["predictions"])
            distribution=Counter(p["pm25"] for p in result["predictions"])
            result["smoke_distribution"]=dict(unique_values=len(distribution),largest_tie=max(distribution.values()),
                                              variance=pvariance(p["pm25"] for p in result["predictions"]))
            slots[name]=[verify_windows(result,s["timezone"],duration) for duration in (1,2)]
        else:
            assert result["status"] in {"STALE","UNAVAILABLE"} and result.get("reason")
            assert recommend(result,timezone=s["timezone"],start=issued,end=issued+timedelta(hours=6))==[]
            slots[name]=dict(status="rejected",reason=result["reason"])
        print(name,result["status"],result.get("newest_pm25_utc"),len(result.get("predictions",[])),flush=True)
    save(args.output/"operational_forecast.json",dict(model_sha256=sha256(args.model),stations=results))
    save(args.output/"recommendation_smoke.json",slots)
    assert "openaq-3276359-cmt8" in results and results["openaq-3276359-cmt8"]["status"] == "OK"
    assert any(s!="openaq-3276359-cmt8" and r["status"]=="OK" for s,r in results.items())


if __name__=="__main__":
    main()
