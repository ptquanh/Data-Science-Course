"""OpenAQ AWS daily files and API v3 hourly readings."""
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, date, datetime, timedelta
import gzip
import hashlib
import io
from pathlib import Path
import re
from urllib.parse import quote
import xml.etree.ElementTree as ET

from .http import NonRetryableResponse, utcnow
from .stations import POLLUTANTS
from .storage import identity, load, save, write

BUCKET = "https://openaq-data-archive.s3.amazonaws.com/"
API = "https://api.openaq.org/v3/"
PREFIX = "records/csv.gz/locationid={location}/year={year}/"
REQUIRED = {"location_id", "location", "datetime", "lat", "lon", "value"}


class ArchiveLocationMismatch(NonRetryableResponse):
    """The published object belongs to a different location than its S3 key."""


def timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("OpenAQ timestamp is missing its offset")
    return parsed.astimezone(UTC)


def rows_from_gzip(payload, location, *, audit=False):
    try:
        data = gzip.decompress(payload).decode("utf-8-sig")
    except (OSError, EOFError) as error:
        raise ValueError("Invalid or truncated OpenAQ gzip") from error
    reader = csv.DictReader(io.StringIO(data))
    fields = set(reader.fieldnames or [])
    sensor = next((item for item in ("sensor_id", "sensors_id") if item in fields), None)
    unit = next((item for item in ("unit", "units") if item in fields), None)
    parameter = next((item for item in ("parameter", "measurand") if item in fields), None)
    if not REQUIRED <= fields or not sensor or not unit or not parameter:
        raise ValueError("Unexpected OpenAQ CSV fields")
    for row in reader:
        if None in row or any(row[key] is None for key in REQUIRED | {sensor, unit, parameter}):
            raise ValueError("Incomplete OpenAQ CSV row")
        if row["location_id"] != str(location):
            raise ArchiveLocationMismatch("S3 object contains a mismatched location")
        if row[parameter] in POLLUTANTS:
            try:
                measured = timestamp(row["datetime"])
            except ValueError:
                if not audit:
                    raise
                measured = row["datetime"]
            yield dict(datetime_utc=measured, native_timestamp=row["datetime"], pollutant=row[parameter],
                       sensor_id=int(row[sensor]), value=row["value"], unit=row[unit],
                       latitude=row["lat"], longitude=row["lon"], source_location=row["location"])


def list_page(response):
    try:
        root = ET.fromstring(response.content)
        if not root.tag.endswith("}ListBucketResult"):
            raise ValueError("Unexpected S3 listing root")
        objects = [dict(key=node.findtext("{*}Key"), etag=node.findtext("{*}ETag"),
                        size=int(node.findtext("{*}Size")), source_modified=node.findtext("{*}LastModified"))
                   for node in root.findall("{*}Contents")]
        if any(not item["key"] or not item["etag"] or item["size"] < 0 for item in objects):
            raise ValueError("Incomplete OpenAQ S3 object metadata")
        token = root.findtext("{*}NextContinuationToken") if root.findtext("{*}IsTruncated") == "true" else None
        if root.findtext("{*}IsTruncated") == "true" and not token:
            raise ValueError("S3 listing is missing its continuation token")
        return objects, token
    except (ET.ParseError, TypeError) as error:
        raise ValueError("Invalid S3 listing") from error


def list_objects(http, root, location, year, start, end, *, refresh=False):
    path = root / str(location) / f"listing-{year}.json"
    checkpoint = load(path)
    if checkpoint is None or refresh or year >= utcnow().year and (
        utcnow() - timestamp(checkpoint["checked_at"]) >= timedelta(hours=1)
    ):
        prefix = PREFIX.format(location=location, year=year)
        params = {"list-type": 2, "prefix": prefix, "max-keys": 1000}
        objects, tokens = [], set()
        while True:
            page, token = http.get("s3", BUCKET, params=params, validate=list_page)
            objects.extend(page)
            if token is None:
                break
            if token in tokens:
                raise ValueError("S3 repeated a continuation token")
            tokens.add(token)
            params = dict(params, **{"continuation-token": token})
        checkpoint = dict(checked_at=utcnow().isoformat(), objects=objects)
        save(path, checkpoint)
    valid = []
    for obj in checkpoint["objects"]:
        match = re.fullmatch(rf".*/location-{location}-(\d{{4}})(\d{{2}})(\d{{2}})\.csv\.gz", obj["key"])
        if match and start <= date(*(int(n) for n in match.groups())) <= end:
            valid.append(obj)
    return valid


def object_paths(root, location, obj):
    version = identity([obj["key"], obj["etag"]])
    target = root / str(location) / obj["key"].split("/")[-2].replace("=", "-") / (
        obj["key"].rsplit("/", 1)[-1].removesuffix(".csv.gz") + "-" + version[:16] + ".csv.gz"
    )
    return target, target.with_suffix(".json")


def cached_object(root, location, obj):
    target, marker = object_paths(root, location, obj)
    checkpoint = load(marker)
    if checkpoint is None or not target.is_file():
        return None
    payload = target.read_bytes()
    if len(payload) == obj["size"] and hashlib.sha256(payload).hexdigest() == checkpoint["sha256"]:
        return payload, checkpoint
    return None


