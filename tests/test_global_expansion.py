from datetime import UTC, datetime, timedelta

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from globalairbench import geography
from globalairbench.global_catalog import discover_global
from globalairbench.global_queue import historical_ranges, queue_connect, split_pending_history
from globalairbench.global_release import TABLE, feature_sql, merge_month, verify_features
from globalairbench.metadata_correction import supported_license
from globalairbench.openaq import API
from globalairbench.stations import POLLUTANTS


class CatalogFixture:
    def __init__(self):
        self.calls = []

    def get(self, provider, url, *, headers, params, validate):
        assert provider == "openaq" and headers["X-API-Key"] == "test-only"
        endpoint, number = url.rsplit("/", 1)[1], params["page"]
        self.calls.append((endpoint, number))
        ids = {1: [1, 2], 2: [2, 3], 3: [4]}[number] if endpoint == "locations" else [1]
        response = {"meta": {"page": number, "limit": 2, "found": ">2"}, "results": [
            {"id": identifier, "country": {"code": "GB"}} for identifier in ids
        ]}
        return validate(type("Response", (), {"json": lambda self: response})())


def test_catalog_resume_unknown_total_and_duplicate_ids(tmp_path):
    http = CatalogFixture()
    first = discover_global(http, tmp_path, "test-only", limit=2, max_pages=1)
    assert first["locations"] == 2 and not first["location_pagination_complete"]
    http.calls.clear()
    resumed = discover_global(http, tmp_path, "test-only", limit=2)
    assert http.calls == [("locations", 2), ("locations", 3)]
    assert resumed["locations"] == 4 and resumed["duplicate_location_rows"] == 1
    assert resumed["location_pagination_complete"]
    http.calls.clear()
    assert discover_global(http, tmp_path, "test-only", limit=2) == resumed
    assert not http.calls


def test_history_queue_splitting_preserves_inclusive_utc_coverage(tmp_path):
    first = datetime(2024, 1, 1, tzinfo=UTC)
    last = first + timedelta(days=185)
    with queue_connect(tmp_path) as db:
        db.execute("INSERT INTO stations VALUES (1,'test','GB','Europe',1,'historical',0,'{}')")
        db.execute("""
            INSERT INTO tasks(location_id,phase,start_utc,end_utc,priority) VALUES(1,'P2',?,?,0)
            """, [first.isoformat(), last.isoformat()])
    db.close()
    assert split_pending_history(tmp_path) == 1
    assert split_pending_history(tmp_path) == 0
    with queue_connect(tmp_path) as db:
        records = db.execute("SELECT start_utc,end_utc FROM tasks ORDER BY start_utc").fetchall()
    db.close()
    expected = [(start.isoformat(), end.isoformat()) for start, end in historical_ranges(first, last)]
    assert [tuple(row) for row in records] == expected
    assert len(records) == 3 and records[0][0] == first.isoformat() and records[-1][1] == last.isoformat()


def test_sparse_lags_do_not_shift_across_gap_or_leak_current_hour():
    with duckdb.connect() as db:
        db.execute("""
            SET TimeZone='UTC';
            CREATE TABLE sparse AS
            SELECT 'station-a' AS station_id, TIMESTAMPTZ '2024-01-31 23:00:00+00' + value*INTERVAL '1 hour'
                AS datetime_utc, value::DOUBLE AS pm25
            FROM range(27) t(value) WHERE value<>2;
            """)
        expressions = ", ".join(f"{expr} AS {key}" for key, expr in feature_sql().items())
        db.execute(f"""CREATE VIEW {TABLE} AS SELECT *,{expressions} FROM sparse
                    WINDOW time_range AS (PARTITION BY station_id ORDER BY datetime_utc)""")
        data = db.execute(f"""SELECT pm25,pm25_lag1,pm25_lag3,pm25_rolling_mean_3h,pm25_rolling_mean_24h
                          FROM {TABLE} WHERE pm25 IN (3,6,26) ORDER BY pm25""").fetchall()
        assert data == [(3, None, 0, None, None), (6, 5, 3, 4, None), (26, 25, 23, 24, None)]
        assert verify_features(db, modulus=1) == 26


def test_geographic_correction_preserves_reported_labels(tmp_path, monkeypatch):
    pytest.importorskip("shapely")
    from shapely.geometry import box

    monkeypatch.setattr(geography, "map_units", lambda _: [
        ("US", "North America", "United States", "Country", box(-100, 20, -70, 50)),
        ("CN", "Asia", "China", "Country", box(90, 20, 119, 50)),
    ])
    source, result = tmp_path / "source.parquet", tmp_path / "audit.parquet"
    pq.write_table(pa.Table.from_pylist([
        dict(location_id=1, country="CN", continent="Asia", longitude=-80., latitude=30.),
        dict(location_id=2, country="CN", continent="Asia", longitude=-69.99, latitude=30.),
        dict(location_id=3, country="CN", continent="Asia", longitude=100., latitude=30.),
        dict(location_id=4, country="CN", continent="Asia", longitude=-65., latitude=30.),
    ]), source)
    geography.audit_geography(source, tmp_path / "unused.geojson", result)
    assert [(row["reported_country"], row["country"], row["geography_status"]) for row in pq.read_table(result).to_pylist()] == [
        ("CN", "US", "corrected_polygon"),
        ("CN", "US", "corrected_near_coast"),
        ("CN", "CN", "confirmed_polygon"),
        ("CN", "CN", "no_polygon_match"),
    ]


