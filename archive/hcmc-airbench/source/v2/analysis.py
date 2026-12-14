"""Validate pilot support, safe spatial/temporal joins and physical compatibility."""

import argparse
import json

import numpy as np
import pandas as pd
from rasterio.io import MemoryFile

from v2.cams_pilot import decode
from v2.common import CHEM_START, CHEM_STOP, OUT, RAW, ROOT, START, STOP, cadence, csv, json_file
from v2.stations import REF_PERIOD_START, REF_PERIOD_STOP, REF_POINT

T, I = "valid_time_utc", "init_time_utc"
JOIN = ["station_id", I, T, "lead_h", "variable"]
BASE = ROOT / "releases" / "v1.2" / "parquet"
GAS_NAMES = ("o3", "no2", "so2", "co")
UTC_DTYPE = "datetime64[ns, UTC]"


def loaded(name, times=(I,T)):
    frame = pd.read_csv(OUT / name, float_precision="round_trip")
    for col in times:
        frame[col] = pd.to_datetime(frame[col], utc=True).astype(UTC_DTYPE)
    return frame


def forecast(name, start, stop):
    data = loaded(name)
    assert data[T].eq(data[I]+pd.to_timedelta(data.lead_h,unit="h")).all()
    assert data.message_sha256.str.fullmatch("[0-9a-f]{64}").all()
    assert not data.duplicated(JOIN).any()
    return data.loc[data[T].ge(start) & data[T].lt(stop)].copy()


def observation(table="air_observations"):
    data = pd.read_parquet(BASE/f"{table}.parquet")
    data[T] = data[T].astype(UTC_DTYPE)
    return data.loc[data.usable, ["station_id",T,"variable","units","value","source_id"]].rename(
        columns={"value":"observation", "units":"observation_unit", "source_id":"observation_id"})


def temporal(obs):
    a = forecast("noaa_temporal_fields.csv", START, STOP)
    b = forecast("cams_temporal_fields.csv", START, STOP)
    assert list(sorted(a[T])) == cadence(START,STOP,3) and list(sorted(b[T])) == cadence(START,STOP,1)
    assert set(a.lead_h)=={12,15,18,21} and set(b.lead_h)==set(range(12,24))
    fields = JOIN+["value","message_sha256","grid_lat","grid_lon"]
    wide = b[fields].merge(a[fields], on=JOIN, how="left", validate="one_to_one", suffixes=("_cams","_noaa"))
    wide = wide.merge(obs, on=["station_id",T,"variable"], how="left", validate="one_to_one")
    wide["same_run_pair"] = wide.value_noaa.notna()
    wide["pair_has_observation"] = wide.same_run_pair & wide.observation.notna()
    wide["cams_has_observation"] = wide.observation.notna()
    csv("temporal_paired_july2026.csv",wide.sort_values(T))
    baseline = pd.read_parquet(BASE/"paired_model_comparison.parquet")
    baseline = baseline.loc[baseline.station_id.eq("cmt8") & baseline[T].ge(START) & baseline[T].lt(STOP)]
    stats = dict(cams_hourly=len(b), noaa_3hourly=len(a), cams_hourly_labeled=int(wide.cams_has_observation.sum()),
                 shared_keys=int(wide.same_run_pair.sum()), shared_keys_labeled=int(wide.pair_has_observation.sum()),
                 v12_target_hours=int(baseline[T].nunique()), v12_pair_rows=len(baseline),
                 v12_labeled_target_hours=baseline.loc[baseline.paired_label,T].nunique(),
                 v12_labeled_pair_rows=int(baseline.paired_label.sum()))
    for source,key in (("cams","cams_hourly"),("common","shared_keys")):
        stats[f"{source}_label_fraction"] = stats[key+"_labeled"]/stats[key]
    return stats


def compare_gas_requests(main, pilot):
    fields = JOIN+["native_value","message_sha256","vertical_type","vertical_level","units","grid_lat","grid_lon"]
    joined = pilot[fields].merge(main[fields], on=JOIN, validate="one_to_one", suffixes=("_pilot","_full"))
    assert len(joined)==len(pilot)
    for col in ("vertical_type","vertical_level","units","grid_lat","grid_lon"):
        assert joined[col+"_pilot"].eq(joined[col+"_full"]).all(), col
    joined["same_message_sha256"] = joined.message_sha256_pilot.eq(joined.message_sha256_full)
    joined["absolute_native_delta"] = joined.native_value_pilot.sub(joined.native_value_full).abs()
    csv("cams_gas_request_crosscheck.csv",joined)
    return dict(station_variable_rows=len(joined), distinct_pilot_messages=joined.message_sha256_pilot.nunique(),
                identical_message_rows=int(joined.same_message_sha256.sum()),
                identical_native_value_rows=int(joined.absolute_native_delta.eq(0).sum()))


