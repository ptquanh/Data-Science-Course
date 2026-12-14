"""Resolve ADS credentials without printing them or changing process settings."""

import os
from pathlib import Path

ADS_URL = "https://ads.atmosphere.copernicus.eu/api"
PROJECT_ENV = Path(__file__).resolve().parent / ".env"


def _read_settings(path, separator):
    if not path.is_file():
        return {}
    values = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, found, value = line.partition(separator)
        if found:
            value = value.strip()
            if len(value) >= 2 and value[0] in ('"', "'") and value[-1] == value[0]:
                value = value[1:-1]
            values[name.strip()] = value
    return values


def ads_credentials():
    """Use the project file first, then ADS process variables, then cdsapirc."""
    project = _read_settings(PROJECT_ENV, "=")
    candidates = (
        (project.get("CDSAPI_URL", ADS_URL), project.get("CDSAPI_KEY")),
        (os.environ.get("CDSAPI_URL"), os.environ.get("CDSAPI_KEY")),
    )
    for url, key in candidates:
        if key and url and url.rstrip("/") == ADS_URL:
            return {"url": ADS_URL, "key": key}
    configured_rc = os.environ.get("CDSAPI_RC")
    rc_path = Path(configured_rc).expanduser() if configured_rc else Path.home() / ".cdsapirc"
    rc = _read_settings(rc_path, ":")
    if rc.get("key") and rc.get("url", "").rstrip("/") == ADS_URL:
        return {"url": ADS_URL, "key": rc["key"]}
    return None
