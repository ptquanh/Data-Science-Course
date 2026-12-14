from datetime import UTC, datetime, timedelta
import gzip
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from requests import RequestException

from globalairbench.forecast import forecast, station_frame
from globalairbench.http import Budget, Http
from globalairbench.live import collect_live_station, merge_hours
from globalairbench.openaq import (
    cached_object, fetch_object, hourly_row, list_objects, paginate, rows_from_gzip, timestamp,
)
from globalairbench.processing import conversion, freshness, last_complete, station_hour
from globalairbench.recommendation import offline_scores, recommend
from globalairbench.release import check_release, release_data
from globalairbench.storage import load, save, write
from globalairbench.weather import FIELDS, missing_days, parse_weather, weight

START = datetime(2024, 11, 3, 4, tzinfo=UTC)
HOUR = timedelta(hours=1)
STATION = dict(location_id=42, station_id="openaq-42", station_name="Unit Test Station", city=None,
               country="US", continent="North America", timezone="America/New_York", latitude=40,
               longitude=-74, provider="Unit Test Provider", owner=None, sensors={"5": "pm25", "6": "pm25"},
               licenses=[dict(name="CC BY 4.0", start="2024-01-01", end=None)], metadata_url="https://example.invalid")


def response(status=200, payload=None, headers=None):
    item = SimpleNamespace(status_code=status, headers=headers or {}, content=json.dumps(payload).encode())
    item.json = lambda: payload
    return item


def observation(i, value=10, sensor=5, **kwargs):
    hour = START + i*HOUR
    return dict(dict(datetime_utc=hour, pollutant="pm25", value=value, sensor_id=sensor, unit="µg/m³",
                     latitude=40, longitude=-74, aq_source="openaq_s3", source_key="fixture.gz",
                     aq_fetched_at=(hour + timedelta(minutes=5)).isoformat()), **kwargs)


def test_retry_pagination_and_budget(tmp_path):
    page1 = dict(meta={"found": 3}, results=[1, 2])
    page2 = dict(meta={"found": 3}, results=[3])
    requests = iter([response(429, headers={"Retry-After": "3"}), response(503), response(payload=page1),
                     response(payload=page2)])
    waits = []
    http = Http(tmp_path, pause=waits.append, transport=lambda *args, **kwargs: next(requests))
    assert list(paginate(http, "sensors/5/hours", {}, "fixture-key", limit=2)) == [1, 2, 3]
    assert waits == [3, 2]
    assert "fixture-key" not in http.log.read_text()
    assert [json.loads(line)["status"] for line in http.log.read_text().splitlines()] == [429, 503, 200, 200]


def test_persistent_rate_limit(tmp_path):
    now = [0]
    pause = lambda value: now.__setitem__(0, now[0]+value)
    ledger = tmp_path / "ledger.json"
    for budget in (Budget([(60, 2)], ledger, lambda: now[0], pause),
                   Budget([(60, 2)], ledger, lambda: now[0], pause)):
        budget.reserve(2)
    assert now[0] == 60


def test_empty_invalid_or_network_retry(tmp_path):
    events = iter([RequestException(), response(payload={"results": None}), response(payload={"meta": {}, "results": []})])
    def get(*args, **kwargs):
        item = next(events)
        if isinstance(item, Exception):
            raise item
        return item
    http = Http(tmp_path, pause=lambda value: None, transport=get)
    assert list(paginate(http, "locations", {}, "fixture-key")) == []


def test_s3_pagination_and_verified_resume(tmp_path):
    import hashlib
    body = gzip.compress(
        "location_id,sensors_id,location,datetime,lat,lon,parameter,units,value\n"
        "42,5,test,2024-11-03T01:00:00-04:00,40,-74,pm25,µg/m³,12\n".encode("utf8")
    )
    stamp = START.date()
    key = f"records/csv.gz/locationid=42/year=2024/month=11/location-42-{stamp:%Y%m%d}.csv.gz"
    etag = hashlib.md5(body, usedforsecurity=False).hexdigest()
    objects = f"<Contents><Key>{key}</Key><ETag>\"{etag}\"</ETag><Size>{len(body)}</Size></Contents>"
    xml = '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">{}</ListBucketResult>'
    first = xml.format("<IsTruncated>true</IsTruncated><NextContinuationToken>token</NextContinuationToken>")
    second = xml.format("<IsTruncated>false</IsTruncated>"+objects)
    replies = iter([first.encode(), second.encode(), body[:-2], body])
    http = Http(tmp_path/"logs", pause=lambda value: None, transport=lambda *a, **k: SimpleNamespace(
        status_code=200, headers={}, content=next(replies)
    ))
    indexed = list_objects(http, tmp_path, 42, 2024, stamp, stamp)
    assert indexed == list_objects(http, tmp_path, 42, 2024, stamp, stamp)
    assert fetch_object(http, tmp_path, 42, indexed[0]) is True
    assert fetch_object(http, tmp_path, 42, indexed[0]) is False
    stored, marker = cached_object(tmp_path, 42, indexed[0])
    assert stored == body and marker["sha256"] == hashlib.sha256(body).hexdigest()
    assert next(rows_from_gzip(stored, 42))["datetime_utc"] == START+HOUR
    with pytest.raises(ValueError, match="truncated"):
        list(rows_from_gzip(body[:-2], 42))