def gases(surface, optional):
    file=OUT/"cams_gases_fields.csv"
    pilot_names=("cams_gas_fast_fields.csv","cams_gas_thermo_fields.csv")
    pilot = pd.concat([forecast(name,CHEM_START,CHEM_STOP) for name in pilot_names], ignore_index=True) if all(
        (OUT/name).is_file() for name in pilot_names) else pd.DataFrame()
    crosscheck = None
    if file.is_file():
        raw = forecast(file.name, CHEM_START, CHEM_STOP)
        scope = "three-day main job"
        times = cadence(CHEM_START,CHEM_STOP,3)
        stations = surface.station_id.unique()
        assert raw.station_id.isin(stations).all()
        for _, series in raw.groupby(["station_id","variable"]):
            assert sorted(series[T])==times
        assert len(raw)==len(times)*len(stations)*(len(GAS_NAMES)+2)
        if not pilot.empty:
            crosscheck = compare_gas_requests(raw,pilot)
    elif not pilot.empty:
        raw = pilot
        scope = "one init and four common valid times"
    else:
        if not optional:
            raise FileNotFoundError(file.name)
        return pd.DataFrame(), dict(state="not_completed", converted=0)
    assert set(raw.variable)==set(GAS_NAMES)|{"temperature_137","specific_humidity_137"}
    keys = [col for col in JOIN if col!="variable"]
    thermo = raw.loc[raw.variable.isin(["temperature_137","specific_humidity_137"])]
    columns = JOIN+["value","message_sha256","hybrid_a_low","hybrid_a_high","hybrid_b_low","hybrid_b_high",
                    "vertical_level","grid_lat","grid_lon"]
    gas = raw.loc[raw.variable.isin(GAS_NAMES),columns]
    for frame, var, label, value, units in (
        (surface,"surface_pressure","surface_pressure","surface_pressure_pa","Pa"),
        (thermo,"temperature_137","temperature","temperature_137_k","K"),
        (thermo,"specific_humidity_137","humidity","specific_humidity_137","kg/kg"),
    ):
        aux = frame.loc[frame.variable.eq(var)]
        assert aux.units.eq(units).all()
        data = aux[keys+["value","message_sha256","grid_lat","grid_lon"]].rename(
            columns={"value":value,"message_sha256":label+"_message_sha256",
                     "grid_lat":"aux_lat","grid_lon":"aux_lon"})
        gas = gas.merge(data,on=keys,validate="many_to_one")
        np.testing.assert_allclose(gas[["grid_lat","grid_lon"]],gas[["aux_lat","aux_lon"]],rtol=0,atol=1e-6)
        gas = gas.drop(columns=["aux_lat","aux_lon"])
    assert len(gas)==len(raw.loc[raw.variable.isin(GAS_NAMES)]) and gas.vertical_level.eq(137).all()
    gas["coefficients"] = np.where(gas.hybrid_b_low.notna(),"GRIB PV","ECMWF documented L137 rows 136/137")
    for name, standard in dict(hybrid_a_low=0.,hybrid_a_high=0.,hybrid_b_low=.997630,hybrid_b_high=1.).items():
        assert (gas[name].dropna()-standard).abs().lt(1e-5).all()
        gas[name] = gas[name].fillna(standard)
    assert gas.surface_pressure_pa.between(90000,110000).all()
    assert gas.temperature_137_k.between(270,330).all() and gas.specific_humidity_137.between(0,.04).all()
    gas["pressure_pa_137"] = (
        gas.hybrid_a_low+gas.hybrid_a_high+(gas.hybrid_b_low+gas.hybrid_b_high)*gas.surface_pressure_pa)/2
    gas["air_density_kg_m3"] = gas.pressure_pa_137/(287.05*gas.temperature_137_k*(1+.6078*gas.specific_humidity_137))
    gas.rename(columns={"value":"original_kg_kg"},inplace=True)
    gas["conversion_qc"] = np.where(gas.original_kg_kg.ge(0),"accepted","negative_mixing_ratio")
    gas["value"] = gas.original_kg_kg.where(gas.original_kg_kg.ge(0))*gas.air_density_kg_m3*1e9
    gas["source"] = "CAMS"
    gas["units"] = "ug/m3"
    gas["semantics"] = "derived_CAMS_lowest_model_layer_vs_surface_proxy"
    csv("derived_cams_gas_concentrations.csv",gas)
    return gas, dict(state="complete", scope=scope, converted=int(gas.value.notna().sum()), rows=len(gas),
                     coefficient_source=gas.coefficients.value_counts().to_dict(),
                     hours=int(gas[T].nunique()), stations=int(gas.station_id.nunique()), request_crosscheck=crosscheck)


