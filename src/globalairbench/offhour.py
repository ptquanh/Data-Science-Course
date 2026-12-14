"""Validate and aggregate documented minute streams without shifting input stamps."""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import UTC, datetime, timedelta
import gzip
import json
from math import fsum, isclose

import pandas as pd

from .global_collection import baseline_schema, save_task
from .global_queue import queue_connect
from .openaq import archive_catalog, cached_object, rows_from_gzip, timestamp
from .processing import HOUR, at_deployment, check_value, licenses_at
from .release import sha256
from .stations import POLLUTANTS
from .storage import load, save

MINUTE_LOCATIONS = (278919,278914,278918,278917,281864)
MIN_COUNT = 45
MINUTE = timedelta(minutes=1)
# The Almería S3 archive stores this value for minutes that the v3 API flags
# and returns as null. Exclude it before counting minutes for an hourly mean.
ALMERIA_INVALID_VALUE = 3.396151e37
ALMERIA_PM_SENSORS = {2089654, 2089695}


def hour_end(moment):
    # Measurements are period-ending. A minute ending at 01:00 belongs to
    # the hour that ends at 01:00; 01:01 belongs to the hour ending at 02:00.
    prior = moment - timedelta(microseconds=1)
    return prior.replace(minute=0, second=0, microsecond=0) + HOUR


def archive_rows(raw, station, low, high):
    location = station["location_id"]
    inventory, rows = [], []
    for obj in archive_catalog(raw, location, low, high):
        content = cached_object(raw, location, obj)
        if content is None:
            continue
        payload, version = content
        inventory.append(version)
        for row in rows_from_gzip(payload, location, audit=True):
            end = row["datetime_utc"]
            if isinstance(end,datetime) and low < end <= high:
                rows.append(dict(row, source_key=obj["key"], aq_fetched_at=version["fetched_at"],
                                 archive_object_modified_at=version.get("source_modified")))
    return rows, inventory


def compare_minutes(raw_api, hourly_api, s3, sensor):
    originals = defaultdict(dict)
    off = Counter()
    units = Counter()
    ends = set()
    raw_match = 0
    raw_checkable = raw_equal = 0
    samples = []
    for row in raw_api:
        period = row["period"]
        low, end = [timestamp(period[key]["utc"]) for key in ("datetimeFrom","datetimeTo")]
        unit, pollutant = row["parameter"]["units"],row["parameter"]["name"]
        duration = int((end-low).total_seconds())
        off[(duration, end.minute*60+end.second)] += 1
        units[unit] += 1
        ends.add(end)
        if len(samples) < 4:
            samples.append(row)
        if row["value"] is None or (row.get("flagInfo") or {}).get("hasFlags"):
            continue
        val, error = check_value(row["value"],unit)
        if error:
            continue
        raw_checkable += 1
        equal = (end,sensor,pollutant,unit,val) in s3
        raw_equal += int(equal)
        if duration != 60:
            continue
        originals[hour_end(end)][end] = val
        if equal:
            raw_match += 1
    matched, observed = 0, 0
    hour_samples = []
    for item in hourly_api:
        period = item["period"]
        low,end = [timestamp(period[key]["utc"]) for key in ("datetimeFrom","datetimeTo")]
        if len(hour_samples) < 4:
            hour_samples.append(item)
        counts = item.get("coverage") or {}
        mean = (item.get("summary") or {}).get("avg")
        values = list(originals.get(end, {}).values())
        if not values or mean is None or counts.get("expectedCount") != 60:
            continue
        converted, error = check_value(mean,item["parameter"]["units"])
        observed += 1
        if (not error and end-low == HOUR and end == hour_end(end) and counts.get("observedCount") == len(values)
                and isclose(fsum(values)/len(values), converted, rel_tol=1e-9, abs_tol=1e-8)):
            matched += 1
    original_count = sum(map(len,originals.values()))
    ordered = sorted(ends)
    cadence = Counter((right-left).total_seconds() for left,right in zip(ordered,ordered[1:]))
    return dict(api_raw_rows=len(raw_api),valid_minute_samples=original_count,s3_matching_samples=raw_match,
                checkable_source_samples=raw_checkable,all_s3_matches=raw_equal,
                documented_subhour=raw_checkable>=3 and raw_checkable==raw_equal and all(0<duration<3600 for duration,_ in off),
                compared_hourly=observed,matching_hourly=matched,
                approved=original_count>0 and original_count == raw_match and observed >= 3 and observed == matched
                and all(duration == 60 for duration,_ in off),
                timestamp_offsets=[dict(period_seconds=d,utc_offset_in_hour_seconds=o,rows=n)
                                   for (d,o),n in sorted(off.items())],
                native_units=dict(units), observed_cadence_seconds=dict(sorted(cadence.items())),
                raw_api_examples=samples,hourly_api_examples=hour_samples)


