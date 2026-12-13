"""Probe source access and cross-check extreme NOAA GRIB fields with ecCodes."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
import json
from time import perf_counter
from xml.etree import ElementTree

import pandas as pd
import requests

from cams_config import ads_credentials
from noaa import CACHE
from sources import ADS_PROCESS, ADS_REQUEST, MENDELEY, NS, OPENAQ
from v1_common import RAW, WORK, csv_file, json_file, load, sha256


def credentials_present():
    return ads_credentials() is not None


def probes():
    data = dict(checked_at_utc=datetime.now(timezone.utc).isoformat())
    try:
        r = requests.get(ADS_PROCESS, timeout=15)
        auth = credentials_present()
        run = None if auth else requests.post(ADS_PROCESS + "/execution", json={"inputs": ADS_REQUEST}, timeout=15)
        data["cams"] = dict(metadata_http=r.status_code, ads_credentials_configured=auth,
                            execution_http=run.status_code if run is not None else None,
                            response=run.json().get("detail") if run is not None and "json" in run.headers.get("Content-Type", "") else None)
    except requests.RequestException as error:
        data["cams"] = dict(ads_credentials_configured=credentials_present(), error=type(error).__name__)
    ref = []
    for year in (2025, 2026):
        prefix = f"records/csv.gz/locationid=7440/year={year}/"
        res = requests.get(OPENAQ, params={"list-type": "2", "prefix": prefix}, timeout=20)
        res.raise_for_status()
        xml = ElementTree.fromstring(res.content)
        assert xml.findtext("s:IsTruncated", namespaces=NS) == "false"
        keys = [node.text for node in xml.findall(".//s:Key", NS)]
        days = [k.rsplit("-", 1)[-1].split(".")[0] for k in keys]
        ref.append(dict(year=year, archive_url=res.url, listed_objects=len(keys),
                        latest=max(days, default=None),
                        core_overlap_files=sum("20250901" <= d <= "20260901" for d in days)))
    data["airnow_reference"] = ref
    r = requests.get(MENDELEY + "files", params={"version": 1, "folder_id": "root"}, timeout=20)
    r.raise_for_status()
    expected = r.json()[0]["content_details"]["sha256_hash"]
    actual = sha256(next((RAW / "healthyair").glob("*.csv")))
    assert actual == expected
    data["healthyair"] = dict(doi="10.17632/pk6tzrjks8.1", official_sha256=expected, local_sha256=actual)
    json_file(WORK / "probes_v1.json", data)
    print(data, flush=True)


def sample_fields():
    f = load("air_forecasts")
    historic = f.loc[f.station_id.str.startswith("healthyair_")]
    extreme = historic.loc[historic.pm25_forecast.gt(500)].sort_values("pm25_forecast", ascending=False)
    by_day = extreme.groupby(extreme.init_time_utc.dt.floor("D")).head(2)
    control = historic.loc[historic.station_id.eq("healthyair_2") & historic.lead_time_hours.eq(48)
                            & historic.init_time_utc.between("2021-03-02", "2021-03-12")]
    return pd.concat([extreme.head(1), by_day, control.iloc[::4]]).drop_duplicates("source_id")


def payload_for(key, archive):
    path = RAW / "noaa" / f"{key}.grib2"
    if not path.exists():
        path = WORK / "grib_probe" / path.name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        first, last = archive["start_byte"], archive["end_byte"]
        r = requests.get(archive["url"], headers={"Range": f"bytes={first}-{last}"}, timeout=(10, 30))
        assert r.status_code == 206 and r.headers["Content-Range"].startswith(f"bytes {first}-{last}/")
        tmp = path.with_suffix(".partial")
        tmp.write_bytes(r.content)
        assert sha256(tmp) == archive["payload_sha256"]
        tmp.replace(path)
    assert sha256(path) == archive["payload_sha256"]
    return path


def grib_sample(row):
    import eccodes as ec

    key = row.source_id.removeprefix("noaa-")
    archive = json.loads((CACHE / key[:6] / f"{key}.json").read_text(encoding="utf-8"))
    path = payload_for(key, archive)
    with path.open("rb") as stream:
        handle = ec.codes_grib_new_from_file(stream)
        assert handle is not None
        try:
            keys = ["discipline", "parameterCategory", "parameterNumber", "aerosolType",
                    "productDefinitionTemplateNumber", "typeOfFirstFixedSurface", "level",
                    "units", "binaryScaleFactor", "decimalScaleFactor", "referenceValue",
                    "packingType", "bitsPerValue", "dataDate", "dataTime", "forecastTime"]
            codes = {k: ec.codes_get(handle, k) for k in keys if ec.codes_is_defined(handle, k)}
            assert int(codes["aerosolType"]) == 62000 and int(codes["level"]) == 0
            assert int(codes["forecastTime"]) == row.lead_time_hours
            assert int(codes["dataDate"]) == int(row.init_time_utc.strftime("%Y%m%d"))
            assert int(codes["dataTime"]) == int(row.init_time_utc.strftime("%H%M"))
            point = ec.codes_grib_find_nearest(handle, row.grid_latitude, row.grid_longitude)[0]
            assert abs(float(point.lon)-row.grid_longitude) < 1e-5
            assert abs(float(point.lat)-row.grid_latitude) < 1e-5
            # The native local GRIB table reports ug m-3; one ug/m3 is 10^-6 g/m3.
            error = abs(float(point.value)-row.pm25_forecast)
            assert error < 0.001, (key, point.value, row.pm25_forecast, codes)
            for dx, dy in [(0, 0), (-.25, 0), (.25, 0), (.5, 0), (0, -.25), (0, .25)]:
                neighbor = ec.codes_grib_find_nearest(
                    handle, row.grid_latitude + dy, row.grid_longitude + dx
                )[0]
                yield dict(source_id=row.source_id, init_time_utc=row.init_time_utc,
                           valid_time_utc=row.valid_time_utc, lead_time_hours=row.lead_time_hours,
                           original_station=row.station_id, lat=neighbor.lat, lon=neighbor.lon,
                           decoded_ug_m3=neighbor.value, matched_original_cell=(dx == dy == 0),
                           original_gdal_ug_m3=row.pm25_forecast, original_abs_difference=error,
                           sha256=archive["payload_sha256"], decoder=ec.__version__, **codes)
        finally:
            ec.codes_release(handle)


def grib():
    timer = perf_counter()
    rows = list(sample_fields().itertuples(index=False))
    data = []
    # GRIB file transfers are parallel, but ecCodes decoding uses a single native context.
    def preload(row):
        key = row.source_id.removeprefix("noaa-")
        archive = json.loads((CACHE / key[:6] / f"{key}.json").read_text(encoding="utf-8"))
        payload_for(key, archive)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(preload, rows))
    for row in rows:
        data.extend(grib_sample(row))
    table = pd.DataFrame(data)
    csv_file(table, WORK / "grib_independent_check.csv")
    centers = table.loc[table.matched_original_cell]
    json_file(WORK / "grib_acceptance.json", dict(
        fields=len(centers), max_abs_difference=float(centers.original_abs_difference.max()),
        maximum_decoded=float(centers.decoded_ug_m3.max()), raw_units=centers.units.unique().tolist(),
        matched_centers=int(len(centers)), sampled_neighbor_cells=len(table)-len(centers),
        elapsed_s=round(perf_counter()-timer, 2),
    ))
    print(f"Independent ecCodes checks passed for {len(centers)} fields", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=["probes", "grib"])
    {"probes": probes, "grib": grib}[parser.parse_args().check]()
