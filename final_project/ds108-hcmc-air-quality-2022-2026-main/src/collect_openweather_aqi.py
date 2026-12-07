"""Download hourly Ho Chi Minh City AQI from OpenWeather using an account pool."""

import argparse
import csv
import json
import math
import os
import sys
import tempfile
import time as clock
from collections import deque
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

API_URL = "https://api.openweathermap.org/data/2.5/air_pollution/history"
API_KEY_VARIABLE = "OPENWEATHER_API_KEY"
PROJECT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_ENV_FILE = PROJECT_DIR.parent.parent / ".env"
CHUNK_DAYS = 30
REQUEST_INTERVAL = 1.05
DEFAULT_RATE_LIMIT_WAIT = 600
POLLUTANTS = ("co", "no", "no2", "o3", "so2", "pm2_5", "pm10", "nh3")
CSV_FIELDS = ("datetime", "aqi_label", *POLLUTANTS)


class CollectionError(Exception):
    """An actionable failure whose message contains no credentials."""


def load_keys(env_file):
    value = os.environ.get(API_KEY_VARIABLE)
    if not value and env_file.is_file():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, _, setting = line.partition("=")
            if name.strip() == API_KEY_VARIABLE:
                value = setting.strip().strip("\"'")
                break
    keys = list(
        dict.fromkeys(key.strip() for key in (value or "").split(",") if key.strip())
    )
    if not keys:
        raise CollectionError(
            f"Set {API_KEY_VARIABLE} in {env_file} or the environment."
        )
    return keys


def rate_limit_wait(retry_after):
    if retry_after:
        try:
            delay = int(retry_after)
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(retry_after)
                delay = (retry_at - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError, OverflowError):
                return DEFAULT_RATE_LIMIT_WAIT
        return max(REQUEST_INTERVAL, delay)
    return DEFAULT_RATE_LIMIT_WAIT


@dataclass
class Account:
    key: str = field(repr=False)
    ready_at: float = 0.0


class OpenWeatherPool:
    def __init__(self, keys):
        self.accounts = deque(
            (number, Account(key)) for number, key in enumerate(keys, start=1)
        )
        self.next_request_at = 0.0

    def available_account(self, rate_limited):
        if not self.accounts:
            raise CollectionError(
                "No account was accepted by OpenWeather. Check key activation and API access."
            )
        now = clock.monotonic()
        for _ in range(len(self.accounts)):
            number, account = self.accounts[0]
            if account.ready_at <= now and number not in rate_limited:
                return number, account
            self.accounts.rotate(-1)
        wait = max(
            1, math.ceil(min(account.ready_at for _, account in self.accounts) - now)
        )
        raise CollectionError(
            f"All remaining accounts are rate-limited. Retry in {wait} seconds."
        )

    def fetch(self, start_timestamp, end_timestamp):
        transient_failures = 0
        rate_limited = set()
        while True:
            wait = self.next_request_at - clock.monotonic()
            if wait > 0:
                clock.sleep(wait)
            number, account = self.available_account(rate_limited)
            query = urlencode(
                {
                    "lat": 10.7758439,
                    "lon": 106.7017555,
                    "start": start_timestamp,
                    "end": end_timestamp - 1,
                    "appid": account.key,
                }
            )
            self.next_request_at = clock.monotonic() + REQUEST_INTERVAL
            try:
                with urlopen(f"{API_URL}?{query}", timeout=20) as response:
                    payload = json.load(response)
            except HTTPError as error:
                status = error.code
                retry_after = error.headers.get("Retry-After")
                error.close()
                if status == 429:
                    delay = rate_limit_wait(retry_after)
                    account.ready_at = clock.monotonic() + delay
                    rate_limited.add(number)
                    self.accounts.rotate(-1)
                    print(
                        f"Account {number}: HTTP 429, paused for {math.ceil(delay)} s.",
                        file=sys.stderr,
                    )
                    continue
                if status in (401, 403):
                    self.accounts.popleft()
                    print(
                        f"Account {number}: HTTP {status}, skipped for this run.",
                        file=sys.stderr,
                    )
                    continue
                if not 500 <= status < 600:
                    raise CollectionError(
                        f"OpenWeather returned HTTP {status}."
                    ) from None
            except (URLError, TimeoutError):
                pass
            except ValueError:
                raise CollectionError(
                    "OpenWeather did not return valid JSON."
                ) from None
            else:
                if not isinstance(payload, dict) or not isinstance(
                    payload.get("list"), list
                ):
                    raise CollectionError(
                        "OpenWeather response is missing its hourly records."
                    )
                return payload["list"]

            transient_failures += 1
            if transient_failures == 3:
                raise CollectionError(
                    "OpenWeather did not respond successfully after three attempts."
                ) from None
            clock.sleep(2**transient_failures)