def aggregate_minutes(rows, station, approved, minimum=MIN_COUNT):
    groups = defaultdict(dict)
    stats = Counter()
    conflict = set()
    for row in rows:
        sensor,p = row["sensor_id"],row["pollutant"]
        if approved.get(sensor) != p:
            continue
        end = row["datetime_utc"]
        if end.second or end.microsecond:
            stats["minute_not_aligned"] += 1
            continue
        label = hour_end(end)
        if not at_deployment(row,station) or not licenses_at(station,label):
            stats["minute_outside_deployment_or_license"] += 1
            continue
        value, reason = check_value(row["value"],row["unit"])
        if reason:
            stats[reason] += 1
            continue
        if station["location_id"] == 281864 and sensor in ALMERIA_PM_SENSORS and value == ALMERIA_INVALID_VALUE:
            stats["physically_invalid_source_value"] += 1
            continue
        group = (label,sensor,p)
        existing = groups[group].get(end)
        if existing and (existing[0] != value or existing[1]["unit"] != row["unit"]):
            conflict.add(group)
        if not existing or existing[1]["aq_fetched_at"] < row["aq_fetched_at"]:
            groups[group][end] = value,row
    output, provenance = [], []
    for (label,sensor,p), values in sorted(groups.items()):
        if (label,sensor,p) in conflict or len({r["unit"] for _,r in values.values()}) != 1:
            stats["conflicting_or_mixed_unit_hours"] += 1
            continue
        if len(values) < minimum:
            stats["below_completeness_hours"] += 1
            continue
        with_receipt = max((r for _,r in values.values()),key=lambda r:r["aq_fetched_at"])
        keys = sorted({item["source_key"] for _,item in values.values()})
        output.append(dict(with_receipt,datetime_utc=label,value=fsum(v for v,_ in values.values())/len(values),
                           unit="µg/m³",source_key=" | ".join(keys),aq_source="openaq_s3_1min_mean"))
        provenance.append(dict(location_id=station["location_id"],sensor_id=sensor,pollutant=p,datetime_utc=label.isoformat(),
                               window_start_utc=(label-HOUR).isoformat(),minute_count=len(values),source_keys=keys))
    return output,provenance,dict(stats)


