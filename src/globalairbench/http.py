"""Provider-scoped request budgets, retries and validation."""
from collections import deque
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
from threading import Lock, local
from time import sleep, time

from filelock import FileLock
import requests

from .storage import canonical

LIMITS = {
    "s3": [(1, 32)],
    "explorer": [(60, 90)],
    "openaq": [(60, 50), (3600, 1800)],
    "open-meteo": [(60, 450), (3600, 4700), (86400, 8500), (31 * 86400, 250000)],
    "reference": [(60, 30)],
}


def utcnow():
    return datetime.now(UTC)


class HttpError(ValueError):
    def __init__(self, provider, status):
        self.status = status
        super().__init__(f"{provider}: HTTP {status}")


class NonRetryableResponse(ValueError):
    """Response contents establish a permanent error for this object version."""


class Budget:
    def __init__(self, limits, ledger=None, clock=time, pause=sleep):
        self.limits, self.clock, self.pause = limits, clock, pause
        self.ledger = ledger
        self.lock = Lock()
        self.events = deque()

    def reserve(self, weight):
        if not 0 < weight <= min(n for _, n in self.limits):
            raise ValueError("Request exceeds provider window budget")
        while True:
            with self.lock:
                if self.ledger is None:
                    wait = self._reserve(weight)
                else:
                    with FileLock(str(self.ledger) + ".lock", timeout=120):
                        # Each process sees request attempts from concurrent jobs and previous runs.
                        raw = self.ledger.read_text() if self.ledger.is_file() else ""
                        self.events = deque(tuple(row) for row in json.loads(raw or "[]"))
                        wait = self._reserve(weight)
            if not wait:
                return
            self.pause(min(wait, 60))

    def _reserve(self, weight):
        now = self.clock()
        longest_window = max(seconds for seconds, _ in self.limits)
        while self.events and self.events[0][0] <= now - longest_window:
            self.events.popleft()
        wait = 0
        for seconds, ceiling in self.limits:
            active = [(stamp, cost) for stamp, cost in self.events if stamp > now - seconds]
            excess = sum(cost for _, cost in active) + weight - ceiling
            for stamp, cost in active:
                if excess <= 1e-8:
                    break
                wait = max(wait, stamp + seconds - now)
                excess -= cost
        if not wait:
            self.events.append((now, weight))
            if self.ledger is not None:
                from .storage import save
                save(self.ledger, list(self.events))
        return wait


class Http:
    def __init__(self, root, *, attempts=4, pause=sleep, transport=None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.log = self.root / f"requests-{os.getpid()}.jsonl"
        self.attempts, self.pause, self.transport = attempts, pause, transport
        self.local = local()
        self.lock = Lock()
        self.budgets = {
            name: Budget(limits, self.root / f"{name}-budget.json" if name in {"open-meteo", "openaq"} else None)
            for name, limits in LIMITS.items()
        }

    def _get(self, url, **kwargs):
        if self.transport is not None:
            return self.transport(url, **kwargs)
        if not hasattr(self.local, "session"):
            self.local.session = requests.Session()
            self.local.session.headers["User-Agent"] = "GlobalAirBench/0.1 (non-commercial course project)"
        return self.local.session.get(url, **kwargs)

    def get(self, provider, url, *, params=None, headers=None, weight=1, validate=None):
        for attempt in range(self.attempts):
            self.budgets[provider].reserve(weight)
            response = None
            try:
                response = self._get(url, params=params, headers=headers, timeout=(12, 70), allow_redirects=provider == "reference")
                if response.status_code != 200:
                    raise HttpError(provider, response.status_code)
                value = validate(response) if validate else response.content
                self._record(provider, url, params, weight, attempt, response, "ok")
                return value
            except (requests.RequestException, ValueError) as error:
                self._record(provider, url, params, weight, attempt, response, type(error).__name__)
                status = getattr(error, "status", None)
                if (isinstance(error, NonRetryableResponse) or attempt + 1 == self.attempts
                        or status is not None and status != 429 and status < 500):
                    raise
                self.pause(retry_delay(response if status == 429 else None, attempt))

    def _record(self, provider, url, params, weight, attempt, response, outcome):
        # Headers may contain credentials. Only explicitly selected response fields go in the log.
        record = dict(time=utcnow().isoformat(), provider=provider, url=url, params=params, weight=weight,
                      attempt=attempt + 1, status=response.status_code if response is not None else None,
                      bytes=len(response.content) if response is not None else None, outcome=outcome)
        if response is not None and "x-ratelimit-remaining" in response.headers:
            record["remaining"] = response.headers["x-ratelimit-remaining"]
        with self.lock, self.log.open("ab", buffering=0) as stream:
            stream.write(canonical(record) + b"\n")


def retry_delay(response, attempt):
    headers = response.headers if response is not None else {}
    delay = 2 ** attempt
    for name in ("Retry-After", "x-ratelimit-reset"):
        value = headers.get(name)
        if value:
            try:
                seconds = float(value)
                if seconds > 1_000_000_000:
                    seconds -= time()
            except ValueError:
                try:
                    seconds = (parsedate_to_datetime(value) - utcnow()).total_seconds()
                except (TypeError, ValueError, OverflowError):
                    continue
            delay = max(delay, seconds)
    return delay
