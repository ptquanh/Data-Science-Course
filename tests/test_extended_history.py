from datetime import UTC, datetime, timedelta

import duckdb

from globalairbench.extended_history import available_ranges, missing_ranges
from globalairbench import global_collection
from globalairbench.global_collection import period_sensors
from globalairbench.learning_curve import FEATURES, pairs
from globalairbench.openaq import ArchiveLocationMismatch
from globalairbench.processing import licenses_at

START = datetime(2020,1,1,tzinfo=UTC)
HOUR = timedelta(hours=1)


def station():
    return dict(latitude=0.,longitude=0.,timezone="UTC",activity="historical",
                first="2019-01-01T00:00:00Z",latest="2020-02-01T00:00:00Z",
                licenses=[dict(name="CC BY 4.0",start="2020-01-01",end="2020-01-02",verified_reuse=True)])


def test_plan_respects_license_dates_and_existing_checkpoints():
    begin, end = next(available_ranges(station(), START, START+timedelta(days=3)))
    assert (begin,end) == (START+HOUR, START+timedelta(days=2))
    assert list(missing_ranges(begin,end,[(begin,begin+HOUR),(end,end)])) == [(begin+2*HOUR,end-HOUR)]
    site = dict(station(),timezone="Asia/Kolkata")
    assert licenses_at(site,datetime(2019,12,31,19,tzinfo=UTC)) is None
    assert licenses_at(site,datetime(2019,12,31,20,tzinfo=UTC)) == "CC BY 4.0"


def test_historical_sensor_has_measured_coverage_and_matches_deployment():
    site = dict(station(),selected_sensors={"pm25":54})
    row = dict(datetime_utc=START+HOUR,pollutant="pm25",value=10.,unit="ug/m3",latitude=0.,longitude=0.)
    actual = period_sensors(site,START,START+3*HOUR,[dict(row,sensor_id=19),dict(row,sensor_id=54,latitude=5.)])
    assert actual["selected_sensors"] == {"pm25":19}


def test_history_quarantines_archive_objects_with_the_wrong_location(tmp_path, monkeypatch):
    root = tmp_path / "s3"
    root.mkdir()
    monkeypatch.setattr(global_collection,"list_objects",lambda *args: [{"key":"wrong", "size":200, "etag":"etag"}])
    monkeypatch.setattr(global_collection,"cached_object",lambda *args: None)
    def reject(*args):
        raise ArchiveLocationMismatch("Expected another location")
    monkeypatch.setattr(global_collection,"fetch_object",reject)
    start = START + timedelta(days=15)
    rows, inventory, counts = global_collection.get_archive(
        None,root,dict(location_id=1100,historical_period_selection=True),start,start+HOUR,0)
    assert rows == []
    assert inventory[0]["rejected"] == "location_id_mismatch"
    assert counts["archive_rejected_objects"] == 1


def test_learning_pairs_use_exact_times_and_do_not_cross_the_frozen_split():
    with duckdb.connect() as db:
        select = ", ".join(f"v::DOUBLE AS {name}" for name in FEATURES)
        db.execute(f"""
            CREATE TABLE test_hours AS
            SELECT 'station' AS station_id,TIMESTAMPTZ '2020-01-01 00:00:00+00'+v*INTERVAL '1 hour' AS datetime_utc,
                   {select} FROM (SELECT unnest([0,1,3,6,7]) v);
        """)
        rows = db.execute("SELECT pm25,target,horizon_hours FROM (" +
                          pairs("test_hours",START+HOUR,START+7*HOUR,1) +
                          ") ORDER BY horizon_hours,pm25").fetchall()
        assert rows == []
        rows = db.execute("SELECT pm25,target,horizon_hours FROM (" +
                          pairs("test_hours",START,START+7*HOUR,1) +
                          ") ORDER BY horizon_hours,pm25").fetchall()
        assert rows == [(0.,1.,1),(0.,6.,6)]
