"""Download indexed GEFS-Aerosols fields and extract point samples."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from threading import local
from time import perf_counter, sleep

import requests

ROOT = Path(__file__).resolve().parent
BASE = "https://noaa-gefs-pds.s3.us-east-1.amazonaws.com"
LEADS = (12, 24, 36, 48, 72)
HOURS = (0, 6, 12, 18)
POINTS = {
    "cmt8": (10.78533, 106.67029),
    "healthyair_1": (10.86994333, 106.7960143),
    "healthyair_2": (10.74097081, 106.6171323),
    "healthyair_3": (10.81621227, 106.6204143),
    "healthyair_4": (10.81584553, 106.7174282),
    "healthyair_5": (10.77636612, 106.6878094),
    "healthyair_6": (10.78047163, 106.6594579),
}
STATE = local()
CACHE = ROOT / "data" / "cache" / "noaa-v1"


def save_json(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".partial")
    temp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def timestamp(day):
    return datetime.fromisoformat(day).replace(tzinfo=timezone.utc)


def schedule(start, end):
    for day in range((end - start).days):
        for hour in HOURS:
            valid = start + timedelta(days=day, hours=hour)
            for lead in LEADS:
                yield valid, lead


def obj_url(init, lead):
    return (
        f"{BASE}/gefs.{init:%Y%m%d}/{init:%H}/chem/pgrb2ap25/"
        f"gefs.chem.t{init:%H}z.a2d_0p25.f{lead:03d}.grib2"
    )


def samples(grid):
    from rasterio.windows import Window
    # The seven sites lie near one another, so read the enclosing grid window once.
    cells = {station: grid.index(lon, lat) for station, (lat, lon) in POINTS.items()}
    row0 = min(row for row, _ in cells.values()) - 1
    col0 = min(col for _, col in cells.values()) - 1
    rows = max(row for row, _ in cells.values()) - row0 + 2
    cols = max(col for _, col in cells.values()) - col0 + 2
    values = grid.read(1, window=Window(col0, row0, cols, rows), masked=True)
    result = {}
    for station, (row, col) in cells.items():
        lat, lon = POINTS[station]
        gx, gy = grid.xy(row, col)
        px, py = ~grid.transform * (lon, lat)
        tx, ty = px - col - 0.5, py - row - 0.5
        col_step, row_step = (1 if tx >= 0 else -1), (1 if ty >= 0 else -1)
        x, y = abs(tx), abs(ty)
        r, c = row - row0, col - col0
        a, b = values[r, c], values[r, c + col_step]
        d, e = values[r + row_step, c], values[r + row_step, c + col_step]
        if any(getattr(v, "mask", False) for v in (a, b, d, e)):
            raise ValueError("Missing raster cell near a study station")
        result[station] = dict(lat=gy, lon=gx, nearest=float(a),
                               bilinear=float((1-y)*((1-x)*a+x*b)+y*((1-x)*d+x*e)))
    return result


def extract(valid, lead, raw_sample=False):
    from rasterio.io import MemoryFile
    init = valid - timedelta(hours=lead)
    url = obj_url(init, lead)
    key = f"{init:%Y%m%d%H}-{lead:03d}"
    cached = CACHE / f"{init:%Y%m}" / f"{key}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8")), False
    if not hasattr(STATE, "session"):
        STATE.session = requests.Session()
    session = STATE.session
    for attempt in range(3):
        try:
            inventory = session.get(url + ".idx", timeout=(8, 20))
            inventory.raise_for_status()
            index = [line.split(":") for line in inventory.text.splitlines() if line]
            matches = [
                i for i, fields in enumerate(index)
                if len(fields) >= 8 and fields[3:5] == ["PMTF", "surface"]
                and fields[6].casefold() == "aerosol=total aerosol"
                and fields[7] == "aerosol_size <2.5e-06"
            ]
            if len(matches) != 1 or matches[0] + 1 >= len(index):
                raise ValueError("Expected one indexed total surface PM2.5 field")
            i = matches[0]
            if index[i][2] != f"d={init:%Y%m%d%H}" or index[i][5] != f"{lead} hour fcst":
                raise ValueError("GRIB inventory time mismatch")
            first, last = int(index[i][1]), int(index[i+1][1])-1
            with session.get(url, headers={"Range": f"bytes={first}-{last}"},
                             timeout=(8, 25), stream=True) as response:
                if response.status_code != 206 or not response.headers.get(
                    "Content-Range", ""
                ).startswith(f"bytes {first}-{last}/"):
                    raise RuntimeError(f"Expected byte range, received HTTP {response.status_code}")
                payload = response.content
                collected_at = datetime.now(timezone.utc).isoformat()
                modified = response.headers.get("Last-Modified")
                etag = response.headers.get("ETag")
            if len(payload) != last-first+1 or payload[:4] != b"GRIB" or payload[-4:] != b"7777":
                raise ValueError("Incomplete or invalid GRIB message")
            with MemoryFile(payload) as file, file.open() as grid:
                tags = grid.tags(1)
                points = samples(grid)
            if (
                int(tags["GRIB_REF_TIME"].split()[0]) != int(init.timestamp())
                or int(tags["GRIB_VALID_TIME"].split()[0]) != int(valid.timestamp())
                or tags["GRIB_UNIT"] != "[10^-6g/m^3]"
            ):
                raise ValueError("GRIB time or units mismatch")
            record = dict(
                key=key, init=init.isoformat(), valid=valid.isoformat(), lead=lead,
                url=url, start_byte=first, end_byte=last, payload_bytes=len(payload),
                payload_sha256=hashlib.sha256(payload).hexdigest(), etag=etag,
                archive_last_modified=modified, units=tags["GRIB_UNIT"],
                collected_at_utc=collected_at,
                metadata=tags, index_field=":".join(index[i]), points=points,
            )
            if raw_sample:
                raw = ROOT / "data" / "raw" / "noaa"
                raw.mkdir(parents=True, exist_ok=True)
                (raw / f"{key}.grib2").write_bytes(payload)
                (raw / f"{key}.idx").write_text(inventory.text, encoding="utf-8")
            save_json(cached, record)
            return record, True
        except (requests.RequestException, RuntimeError, OSError) as error:
            if attempt == 2 or (
                isinstance(error, requests.HTTPError) and error.response.status_code == 404
            ):
                raise
            sleep(1 + attempt)


def fetch(start, end, workers, label):
    tasks = list(schedule(start, end))
    stats = dict(expected=len(tasks), cached=0, fetched=0, bytes=0, errors=[],
                 start=start.isoformat(), end_exclusive=end.isoformat(), workers=workers)
    timer = perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = {
            pool.submit(extract, valid, lead, n == 0): (valid, lead)
            for n, (valid, lead) in enumerate(tasks)
        }
        for n, job in enumerate(as_completed(jobs), 1):
            valid, lead = jobs[job]
            try:
                result, downloaded = job.result()
                if downloaded:
                    stats["fetched"] += 1
                    stats["bytes"] += result["payload_bytes"]
                else:
                    stats["cached"] += 1
            except Exception as error:
                stats["errors"].append(dict(valid=valid.isoformat(), lead=lead, error=str(error)))
            if n % 250 == 0 or n == len(jobs):
                print(f"{label} {n}/{len(jobs)} • {len(stats['errors'])} errors • "
                      f"{stats['bytes']/1e6:.0f} MB • {perf_counter()-timer:.1f}s", flush=True)
    stats["elapsed_s"] = round(perf_counter()-timer, 2)
    save_json(ROOT / "logs" / f"noaa-{label}.json", stats)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start", help="First target date in UTC")
    parser.add_argument("end", help="Exclusive target date in UTC")
    parser.add_argument("label", choices=[
        "august", "modern", "modern-early", "modern-late", "historical-pilot", "historical"
    ])
    parser.add_argument("--workers", type=int, default=20)
    args = parser.parse_args()
    fetch(timestamp(args.start), timestamp(args.end), args.workers, args.label)