def profiles(root, raw, probes):
    results, approved, documented, raw_examples = [], defaultdict(dict), defaultdict(dict), []
    for path in sorted(probes.glob("*-measurements.json")):
        location,sensor = map(int,path.stem.split("-")[:2])
        original = load(path)
        hourly = load(path.with_name(path.name.replace("-measurements","-hours")))
        if not hourly or not original["results"]:
            continue
        low,high = [timestamp(original["params"][key]) for key in ("datetime_from","datetime_to")]
        entries, inventory = archive_rows(raw / "s3",{"location_id":location},low-MINUTE,high)
        samples = {}
        for row in entries:
            if row["sensor_id"] == sensor:
                value, reason = check_value(row["value"],row["unit"])
                if not reason:
                    samples[(row["datetime_utc"],sensor,row["pollutant"],row["unit"],value)] = row
        result = compare_minutes(original["results"],hourly["results"],samples,sensor)
        pollutant = original["results"][0]["parameter"]["name"]
        results.append(dict(location_id=location,sensor_id=sensor,pollutant=pollutant,
                            api_query=original["params"],api_measurements=f"https://api.openaq.org/v3/sensors/{sensor}/measurements",
                            api_hours=f"https://api.openaq.org/v3/sensors/{sensor}/hours",
                            s3_versions=[dict(key=x["key"],sha256=x["sha256"]) for x in inventory],**result))
        raw_examples.extend(dict(row,location_id=location,datetime_utc=row["datetime_utc"].isoformat())
                            for row in list(samples.values())[:4])
        if result["approved"] and location in MINUTE_LOCATIONS and pollutant in POLLUTANTS:
            approved[location][sensor] = pollutant
        if result["documented_subhour"] and pollutant in POLLUTANTS:
            documented[location][sensor] = pollutant
    report = dict(approved=dict(approved), documented_subhour_sensors=dict(documented),
                  sensor_profiles=results, minimum_distinct_minutes=MIN_COUNT,
                  method="arithmetic mean within (UTC hour start, UTC hour end], one validated minute sensor and unit")
    save(root / "offhour_audit.json",report)
    save(root / "offhour_raw_samples.json",raw_examples)
    requests = defaultdict(set)
    with gzip.open(root/"offhour_api_samples.jsonl.gz","wt",encoding="utf-8") as stream:
        for item in results:
            stem = f"{item['location_id']}-{item['sensor_id']}"
            for endpoint in ("measurements","hours"):
                source = load(probes/f"{stem}-{endpoint}.json")
                params = source["params"]
                if source.get("log"):
                    requests[source["log"]].add((item[f"api_{endpoint}"],params["datetime_from"],params["datetime_to"]))
                stream.write(json.dumps(dict(location_id=item["location_id"],sensor_id=item["sensor_id"],
                                             endpoint=endpoint,parameters=params,
                                             results=source["results"]),ensure_ascii=False)+"\n")
    with gzip.open(root/"offhour_api_requests.jsonl.gz","wt",encoding="utf-8") as out:
        for log, windows in sorted(requests.items()):
            for line in (raw/"logs"/log).read_text(encoding="utf-8").splitlines():
                entry = json.loads(line)
                params = entry.get("params") or {}
                if (entry.get("url"),params.get("datetime_from"),params.get("datetime_to")) not in windows:
                    continue
                fields = ("time","provider","url","attempt","status","bytes","outcome","remaining")
                record = {key:entry[key] for key in fields if key in entry}
                record["params"] = {key:params[key] for key in ("datetime_from","datetime_to","limit","page") if key in params}
                out.write(json.dumps(record)+"\n")
    return report


def build_aggregates(root, raw, course, report):
    schema = baseline_schema(course)
    results = []
    with closing(queue_connect(root)) as db:
        for location, approved in report["approved"].items():
            location = int(location)
            approved = {int(sensor):p for sensor,p in approved.items()}
            station = load_station(db,location)
            lower, upper = (timestamp(station[key]) for key in ("first","latest"))
            months = pd.period_range(lower.strftime("%Y-%m"),upper.strftime("%Y-%m"),freq="M")
            for month in months:
                begin = month.start_time.to_pydatetime().replace(tzinfo=UTC)
                if begin.year < 2020:
                    continue
                stop = (month+1).start_time.to_pydatetime().replace(tzinfo=UTC)-HOUR
                entries, inventory = archive_rows(raw / "s3",station,begin-HOUR,stop)
                if not inventory:
                    continue
                measured, evidence, stats = aggregate_minutes(entries,station,approved)
                target = root / "partitions" / "SUBHOUR" / f"{location}-{begin:%Y-%m}"
                valid = save_task(root,target,station,begin,stop,measured,schema,stats,inventory)
                save(target / "minute_provenance.json",evidence)
                valid["minute_provenance_sha256"] = sha256(target / "minute_provenance.json")
                save(target / "result.json",valid)
                results.append(valid)
            print(f"archived minute aggregation at {location}",flush=True)
    return results


def load_station(db, location):
    row = db.execute("SELECT payload FROM stations WHERE id=?", [location]).fetchone()
    if not row:
        raise ValueError(f"Station {location} is outside the planned acquisition scope")
    return json.loads(row[0])
