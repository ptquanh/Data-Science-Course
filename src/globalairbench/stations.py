"""Discover benchmark candidates using reference coordinates and OpenAQ metadata."""
import csv
import io
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
from pathlib import Path
import random
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .http import Http, utcnow
from .storage import save, load, write

REFERENCE = "https://huggingface.co/datasets/xuxing123/AirQualityBench/resolve/main/selected_nodes_metadata.csv"
EXPLORER = "https://explore.openaq.org/locations/"
POLLUTANTS = ("pm25", "pm10", "no2", "o3", "so2", "co")
# Boxes only stratify candidate discovery. The source country determines continent.
REGIONS = [
    ("South Asia", 5, 37, 65, 95), ("East Asia", 20, 52, 99, 147),
    ("Southeast Asia", -10, 20, 95, 132), ("West Asia", 14, 43, 33, 63),
    ("Northern Europe", 52, 72, -15, 41), ("Southern Europe", 34, 52, -12, 35),
    ("Africa", -38, 33, -20, 51), ("North America west", 25, 66, -168, -108),
    ("North America east", 18, 65, -108, -49), ("South America", -57, 12, -82, -34),
    ("Oceania", -49, -10, 113, 180),
]
CONTINENTS = {
    "Africa": "AO BJ BW BF BI CF CM CD CG CI DJ EG ER ET GA GH GM GN KE LR LS LY MA MG ML MR MU MW MZ NA NE NG RW SD SN SO SS SZ TD TG TN TZ UG ZA ZM ZW",
    "Asia": "AF AE AM AZ BD BH BN BT CN GE HK ID IL IN IQ IR JO JP KG KH KR KW KZ LA LB LK MM MN MO MY NP OM PH PK PS QA SA SG TH TJ TL TR TW UZ VN YE",
    "Europe": "AL AT BA BE BG CH CY CZ DE DK EE ES FI FR GB GR HR HU IE IS IT LT LU LV MD ME MK MT NL NO PL PT RO RS RU SE SI SK UA XK",
    "North America": "BS BZ CA CR CU DM DO GT HN HT JM MX NI PA PR SV US",
    "South America": "AR BO BR CL CO EC GY PE PY SR UY VE",
    "Oceania": "AU FJ NC NZ PG",
}
COUNTRIES = {code: area for area, codes in CONTINENTS.items() for code in codes.split()}
REUSE = {"CC BY 4.0", "CC BY 3.0", "CC0 1.0", "Public Domain", "CC BY-SA 4.0", "US Public Domain", "ODC-BY", 'UK OGL "Open Government License"'}
OBJECT = r'\$R\[\d+\]='
STRING = r'("(?:[^"\\]|\\.)*")'


def quoted(body, field):
    match = re.search(r'(?<!\w)' + field + ':' + STRING, body)
    return json.loads(match[1]) if match else None


def subobject(body, field):
    match = re.search(field + ':' + OBJECT + r'\{([^{}]*)\}', body)
    return match[1] if match else ""