def fetch_object(http, root, location, obj):
    target, marker = object_paths(root, location, obj)
    if cached_object(root, location, obj) is not None:
        return False

    def validate(response):
        payload = response.content
        if len(payload) != obj["size"]:
            raise ValueError("OpenAQ object size differs from S3 index")
        etag = obj["etag"].strip('"') if obj["etag"] else ""
        if re.fullmatch(r"[0-9a-f]{32}", etag) and hashlib.md5(payload, usedforsecurity=False).hexdigest() != etag:
            raise ValueError("OpenAQ version checksum differs from S3 index")
        for _ in rows_from_gzip(payload, location):
            pass
        return payload

    payload = http.get("s3", BUCKET + quote(obj["key"], safe="/="), validate=validate)
    write(target, payload)
    save(marker, dict(obj, sha256=hashlib.sha256(payload).hexdigest(), fetched_at=utcnow().isoformat()))
    return True


def collect_archive(http, root, stations, start, end, *, workers=16, refresh=False):
    root = Path(root)
    first = start.date() - timedelta(days=1)
    last = end.date() + timedelta(days=1)
    indexed = downloaded = errors = index_errors = 0

    def index(location, year):
        return list_objects(http, root, location, year, first, last, refresh=refresh)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for block in range(0, len(stations), 32):
            # Bound listings and queued object downloads when scaling to larger station catalogs.
            jobs = []
            indexes = {
                pool.submit(index, station["location_id"], year): (station["location_id"], year)
                for station in stations[block:block + 32] for year in range(first.year, last.year + 1)
            }
            for future, (location, year) in indexes.items():
                try:
                    jobs.extend((location, obj) for obj in future.result())
                except (ValueError, OSError) as error:
                    index_errors += 1
                    print(f"S3 listing failed {location}/{year}: {error}", flush=True)
            indexed += len(jobs)
            print(f"S3 indexed {len(jobs):,} station-day objects for this block", flush=True)
            for offset in range(0, len(jobs), 256):
                futures = {pool.submit(fetch_object, http, root, location, obj): obj
                           for location, obj in jobs[offset:offset + 256]}
                for future in as_completed(futures):
                    try:
                        downloaded += future.result()
                    except (ValueError, OSError) as error:
                        errors += 1
                        print(f"S3 failed {futures[future]['key']}: {error}", flush=True)
                if offset % 1024 == 0:
                    print(f"S3 checked {min(offset + 256, len(jobs)):,}/{len(jobs):,}, "
                          f"fetched {downloaded:,} total", flush=True)
    return {"indexed": indexed, "downloaded": downloaded, "failures": errors, "index_failures": index_errors}


def archive_catalog(root, location, start, end, fallback=()):
    first = start.date() - timedelta(days=1)
    last = end.date() + timedelta(days=1)
    low, high = first.strftime("%Y%m%d"), last.strftime("%Y%m%d")
    old = {obj["key"]: obj for obj in fallback}
    current = {}
    for year in range(first.year, last.year + 1):
        checkpoint = load(root / str(location) / f"listing-{year}.json") or {}
        for obj in checkpoint.get("objects", []):
            current[obj["key"]] = obj
    for key in sorted(old.keys() | current.keys()):
        suffix = key.rsplit("-", 1)[-1].removesuffix(".csv.gz")
        if not low <= suffix <= high:
            continue
        obj = current.get(key)
        if obj:
            target, marker = object_paths(root, location, obj)
            if target.is_file() and marker.is_file():
                yield obj
                continue
        if key in old:
            yield old[key]


def archive_rows(root, station, start, end, fallback=()):
    location = station["location_id"]
    pinned = {obj["key"]: obj for obj in fallback}
    for obj in archive_catalog(root, location, start, end, fallback):
        cached = cached_object(root, location, obj)
        if cached is None and obj["key"] in pinned and obj != pinned[obj["key"]]:
            obj = pinned[obj["key"]]
            cached = cached_object(root, location, obj)
        if cached is None:
            continue
        payload, marker = cached
        for row in rows_from_gzip(payload, location, audit=True):
            hour = row["datetime_utc"]
            if isinstance(hour,str) or start <= hour <= end:
                yield dict(row, aq_source="openaq_s3", source_key=obj["key"], aq_fetched_at=marker["fetched_at"],
                           archive_object_modified_at=marker.get("source_modified"))


def paginate(http, endpoint, params, key, limit=1000):
    page = 1
    previous = None
    while True:
        def parse(response):
            body = response.json()
            if not isinstance(body, dict) or not isinstance(body.get("results"), list) or not isinstance(body.get("meta"), dict):
                raise ValueError("Unexpected OpenAQ v3 response")
            return body

        query = dict(params, page=page, limit=limit)
        body = http.get("openaq", API + endpoint, params=query, headers={"X-API-Key": key}, validate=parse)
        results = body["results"]
        if results and results == previous:
            raise ValueError("OpenAQ repeated a page")
        yield from results
        found = body["meta"].get("found")
        effective_limit = body["meta"].get("limit", limit)
        if not isinstance(effective_limit, int) or effective_limit < 1 or effective_limit > limit:
            effective_limit = limit
        if len(results) < effective_limit or isinstance(found, int) and found >= 0 and page * effective_limit >= found:
            break
        previous = results
        page += 1


def hourly_row(item, sensor, station):
    period = item["period"]
    start = timestamp(period["datetimeFrom"]["utc"])
    hour = timestamp(period["datetimeTo"]["utc"])
    if hour - start != timedelta(hours=1):
        raise ValueError("Unexpected OpenAQ hourly measurement interval")
    p = item["parameter"]
    coords = item.get("coordinates") or station
    flag = bool((item.get("flagInfo") or {}).get("hasFlags"))
    return dict(datetime_utc=hour.isoformat(), pollutant=p["name"], sensor_id=sensor, value=item["value"],
                unit=p["units"], latitude=coords["latitude"], longitude=coords["longitude"],
                source_location=station["station_name"], aq_source="openaq_v3", source_flag=flag,
                source_key=f"sensors/{sensor}/hours")