def collect(pool, start, end):
    rows = {}
    chunk_start = start
    while chunk_start < end:
        chunk_end = min(end, chunk_start + timedelta(days=CHUNK_DAYS))
        start_timestamp = int(chunk_start.timestamp())
        end_timestamp = int(chunk_end.timestamp())
        started_at = clock.perf_counter()
        entries = pool.fetch(start_timestamp, end_timestamp)
        previous_count = len(rows)
        for entry in entries:
            try:
                timestamp = entry["dt"]
                if not start_timestamp <= timestamp < end_timestamp:
                    continue
                rows[timestamp] = {
                    "datetime": datetime.fromtimestamp(
                        timestamp, timezone.utc
                    ).strftime("%Y-%m-%d %H:%M:%S"),
                    "aqi_label": entry["main"]["aqi"],
                    **{
                        pollutant: entry["components"][pollutant]
                        for pollutant in POLLUTANTS
                    },
                }
            except (KeyError, TypeError, ValueError, OverflowError):
                raise CollectionError(
                    "An OpenWeather record has missing or invalid fields."
                ) from None
        elapsed = clock.perf_counter() - started_at
        print(
            f"{chunk_start.date()} to {chunk_end.date()} (exclusive): {len(rows) - previous_count} rows in {elapsed:.2f} s."
        )
        chunk_start = chunk_end
    if not rows:
        raise CollectionError(
            "OpenWeather returned no hourly AQI records for this period."
        )
    return rows


def write_csv(output, rows):
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=output.parent,
            prefix=".openweather-",
            delete=False,
        ) as pending:
            temporary_path = Path(pending.name)
            writer = csv.DictWriter(pending, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(rows[timestamp] for timestamp in sorted(rows))
        temporary_path.replace(output)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--start",
        type=date.fromisoformat,
        default=date(2022, 4, 1),
        help="First day in UTC, inclusive.",
    )
    parser.add_argument(
        "--end",
        type=date.fromisoformat,
        default=date(2026, 3, 31),
        help="Last day in UTC, inclusive.",
    )
    parser.add_argument(
        "--env-file", type=Path, default=DEFAULT_ENV_FILE, help="Path to the .env file."
    )
    parser.add_argument(
        "--output", type=Path, default=PROJECT_DIR / "data/raw/hcmc_openweather_aqi.csv"
    )
    args = parser.parse_args()
    if args.start > args.end or args.end == date.max:
        parser.error(
            "Provide an end date on or after the start date and before 9999-12-31."
        )

    start = datetime.combine(args.start, time.min, timezone.utc)
    end = datetime.combine(args.end + timedelta(days=1), time.min, timezone.utc)
    started_at = clock.perf_counter()
    try:
        pool = OpenWeatherPool(load_keys(args.env_file))
        rows = collect(pool, start, end)
        write_csv(args.output, rows)
    except (CollectionError, OSError) as error:
        parser.exit(1, f"Error: {error}\n")

    elapsed = clock.perf_counter() - started_at
    expected_hours = (end - start) // timedelta(hours=1)
    print(
        f"Saved {len(rows)}/{expected_hours} hourly records to {args.output} in {elapsed:.2f} s."
    )


if __name__ == "__main__":
    main()