def pm10_cmt8():
    dates = START+pd.Timedelta(days=14), START+pd.Timedelta(days=17)
    a = forecast("noaa_modern_pm10_fields.csv",*dates)
    b = forecast("cams_modern_pm10_fields.csv",*dates)
    assert len(a)==len(b)==24 and a.units.eq("ug/m3").all() and b.units.eq("ug/m3").all()
    ag = loaded("airgradient_history_sample.csv",times=("timebucket_utc",))
    ag = ag.loc[ag.variable.eq("pm10") & ag.bucket.eq("1h") & ag.value.notna()].copy()
    ag["station_id"] = "cmt8"
    ag.rename(columns={"timebucket_utc":T,"value":"observation","object_sha256":"observation_id"},inplace=True)
    ag["observation_unit"] = "AirGradient PM10 ug/m3"
    ag["observation_bucket_definition"] = "API bucket timestamp; alternate end-of-bucket sensitivity supplied"
    fields = ["station_id",T,"variable","observation","observation_unit","observation_bucket_definition","observation_id"]
    results = []
    for shift in (0,1):
        current = ag[fields].assign(valid_time_utc=ag[T]+pd.Timedelta(hours=shift))
        both = pd.concat([f.merge(current, on=["station_id",T,"variable"],how="left",validate="one_to_one")
                          for f in (a,b)],ignore_index=True)
        both["semantics"] = "PM10_station_vs_surface_forecast_exploratory"
        both["ag_bucket_anchor_shift_h"] = shift
        results.append(both)
    return pd.concat(results,ignore_index=True)