def parse_explorer(body, location):
    if isinstance(body, bytes):
        body = body.decode('utf-8')
    match = re.search(r'\{id:' + str(location) + ',name:', body)
    if not match:
        raise ValueError("Explorer did not expose location metadata")
    end = re.search(r'datetimeLast:(?:' + OBJECT + r'\{[^{}]*\}|null)', body[match.start():])
    if not end:
        raise ValueError("Explorer location metadata is incomplete")
    body = body[match.start():match.start() + end.end()]
    sensors = {
        int(sensor): name for sensor, name in re.findall(
            r'\{id:(\d+),name:"(?:[^"\\]|\\.)*",parameter:' + OBJECT +
            r'\{id:\d+,name:"([^"]+)"', body)
        if name in POLLUTANTS
    }
    coordinates = subobject(body, "coordinates")
    coords = re.fullmatch(r'latitude:([\d.-]+),longitude:([\d.-]+)', coordinates)
    licenses = []
    for name, attribution, first, last in re.findall(
        r'\{id:\d+,name:' + STRING + ',attribution:(?:' + OBJECT + r'\{name:(' + STRING[1:-1] +
        r'|null),url:(?:"[^"]*"|null)\}|null),dateFrom:("[^"]*"|null),dateTo:("[^"]*"|null)\}',
        body
    ):
        licenses.append(dict(name=json.loads(name), attribution=json.loads(attribution or "null"),
                             start=json.loads(first), end=json.loads(last)))
    country = quoted(subobject(body, "country"), "code")
    city = quoted(body, "locality")
    if location == 3276359:
        city = "Ho Chi Minh City"
    return dict(location_id=location, station_id=f"openaq-{location}" + ("-cmt8" if location == 3276359 else ""),
                station_name=quoted(body, "name"), city=city, country=country,
                continent=COUNTRIES.get(country), timezone=quoted(body, "timezone"),
                latitude=float(coords[1]) if coords else None, longitude=float(coords[2]) if coords else None,
                provider=quoted(subobject(body, "provider"), "name"),
                owner=quoted(subobject(body, "owner"), "name"), licenses=licenses,
                first=quoted(subobject(body, "datetimeFirst"), "utc"),
                explorer_latest=quoted(subobject(body, "datetimeLast"), "utc"),
                is_mobile="isMobile:!0" in body, is_monitor="isMonitor:!0" in body,
                sensors=sensors, metadata_url=EXPLORER + str(location),
                metadata_fetched_at=utcnow().isoformat())


def screen(station, start, end):
    if station["is_mobile"]:
        return "mobile"
    if None in (station["latitude"], station["longitude"], station["continent"], station["provider"]):
        return "metadata_incomplete"
    if not (-90 <= station["latitude"] <= 90 and -180 <= station["longitude"] <= 180):
        return "coordinates_invalid"
    try:
        ZoneInfo(station["timezone"] or "")
    except (ValueError, ZoneInfoNotFoundError):
        return "timezone_unverified"
    if "pm25" not in station["sensors"].values():
        return "no_pm25_sensor"
    if not station["first"] or not station["explorer_latest"]:
        return "source_history_unknown"
    if date.fromisoformat(station["explorer_latest"][:10]) < start or date.fromisoformat(station["first"][:10]) >= end:
        return "no_period_overlap"
    if not any(item["name"] in REUSE for item in station["licenses"]):
        return "redistribution_unverified"
    return "eligible_metadata"


def discover(http, root, *, per_region, start, end):
    root = Path(root)
    ref = root / "reference-stations.csv"
    if not ref.is_file():
        write(ref, http.get("reference", REFERENCE))
    rows = list(csv.DictReader(io.StringIO(ref.read_text(encoding="utf-8-sig"))))
    rng = random.Random(260505854)
    rng.shuffle(rows)
    candidates = {3276359: "Vietnam demo"}
    for region, south, north, west, east in REGIONS:
        nearby = [int(row["station_id"]) for row in rows
                  if south <= float(row["lat"]) < north and west <= float(row["lon"]) < east]
        candidates.update({location: region for location in nearby[:per_region] if location not in candidates})

    def request(item):
        location, region = item
        path = root / "explorer" / f"{location}.json"
        try:
            station = load(path)
            if station is None:
                def parse(response):
                    return parse_explorer(response.content, location)
                station = http.get("explorer", EXPLORER + str(location), validate=parse)
                save(path, station)
            return dict(station, discovery_region=region, screening=screen(station, start, end))
        except (ValueError, OSError) as error:
            return dict(location_id=location, discovery_region=region, screening="metadata_error", error=str(error))

    with ThreadPoolExecutor(max_workers=10) as pool:
        result = list(pool.map(request, candidates.items()))
    print("Metadata screening:", dict(Counter(row["screening"] for row in result)), flush=True)
    return result


def shortlist(candidates, count):
    groups = {}
    eligible = [s for s in candidates if s["screening"] == "eligible_metadata"]
    for station in sorted(eligible, key=lambda s: (s["location_id"] != 3276359,
                                                   not s["is_monitor"], s["first"], s["location_id"])):
        groups.setdefault(station["continent"], []).append(station)
    selected = []
    while groups and len(selected) < count:
        for area in list(groups):
            if len(selected) == count:
                break
            selected.append(groups[area].pop(0))
            if not groups[area]:
                del groups[area]
    return selected
