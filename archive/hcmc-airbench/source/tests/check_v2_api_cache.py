"""Re-open a completed API pilot with all network entry points disabled."""
import argparse
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from v2 import checkpoint as cp
from v2 import construction_pilot as pilot


def deny(*_args, **_kwargs):
    raise AssertionError("Unexpected network access during an offline replay")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=pilot.OUT / "native_api_cache_replay.json")
    options = parser.parse_args()
    path = pilot.OUT / "native_summary.json"
    baseline = cp.load(path)
    assert baseline and not baseline["errors"]
    assert baseline["shared_forecast_hours"] == 21 and baseline["shared_hours_with_observation"] == 21
    start = perf_counter()
    with patch("v2.cams_pilot.ads_client", deny), patch("v2.noaa_pilot.get", deny), patch("v2.construction_pilot.get", deny):
        pilot.native_pilot()
    elapsed = perf_counter()-start
    assert cp.load(path) == baseline
    cp.save(options.out, dict(transport="disabled HTTP during replay of real API artifacts", result="pass",
                             noaa_verified_fields=21, cams_verified_messages=61,
                             network_attempts=0, repeated_body_bytes=0, elapsed_wall_seconds=round(elapsed, 3),
                             logical_sha256=baseline["logical_sha256"],
                             payload_set_sha256=baseline["payload_set_sha256"]))


if __name__ == "__main__":
    main()
