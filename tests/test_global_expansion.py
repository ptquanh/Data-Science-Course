from datetime import UTC, datetime, timedelta

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from globalairbench import geography
from globalairbench.global_catalog import discover_global
from globalairbench.global_queue import historical_ranges, queue_connect, split_pending_history
from globalairbench.global_release import TABLE, feature_sql, verify_features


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
