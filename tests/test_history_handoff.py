from datetime import UTC, datetime, timedelta
import gzip

import duckdb
import numpy as np

from globalairbench.final_history_checks import verify_all_features
from globalairbench.global_release import TABLE, feature_sql, preserved_observations
from globalairbench.learning_curve import FEATURES, bootstrap_weights, metrics, score
from globalairbench.offhour import ALMERIA_INVALID_VALUE, aggregate_minutes, compare_minutes, hour_end
from globalairbench.openaq import rows_from_gzip
from globalairbench.stations import POLLUTANTS


def test_time_ending_minute_aggregation_counts_unique_minutes_only():
    start = datetime(2024,5,18,tzinfo=UTC)
    station = dict(location_id=278919,latitude=40.,longitude=30.,timezone="UTC",
                   licenses=[dict(name="CC BY 4.0",start=None,end=None,verified_reuse=True)])
    def minute(value,t,sensor=20):
        return dict(datetime_utc=t,sensor_id=sensor,pollutant="pm25",value=value,unit="ug/m3",
                    latitude=40.,longitude=30.,source_key="day",aq_fetched_at="2026-12-14T00:00:00+00:00")
    inputs = [minute(i,start+timedelta(minutes=i)) for i in range(16,61)]
    inputs += [minute(18,start+timedelta(minutes=18)),minute(999,start+timedelta(minutes=17),sensor=21)]
    hours,proof,stats = aggregate_minutes(inputs,station,{20:"pm25"})
    assert len(hours) == 1 and hours[0]["value"] == 38 and hours[0]["datetime_utc"] == start+timedelta(hours=1)
    assert proof[0]["minute_count"] == 45 and not stats
    assert hour_end(start+timedelta(hours=1)) == start+timedelta(hours=1)
    conflicting = inputs + [minute(123,start+timedelta(minutes=18))]
    assert aggregate_minutes(conflicting,station,{20:"pm25"})[2]["conflicting_or_mixed_unit_hours"] == 1


def test_shifted_hourly_observation_cannot_authorize_minute_aggregation():
    parameter = dict(name="pm25",units="ug/m3")
    raw = dict(parameter=parameter,value=3,period=dict(datetimeFrom={"utc":"2024-05-16T00:30:00Z"},
                                                      datetimeTo={"utc":"2024-05-16T01:30:00Z"}))
    result = compare_minutes([raw],[],{},20)
    assert result["timestamp_offsets"] == [dict(period_seconds=3600,utc_offset_in_hour_seconds=1800,rows=1)]
    assert not result["approved"]


def test_almeria_source_exclusion_precedes_completeness_and_mean():
    start = datetime(2025,10,19,tzinfo=UTC)
    station = dict(location_id=281864,latitude=36.84,longitude=-2.46,timezone="UTC",
                   licenses=[dict(name="CC BY 4.0",start=None,end=None,verified_reuse=True)])
    rows = [dict(datetime_utc=start+timedelta(minutes=i),sensor_id=2089654,pollutant="pm25",
                 value=ALMERIA_INVALID_VALUE if i==20 else 9.,unit="ug/m3",latitude=36.84,longitude=-2.46,
                 source_key="day",aq_fetched_at="2026-12-14T00:00:00+00:00") for i in range(1,47)]
    approved = {2089654:"pm25"}
    hour, evidence, stats = aggregate_minutes(rows,station,approved)
    assert hour[0]["value"] == 9. and evidence[0]["minute_count"] == 45
    assert stats == {"physically_invalid_source_value":1}
    assert aggregate_minutes(rows[:-1],station,approved)[0] == []


def test_macro_mae_paired_skill_and_bootstrap():
    # 10 forecasts at station A have MAE 1; one forecast at B has MAE 9.
    values = np.asarray([[10.,10.,10.,40.],[1.,9.,81.,100.]])
    stats = metrics(values)
    assert stats["macro_mae"] == 5
    assert np.isclose(stats["mae"],19/11)
    assert np.isclose(stats["mse_skill_vs_persistence"],1-91/140)
    weights = bootstrap_weights(28,repeats=12)
    assert np.array_equal(weights.sum(axis=1),np.full(12,28))
    assert np.array_equal(weights,bootstrap_weights(28,repeats=12))


def test_archive_supports_historical_measurand_header():
    payload = gzip.compress(("location_id,sensors_id,location,datetime,lat,lon,measurand,units,value\n"
                             "8415,24434,Dhaka,2021-02-02T01:00:00+06:00,23.7,90.4,pm25,ug/m3,228\n").encode())
    row, = rows_from_gzip(payload,8415)
    assert (row["sensor_id"],row["pollutant"],row["value"]) == (24434,"pm25","228")


def test_score_emits_paired_intervals_and_horizon_rmse():
    class Model:
        def predict(self, frame):
            return frame["pm25"].to_numpy()+1

    columns = ",".join(f"10.0 AS {field}" for field in FEATURES)
    with duckdb.connect() as db:
        db.execute(f"""
            CREATE TABLE forecast_pairs AS
            SELECT 'site' AS station_id,'2026-07-01'::TIMESTAMPTZ+i*INTERVAL '1 day' AS origin_utc,
                   {columns}, h AS horizon_hours,12.0 AS target
            FROM range(30) AS d(i) CROSS JOIN (SELECT unnest([1,6,12,24]) AS h)
            """)
        values = score(db,"forecast_pairs",Model())
    assert values["all"]["pairs"] == 120
    assert values["all"]["macro_mae"] == 1.0
    assert values["all"]["ci95"]["mse_skill_vs_persistence"] == [.75,.75]
    assert values["24"]["rmse"] == 1.0


def test_inherited_observation_check_allows_following_feature_stream(tmp_path):
    field_sql = ", ".join(f"NULL::DOUBLE AS {field}" for field in feature_sql())
    values_sql = ", ".join(f"1.0::DOUBLE AS {p}, TRUE AS {p}_valid" for p in POLLUTANTS)
    table = tmp_path / "table"
    table.mkdir()
    with duckdb.connect() as db:
        db.execute(f"""
            SET TimeZone='UTC';
            CREATE TABLE {TABLE} AS
            SELECT 'station' AS station_id, '2026-01-01T00:00:00Z'::TIMESTAMPTZ AS datetime_utc,
                   {values_sql},{field_sql}
            """)
        db.table(TABLE).write_parquet(str(table / "source.parquet"))
        assert preserved_observations(db, tmp_path) == 0
        assert verify_all_features(db)["rows"] == 1