def test_api_timestamp_and_upsert_keeps_distinct_hours():
    end = START + HOUR
    source = {"period": {"datetimeFrom": {"utc": START.isoformat()}, "datetimeTo": {"utc": end.isoformat()}},
              "parameter": {"name": "pm25", "units": "µg/m³"}, "value": 12}
    row = hourly_row(source, 5, STATION)
    revised = merge_hours([], [row], "2024-11-03T06:00:00+00:00")
    assert revised == merge_hours(revised, [row], "2024-11-03T07:00:00+00:00")
    corrected = dict(row, value=13)
    late = dict(row, datetime_utc=START.isoformat())
    merged = merge_hours(revised, [corrected, late], "2024-11-03T07:00:00+00:00")
    assert [v["value"] for v in merged] == [12, 13]
    with pytest.raises(ValueError):
        timestamp("2024-11-03T06:00:00")


def test_units_masks_deployment_dst_and_no_leakage():
    assert conversion("1", "mg/m³") == 1000
    for value, unit in [(3, "ppb"), (-1, "µg/m³"), ("inf", "µg/m³")]:
        assert pd.isna(conversion(value, unit))
    aq = [observation(1, 5), observation(0, 2), observation(1, 100, sensor=6), observation(4, 8),
          observation(3, -1), observation(2, 20, longitude=-73), observation(6, 1200),
          observation(1, 6, aq_source="openaq_v3")]
    weather = [dict(datetime_utc=(START+HOUR).isoformat(), temperature=18., weather_model="era5",
                    weather_product="reanalysis", weather_fetched_at=START.isoformat())]
    frame, qc, sensors = station_hour(STATION, START, START+10*HOUR, aq, weather)
    assert frame.local_hour.iloc[:4].tolist() == [0, 1, 1, 2]
    assert frame.pm25.iloc[1] == 5 and frame.temperature.iloc[1] == 18.
    assert frame.pm25_lag3.iloc[4] == 5 and pd.isna(frame.pm25_lag1.iloc[4])
    assert pd.isna(frame.pm25_rolling_mean_3h.iloc[4])
    assert frame.pm25.iloc[6] == 1200 and frame.qc_flag.iloc[6] & 16
    assert qc["outside_deployment"] == qc["s3_api_overlap"] == qc["s3_api_conflict"] == 1
    assert sensors["pm25"] == 5
    assert freshness(frame, START+7*HOUR)["status"] == "FRESH"
    assert freshness(frame, START+10*HOUR)["status"] == "DELAYED"
    assert freshness(frame, START+32*HOUR)["status"] == "STALE"


def test_atomic_verification_and_frozen_release(tmp_path, monkeypatch):
    import globalairbench.storage as storage
    import globalairbench.release as release
    path = tmp_path/"atomic.json"
    save(path, {"old": True})
    with monkeypatch.context() as patch:
        def fail(*args):
            raise OSError("test failure")
        patch.setattr(storage, "promote", fail)
        with pytest.raises(OSError):
            write(path, b"new")
    assert load(path) == {"old": True}
    monkeypatch.setattr(release, "archive_rows", lambda *args: iter([observation(1)]))
    snapshot = tmp_path/"snapshot"
    end = START+HOUR
    release_data(snapshot, tmp_path/"raw", [STATION], [dict(STATION, screening="eligible_metadata")],
                 [], START, end, minimum=0)
    assert check_release(snapshot) == {"verified": True, "rows": 2, "valid_pm25": 1}
    stored = station_frame(snapshot, STATION["station_id"])
    assert forecast(stored, end + timedelta(minutes=5))["status"] == "OK"
    with pytest.raises(FileExistsError):
        release_data(snapshot, tmp_path/"raw", [STATION], [], [], START, end, minimum=0)


def test_forecast_and_recommendation_issuance_guard():
    end = START+6*HOUR
    issued = end+timedelta(minutes=20)
    frame, _, _ = station_hour(STATION, START, end, [observation(i, i*2) for i in range(7)], [])
    result = forecast(frame, issued)
    assert result["status"] == "OK" and len(result["predictions"]) == 24
    assert last_complete(issued) == end
    assert all(timestamp(item["target_utc"]) > issued for item in result["predictions"])
    slots = recommend(result, timezone=STATION["timezone"], start=issued, end=issued+10*HOUR, duration_hours=2)
    assert len(slots) == 3 and timestamp(slots[0]["end"]) - timestamp(slots[0]["start"]) == 2*HOUR
    assert recommend(result, timezone=STATION["timezone"], start=issued, end=issued+10*HOUR, max_wind_speed=3) == []
    assert forecast(frame, issued+4*HOUR)["status"] == "STALE"
    assert forecast(frame.drop(columns="pm25_lag1"), issued)["status"] == "UNAVAILABLE"
    frame["aq_fetched_at"] = issued+HOUR
    assert forecast(frame, issued)["status"] == "OK"
    frame["pm25_fetched_at"] = issued+HOUR
    assert forecast(frame, issued)["status"] == "UNAVAILABLE"
    assert forecast(frame.drop(columns="pm25_fetched_at"), issued)["status"] == "UNAVAILABLE"


