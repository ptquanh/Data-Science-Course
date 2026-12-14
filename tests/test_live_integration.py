"""Public integration probes. Enable with GLOBALAIRBENCH_LIVE_TEST=1."""
from datetime import timedelta
import os
from pathlib import Path

import pytest

from globalairbench.http import Http, HttpError, utcnow
from globalairbench.openaq import API, archive_rows, fetch_object, list_objects
from globalairbench.live import collect_live, openaq_key
from globalairbench.processing import last_complete, station_hour
from globalairbench.stations import EXPLORER, parse_explorer
from globalairbench.storage import save
from globalairbench.weather import live_weather, request_weather, weather_rows

pytestmark = pytest.mark.skipif(os.getenv("GLOBALAIRBENCH_LIVE_TEST") != "1", reason="Opt-in provider integration")


def test_public_sources_join_and_resume():
    root = Path(os.environ.get("GLOBALAIRBENCH_INTEGRATION_ROOT", "data/integration"))
    http = Http(Path(os.environ["GLOBALAIRBENCH_REQUEST_LOG_ROOT"]) if "GLOBALAIRBENCH_REQUEST_LOG_ROOT" in os.environ else root/"logs")
    now = utcnow()
    today = now.date()
    end = last_complete(now)
    start = end - timedelta(days=14)
    stations = []
    unverified = {}
    for location in [3276359, 5522, 1100]:
        station = http.get("explorer", EXPLORER + str(location), validate=lambda r: parse_explorer(r.content, location))
        stations.append(station)
        objects = list_objects(http, root / "s3", location, today.year, start.date(), today)
        assert objects, f"OpenAQ S3 recent objects missing for {location}"
        sample = objects[-2:]
        first_downloads = sum(fetch_object(http, root / "s3", location, obj) for obj in sample)
        assert not any(fetch_object(http, root / "s3", location, obj) for obj in sample)
        # ERA5 release delay continues as a measured join of independent sources.
        from datetime import date
        import re
        archive_day = date.fromisoformat(re.sub(r"(\d{4})(\d{2})(\d{2})", r"\1-\2-\3",
                                    sample[0]["key"].split("-")[-1][:8]))
        meteo_day = min(today - timedelta(days=6), archive_day)
        # Fetch a historical day with an actual station object as well if the sample is newer.
        available = [obj for obj in objects if meteo_day.strftime("%Y%m%d") in obj["key"]]
        for obj in available:
            fetch_object(http, root / "s3", location, obj)
        path = request_weather(http, root / "weather", [station], model="era5",
                               first=meteo_day, last=meteo_day + timedelta(days=1))
        obs = list(archive_rows(root / "s3", station, start, end))
        assert any(row["pollutant"] == "pm25" for row in obs)
        frame, stats, _ = station_hour(station, start, end, obs, list(weather_rows([path], station["station_id"])))
        unverified[station["station_id"]] = dict(latest_s3_pm25=frame.loc[frame.pm25_valid, "datetime_utc"].max().isoformat(),
                                                joined_hours=int((frame.pm25_valid & frame.temperature.notna()).sum()),
                                                s3_first_attempt_new=first_downloads, s3_repeat_new=0, qc=stats)
    assert sum(row["joined_hours"] > 0 for row in unverified.values()) >= 2
    future_paths = live_weather(http, root / "weather", stations)
    assert live_weather(http, root / "weather", stations) == future_paths
    for station in stations:
        rows = list(weather_rows(future_paths, station["station_id"]))
        assert any(row["datetime_utc"] > end.isoformat() and row["temperature"] is not None for row in rows)
    save(root / "PUBLIC_INTEGRATION.json", dict(stations=unverified, forecast_paths=future_paths, status="pass"))


def test_openaq_live_gate():
    root = Path(os.environ.get("GLOBALAIRBENCH_INTEGRATION_ROOT", "data/integration"))
    http = Http(Path(os.environ["GLOBALAIRBENCH_REQUEST_LOG_ROOT"]) if "GLOBALAIRBENCH_REQUEST_LOG_ROOT" in os.environ else root/"logs")
    station = http.get("explorer", EXPLORER + "3276359", validate=lambda r: parse_explorer(r.content, 3276359))
    if not openaq_key():
        with pytest.raises(HttpError) as error:
            http.get("openaq", API + "locations/3276359")
        assert error.value.status == 401
        save(root / "OPENAQ_INTEGRATION.json", dict(status="blocked", http_status=401, reason="OPENAQ_API_KEY missing"))
        pytest.skip("Authenticated OpenAQ live integration blocked by HTTP 401")
    status = collect_live(http, root/"live", [station])
    assert status[station["station_id"]]["status"] == "ok"
    assert status[station["station_id"]]["hours"] > 0
    save(root / "OPENAQ_INTEGRATION.json", dict(status="pass", stations=status))