def paired_cases(obs, optional):
    a = forecast("noaa_multiple_fields.csv",CHEM_START,CHEM_STOP)
    b = forecast("cams_surface_fields.csv",CHEM_START,CHEM_STOP)
    gas, status = gases(b, optional)
    if (OUT/"cams_gas_fast_fields.csv").is_file():
        native = forecast("cams_gas_fast_fields.csv",CHEM_START,CHEM_STOP)
        assert native.units.eq("kg/kg").all() and native.vertical_level.eq(137).all() and set(native.variable)==set(GAS_NAMES)
        native = native.merge(obs,on=["station_id",T,"variable"],how="left",validate="many_to_one")
        native["physical_concentration_evaluation"] = False
        csv("gas_native_unit_alignment.csv",native)
        status["native_aligned_station_rows"] = len(native)
        status["native_rows_with_measurement"] = int(native.observation.notna().sum())
    for data in (a,b):
        assert data.groupby("variable").size().eq(144).all()
    test = pd.concat([a.loc[a.variable.eq("pm25")],b.loc[b.variable.eq("pm25")]],ignore_index=True)
    test["semantics"] = "PM2.5_station_vs_surface_forecast"
    if not gas.empty:
        test = pd.concat([test,gas],ignore_index=True)
    test = test.merge(obs,on=["station_id",T,"variable"],how="left",validate="many_to_one")
    weather = observation("weather_observations").query("station_id=='vvts' and variable=='temperature'")
    weather["variable"] = "temperature_2m"
    data = pd.DataFrame(decode(RAW/"cams"/"surface.grib",{"vvts":(10.8167,106.6667)}))
    for col in (I,T):
        data[col] = pd.to_datetime(data[col],utc=True).astype(UTC_DTYPE)
    data = data.loc[data.variable.eq("temperature_2m") & data[T].ge(CHEM_START) & data[T].lt(CHEM_STOP)]
    data = data.merge(weather,on=["station_id",T,"variable"],how="left",validate="one_to_one")
    data["semantics"] = "temperature_2m_forecast_vs_VVTS_METAR"
    output = pd.concat([test,pm10_cmt8(),data],ignore_index=True)
    csv("multi_pollutant_forecast_observation.csv",output)
    summary = output.assign(ag_bucket_anchor_shift_h=output.ag_bucket_anchor_shift_h.fillna(-99)).groupby(
        ["variable","source","semantics","ag_bucket_anchor_shift_h"],as_index=False).agg(
            candidates=("value","size"), forecast_values=("value","count"), observation_values=("observation","count"))
    output["usable_pair"] = output.value.notna() & output.observation.notna()
    for name, data in output.groupby(["variable","source"]):
        assert not data.dropna(subset=["ag_bucket_anchor_shift_h"]).duplicated(JOIN+["ag_bucket_anchor_shift_h"]).any()
    joined = output.assign(ag_bucket_anchor_shift_h=output.ag_bucket_anchor_shift_h.fillna(-99)).groupby(
        ["variable","source","semantics","ag_bucket_anchor_shift_h"],as_index=False).usable_pair.sum()
    cols=list(joined.columns[:-1])
    summary = summary.merge(joined,on=cols,validate="one_to_one")
    csv("multi_pollutant_join_summary.csv",summary)

    fields=JOIN+["value","message_sha256","grid_lat","grid_lon"]
    for var,label,requirement in (("aod550","aod_forecast_overlap","column AOD near 550 nm; no point AOD label"),
                                  ("pm10","healthyair_pm10_forecasts","surface PM10; no verified HealthyAir PM10 label")):
        wide = a.loc[a.variable.eq(var),fields].merge(b.loc[b.variable.eq(var),fields],on=JOIN,validate="one_to_one",
                                                      suffixes=("_noaa","_cams"))
        assert len(wide)==144
        wide["semantics"] = requirement
        csv(f"{label}.csv",wide)
    return status, summary.to_dict("records")


def reference_overlap():
    data=loaded("openaq_consulate_reference_sample.csv",times=(T,))
    epa=loaded("epa_reference_sample.csv",times=(T,))
    old = data.loc[data[T].lt(REF_PERIOD_START)].merge(epa, on=T, validate="one_to_one",suffixes=("_openaq","_epa"))
    old["values_equal"] = old.value_openaq.eq(old.value_epa)
    csv("reference_historical_alias_overlap.csv",old)
    candidate = data.loc[data[T].ge(REF_PERIOD_START) & data[T].lt(REF_PERIOD_STOP)]
    obs = observation()
    overlap = candidate.merge(obs.loc[obs.station_id.eq("cmt8") & obs.variable.eq("pm25"),[T,"observation"]],
                              on=T,how="inner",validate="one_to_one")
    overlap["usable_reference"] = overlap.usable
    csv("reference_cmt8_overlap.csv",overlap)
    latest = sorted((RAW/"noaa"/"multiple").glob("*/pm25.grib2"))[0]
    with MemoryFile(latest.read_bytes()) as f, f.open() as grid:
        cells = {name:list(reversed(grid.xy(*grid.index(lon,lat)))) for name,(lat,lon) in
                 {"us_consulate_hcmc":REF_POINT,"cmt8":(10.78533,106.67029)}.items()}
    cams = decode(RAW/"cams"/"surface.grib",{"us_consulate_hcmc":REF_POINT,"cmt8":(10.78533,106.67029)})
    cams_cells = {r["station_id"]: [r["grid_lat"],r["grid_lon"]] for r in cams}
    assert cells["us_consulate_hcmc"]==cells["cmt8"] and cams_cells["us_consulate_hcmc"]==cams_cells["cmt8"]
    csv("station_alias_decisions.csv",[
        dict(feed_a="OpenAQ 3276359",feed_b="AirGradient 860",physical_group="cmt8",
             decision="same physical point",evidence="same precise coordinates, name, owner/instrument and correlated history"),
        dict(feed_a="OpenAQ 7440",feed_b="EPA HC1010001",physical_group="us_consulate_hcmc",
             decision="same physical point in historical pilot",
             evidence=f"same consulate coordinates and {int(old.values_equal.sum())}/{len(old)} equal PM2.5 values"),
        dict(feed_a="OpenAQ 2446",feed_b="OpenAQ 7440",physical_group="provisional_consulate_alias",
             decision="exclude from independent station count; device identity unresolved",
             evidence="nearby coordinates, site name and adjacent time ranges; equipment crosswalk missing"),
        dict(feed_a="VN Air",feed_b="CEM/EnviSoft",physical_group="unknown_station_aliases",
             decision="exclude duplicates until station crosswalk is available",
             evidence="official VN Air provider describes relay of national/local monitoring network"),
    ])
    return dict(pilot_overlap_rows=len(overlap),usable_reference_overlap_rows=int(overlap.usable.sum()),
                historical_matched_2021=len(old),historical_equal=int(old.values_equal.sum()),
                noaa_reference_cells=cells,cams_reference_cells=cams_cells)