def test_open_meteo_units_counts_and_coordinate_validation():
    fields = dict(time=["2024-01-01T00:00"], temperature_2m=[13])
    data = dict(latitude=40, longitude=-74, utc_offset_seconds=0,
                hourly_units={"temperature_2m": FIELDS["temperature_2m"][1], "time": "iso8601"}, hourly=fields)
    assert weight(2, 15, 28) == 6
    assert parse_weather(response(payload=data), [STATION], ["temperature_2m"]) == [data]
    with pytest.raises(ValueError, match="coordinate"):
        parse_weather(response(payload=dict(data, longitude=-75)), [STATION], ["temperature_2m"])
    with pytest.raises(ValueError, match="series or units"):
        parse_weather(response(payload=dict(data, hourly_units={"time": "iso8601"})), [STATION], ["temperature_2m"])


def test_weather_checkpoint_limits_incremental_gaps():
    day = START.date()
    tail = day + timedelta(days=4)
    assert list(missing_days(day, tail, [(day - timedelta(days=3), day + timedelta(days=2))])) == [
        (day + timedelta(days=3), tail)
    ]


def test_open_aq_retains_raw_corrections(tmp_path):
    from globalairbench.live import utcnow
    end = last_complete(utcnow())
    coordinates = {"latitude": STATION["latitude"], "longitude": STATION["longitude"]}
    location = dict(id=42, isMobile=False, coordinates=coordinates)
    sensor = dict(id=5, parameter={"name": "pm25"})
    period = dict(datetimeFrom={"utc": (end - HOUR).isoformat()}, datetimeTo={"utc": end.isoformat()})
    reply = {"value": 9, "period": period, "parameter": {"name": "pm25", "units": "ug/m3"}}

    def get(url, **kwargs):
        if url.endswith("locations/42"):
            items = [location]
        elif url.endswith("locations/42/sensors"):
            items = [sensor]
        elif url.endswith("locations/42/latest"):
            items = []
        else:
            items = [reply]
        return response(payload={"meta": {"found": len(items)}, "results": items})

    http = Http(tmp_path / "logs", transport=get)
    raw = tmp_path / "live"
    assert collect_live_station(http, raw, STATION, "fixture", end, 72)["changed"] == 1
    assert collect_live_station(http, raw, STATION, "fixture", end, 72)["changed"] == 0
    reply["value"] = 12
    assert collect_live_station(http, raw, STATION, "fixture", end, 72, refresh=True)["changed"] == 1
    evidence = [load(path)["response"][0]["value"] for path in (raw / "42" / "responses" / "5").glob("*.json")]
    assert sorted(evidence) == [9, 12]
    assert load(raw / "42" / "sensor-5.json")[0]["value"] == 12

def test_no_fixed_watermark_ceiling_and_frozen_sensor():
    from globalairbench.live import query_windows
    end = START + timedelta(days=45)
    windows = list(query_windows(end, 72, START, end))
    assert windows[0][0] < START and windows[-1][1] == end
    assert len(windows) > 6
    assert all(last-first < timedelta(days=7) for first,last in windows)
    assert all(left[1]+HOUR == right[0] for left,right in zip(windows,windows[1:]))
    frame, _, sensors = station_hour(dict(STATION, selected_sensors={"pm25": 6}), START, START+HOUR,
                                     [observation(0, 2),observation(1, 3),observation(1, 17, sensor=6)], [])
    assert sensors == {"pm25": 6}
    assert pd.isna(frame.pm25.iloc[0]) and frame.pm25.iloc[1] == 17

def test_fractional_local_offsets_are_not_rounded_into_utc_hours():
    for zone, offset in (("Asia/Kolkata", "+05:30"), ("Asia/Kathmandu", "+05:45")):
        station=dict(STATION, timezone=zone, selected_sensors={"pm25": 5})
        notice=observation(0,8,datetime_utc=f"2024-11-03T10:00:00{offset}")
        frame, counts, _=station_hour(station,START,START+HOUR,[notice],[])
        assert counts["off_utc_hour"] == 1
        assert not frame.pm25_valid.any()

def test_recommendation_baselines_can_select_outside_top_k():
    issued = START
    hours = [issued + h*HOUR for h in range(1,4)]
    result = dict(status="OK", issued_at_utc=issued.isoformat(), station_id="test",
                  observation_age_hours=1, model_version="test",
                  predictions=[dict(target_utc=hour.isoformat(),pm25=predicted)
                               for hour,predicted in zip(hours,(50,30,10))])
    window = dict(timezone="UTC",start=issued,end=hours[-1])
    assert recommend(result,top_k=1,**window)[0]["end"]==hours[-1].isoformat()
    scores = offline_scores(result,dict(zip(hours,(11,22,33))),
                            dict(zip(hours,(30,10,20))),seed=1,**window)
    assert scores == {"recommendation":33,"earliest":11,"random":33,"historical_pattern":22}
