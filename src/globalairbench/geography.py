"""Audit reported station geography against public cartographic map units."""
from collections import defaultdict
from math import isfinite

import pyarrow as pa
import pyarrow.parquet as pq

from .global_queue import EXTRA_REGIONS
from .stations import COUNTRIES
from .storage import load

SOURCE = "https://www.naturalearthdata.com/downloads/10m-cultural-vectors/"
BOUNDARY_CLEARANCE_DEGREES = .04
REPORTED_POLYGON_SEPARATION_DEGREES = 1
COASTAL_CLEARANCE_DEGREES = .025
DHEKELIA_ID = "territory:dhekelia"
DHEKELIA_NAME = "Dhekelia Sovereign Base Area"
SCHEMA = pa.schema([
    ("location_id", pa.int64()), ("reported_country", pa.string()), ("reported_continent", pa.string()),
    ("polygon_country", pa.string()), ("polygon_continent", pa.string()), ("polygon_name", pa.string()),
    ("country", pa.string()), ("continent", pa.string()), ("geography_status", pa.string()),
])


def add_geography_identity(table, country_records):
    names = {entry["code"]: entry["name"] for entry in country_records}
    ids, labels, types = [], [], []
    for row in table.select(["country", "polygon_country", "polygon_name"]).to_pylist():
        code = row["country"]
        if code == row["polygon_country"] == "-99" and row["polygon_name"] == "Dhekelia":
            ids.append(DHEKELIA_ID)
            labels.append(DHEKELIA_NAME)
            types.append("sovereign_base_area")
        else:
            ids.append(f"code:{code}" if code else None)
            labels.append(names.get(code) or (row["polygon_name"] if code == row["polygon_country"] else code))
            types.append("source_or_mapped_code" if code else None)
    for field, values in (("geography_id", ids), ("geography_name", labels), ("geography_type", types)):
        table = table.append_column(field, pa.array(values, type=pa.string()))
    return table


def map_units(path):
    from shapely import make_valid
    from shapely.geometry import shape

    features = []
    for feature in load(path)["features"]:
        props = feature["properties"]
        iso = props.get("ISO_A2_EH")
        if not isinstance(iso, str) or len(iso) != 2:
            if props.get("ADM0_A3") != "ESB":
                continue
            iso = "-99"  # OpenAQ uses this registry code for Dhekelia.
        if feature["geometry"] and props.get("CONTINENT"):
            features.append((iso, props["CONTINENT"], props["NAME"], props["TYPE"], make_valid(shape(feature["geometry"]))))
    if len(features) < 200:
        raise ValueError("Expected Natural Earth 1:10m map units with territory codes")
    return features


def audit_geography(catalog, polygons, output):
    from shapely import Point, STRtree

    units = map_units(polygons)
    tree = STRtree([feature[4] for feature in units])
    groups = defaultdict(list)
    for iso, _, _, _, geom in units:
        groups[iso].append(geom)
    rows = pq.read_table(catalog, columns=["location_id", "country", "continent", "latitude", "longitude"]).to_pylist()
    results = []
    for row in rows:
        code, continent = row["country"], row["continent"]
        result = dict(location_id=row["location_id"], reported_country=code, reported_continent=continent,
                      country=code, continent=continent, geography_status="no_polygon_match")
        latitude, longitude = row["latitude"], row["longitude"]
        if latitude is None or longitude is None or not (isfinite(latitude) and isfinite(longitude)):
            result["geography_status"] = "no_valid_coordinates"
            results.append(result)
            continue
        point = Point(longitude, latitude)
        hits = [units[index] for index in tree.query(point, predicate="within")]
        coastal = False
        if not hits:
            nearby = [units[index] for index in tree.query(point, predicate="dwithin", distance=COASTAL_CLEARANCE_DEGREES)]
            if nearby and len({feature[0] for feature in nearby}) == 1:
                hits = nearby
                coastal = True
        matched_codes = {feature[0] for feature in hits}
        if len(matched_codes) == 1:
            iso, polygon_region, name, category, geometry = hits[0]
            region = COUNTRIES.get(iso) or EXTRA_REGIONS.get(iso) or polygon_region
            result.update(polygon_country=iso, polygon_continent=polygon_region, polygon_name=name)
            if code == iso:
                result.update(continent=continent or region,
                              geography_status="confirmed_near_coast" if coastal else "confirmed_polygon")
            else:
                away_from_border = not coastal and geometry.boundary.distance(point) >= BOUNDARY_CLEARANCE_DEGREES
                far_from_reported = (groups[code] and all(
                    g.distance(point) >= REPORTED_POLYGON_SEPARATION_DEGREES for g in groups[code]))
                if category != "Disputed" and (away_from_border or far_from_reported):
                    result.update(country=iso, continent=region,
                                  geography_status="corrected_near_coast" if coastal else "corrected_polygon")
                else:
                    result["geography_status"] = "polygon_disagreement"
        elif hits:
            result["geography_status"] = "ambiguous_polygon"
        results.append(result)
    registry = load(catalog.with_name("countries.json")) or {"records": []}
    table = add_geography_identity(pa.Table.from_pylist(results, schema=SCHEMA), registry["records"])
    pq.write_table(table, output, compression="zstd")