def test_empty_course_row_cannot_erase_live_observation_license(tmp_path):
    hour = datetime(2026, 12, 14, tzinfo=UTC)
    rows = [
        dict(station_id="test", datetime_utc=hour, data_license=None,
             pm25=None, pm25_fetched_at=None, aq_fetched_at=None),
        dict(station_id="test", datetime_utc=hour, data_license="CC BY 4.0",
             pm25=9.2, pm25_fetched_at=hour, aq_fetched_at=hour),
        dict(station_id="test", datetime_utc=hour, data_license="Discarded API revision",
             pm25=8., pm25_fetched_at=hour - timedelta(minutes=1), aq_fetched_at=hour - timedelta(minutes=1)),
        dict(station_id="test", datetime_utc=hour, data_license="CC BY-SA 4.0 | CC BY 4.0",
             pm25=None, pm25_fetched_at=None, aq_fetched_at=hour),
    ]
    for row in rows:
        row.update({f"{p}_valid": False for p in POLLUTANTS})
        row.update({f"{p}_aq_source": None for p in POLLUTANTS})
    for row in rows[1:3]:
        row.update(pm25_valid=True, pm25_aq_source="openaq_v3")
    rows[3].update(pm10_valid=True, pm10_aq_source="openaq_s3")
    schema = pa.Table.from_pylist(rows).schema
    baseline, live, output = (tmp_path / name for name in ("baseline.parquet", "live.parquet", "output.parquet"))
    pq.write_table(pa.Table.from_pylist(rows[:1], schema=schema), baseline)
    pq.write_table(pa.Table.from_pylist(rows[1:], schema=schema), live)
    with duckdb.connect() as db:
        merge_month(db, schema, [([baseline], True), ([live], False)], [], hour.isoformat(),
                    (hour + timedelta(hours=1)).isoformat(), output)
        assert db.execute("SELECT pm25, data_license FROM read_parquet(?)", [str(output)]).fetchall() == [
            (9.2, "CC BY 4.0 | CC BY-SA 4.0")]
        rows[1]["data_license"] = None
        pq.write_table(pa.Table.from_pylist(rows[1:], schema=schema), live)
        merge_month(db, schema, [([baseline], True), ([live], False)], [], hour.isoformat(),
                    (hour + timedelta(hours=1)).isoformat(), output)
        assert db.execute("SELECT pm25, data_license FROM read_parquet(?)", [str(output)]).fetchall() == [(9.2, None)]


def test_license_evidence_uses_the_local_day_of_the_measurement_interval():
    hour = datetime(2026, 12, 14, tzinfo=UTC)
    entry = dict(id=41, name="CC BY 4.0", dateFrom="2026-12-13", dateTo="2026-12-13",
                 attribution={"name": "Data owner", "url": None})
    location = dict(id=1100, timezone="America/New_York", licenses=[entry])
    frozen = dict(location, sensors=[{"id": 1974, "parameter": {"name": "pm25"}}])
    refreshed = dict(location, sensors=[{"id": 1974, "parameter": "pm25"}],
                     source={"url": f"{API}locations/1100", "http_status": 200})
    terms = dict(name="CC BY 4.0", attributionRequired=True, redistributionAllowed=True, modificationAllowed=True,
                 sourceUrl="https://creativecommons.org/licenses/by/4.0/")
    registry = {41: dict(terms, source={"url": f"{API}licenses/41", "http_status": 200})}
    row = {f"{pollutant}_valid": False for pollutant in POLLUTANTS}
    row.update(location_id=1100, station_id="openaq-1100", timezone=location["timezone"],
               pm25_valid=True, pm25_sensor_id=1974, pm25_aq_source="openaq_v3")
    result = supported_license(row, frozen, refreshed, registry, {41: terms}, hour)
    assert result["local_first_day"] == result["local_last_day"] == "2026-12-13"
    assert result["attribution"] == {"name": "Data owner", "url": None}
    refreshed["licenses"] = [dict(entry, dateFrom="2026-12-14")]
    with pytest.raises(ValueError, match="Concordant single location license unavailable"):
        supported_license(row, frozen, refreshed, registry, {41: terms}, hour)


def test_dhekelia_visualization_identity_retains_source_code():
    table = pa.Table.from_pylist([dict(country="-99", reported_country="-99", polygon_country="-99", polygon_name="Dhekelia")])
    result, = geography.add_geography_identity(table, [{"code": "-99", "name": "Dhekelia"}]).to_pylist()
    assert result["country"] == result["reported_country"] == "-99"
    assert result["geography_id"] == "territory:dhekelia"
    assert result["geography_name"] == "Dhekelia Sovereign Base Area"
    assert result["geography_type"] == "sovereign_base_area"