def matrix(status):
    gas="derived verified as lowest model layer" if status["state"]=="complete" else "ADS model-level request lacks validated pilot"
    rows=[
        ("PM2.5","CMT8 (OpenAQ/AirGradient), HealthyAir, EPA historical","PMTF surface","PM2.5 surface","exact-key pairs with hourly observations","feasible"),
        ("PM10","AirGradient CMT8 hourly; HealthyAir TSP is a separate variable","PMTC surface total <10 µm","PM10 surface","CMT8 exact-hour exploratory pairs; optical calibration and bucket semantics need confirmation","feasible"),
        ("O3","HealthyAir surface sensor, ug/m3","No compatible field verified in GEFS-Aerosols 2D inventory","3D mass mixing ratio",gas,"needs_evidence"),
        ("NO2","HealthyAir surface sensor, ug/m3","No compatible field verified in the tested NOAA product","3D mass mixing ratio",gas,"needs_evidence"),
        ("SO2","HealthyAir surface sensor, ug/m3","SO2 aerosol model context is not a verified compatible gas field here","3D mass mixing ratio",gas,"needs_evidence"),
        ("CO","HealthyAir surface sensor, ug/m3","No compatible field verified in the tested NOAA product","3D mass mixing ratio",gas,"needs_evidence"),
        ("AOD near 550 nm","No colocated ground optical depth verified in pilot; satellite/AERONET separate", "Total column AOTK, wavelength bin 545–565 nm","Total column AOD at 550 nm","forecast–forecast only; PM mass cannot validate AOD","needs_evidence"),
        ("Air temperature","IEM VVTS METAR; HealthyAir and CMT8 sensor temperatures","GEFS sfc meteorology is a separate product, not tested","2m temperature verified","2m T–VVTS pilot","feasible"),
        ("Relative humidity","IEM VVTS, HealthyAir and CMT8","GEFS meteorology is a separate product, not tested","2m temperature/dewpoint in catalogue; relative humidity from a documented compatible derivation","RH pilot requires jointly acquired T and dewpoint; pressure/model levels differ","needs_evidence"),
        ("Wind speed and direction","IEM VVTS METAR wind with missing direction flags","GEFS meteorology is a separate product, not tested","10m U/V in ADS form","speed/direction derived from vector components; check METAR time and averaging","needs_evidence"),
        ("Atmospheric pressure","IEM VVTS altimeter and MSLP fields, sensor-dependent coverage","GEFS meteorology is a separate product, not tested","surface pressure acquired; mean sea-level pressure in form","surface pressure is an auxiliary field; match pressure definition before scoring","needs_evidence"),
        ("Precipitation and visibility","IEM VVTS METAR channels; trace flag and offset conventions","Other GEFS product required; untested","total precipitation and visibility in form","accumulation differences and units require separate pilot","needs_evidence"),
        ("AQI/TSP","AQI is derived; HealthyAir TSP total suspended particles","none treated as AQI/TSP","none treated as AQI/TSP","no PM10 or concentration substitution","not_feasible"),
    ]
    csv("pollutant_availability_matrix.csv",pd.DataFrame(rows,columns=["variable","measurement","noaa_forecast",
        "cams_forecast","derivation_or_pilot","status"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-pending-gases",action="store_true")
    args=parser.parse_args()
    obs=observation()
    weather_gas, results=paired_cases(obs,args.allow_pending_gases)
    matrix(weather_gas)
    stats=dict(temporal=temporal(obs),multi=results,gases=weather_gas,reference=reference_overlap())
    json_file(OUT/"pilot_join_audit.json",stats)
    print(json.dumps(stats,indent=2),flush=True)
