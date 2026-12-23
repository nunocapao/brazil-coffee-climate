"""Daily weather per producing region from the Open-Meteo historical archive.

Source: https://open-meteo.com/en/docs/historical-weather-api (ERA5 / ERA5-Land
reanalysis, no API key). One representative grid point per region, as set in
``config.yaml``. Requests are split into multi-year chunks; each chunk's JSON
response is cached in ``data/raw/weather``.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import date, timedelta

import pandas as pd

from ..config import Config, Region
from .http import fetch

log = logging.getLogger(__name__)

# ERA5T lags real time by about five days; stay a little behind to avoid
# partially-filled recent days.
ARCHIVE_LAG_DAYS = 7


def _chunks(start: date, end: date, years: int) -> list[tuple[date, date]]:
    """Split [start, end] into chunks aligned to calendar multiples of ``years``.

    Alignment keeps chunk boundaries (and therefore cache files) stable when the
    start date moves, e.g. 2000-2004, 2005-2009, ...
    """
    out, cur = [], start
    while cur <= end:
        next_boundary = (cur.year // years + 1) * years
        nxt = min(date(next_boundary, 1, 1) - timedelta(days=1), end)
        out.append((cur, nxt))
        cur = nxt + timedelta(days=1)
    return out


def _parse(payload: dict) -> pd.DataFrame:
    daily = pd.DataFrame(payload["daily"]).rename(columns={"time": "date"})
    daily["date"] = pd.to_datetime(daily["date"])
    if "hourly" in payload:
        hourly = pd.DataFrame(payload["hourly"])
        hourly["date"] = pd.to_datetime(hourly.pop("time")).dt.normalize()
        soil = hourly.groupby("date").mean(numeric_only=True)  # daily mean
        daily = daily.merge(soil, left_on="date", right_index=True, how="left")
    return daily


def download_region(cfg: Config, region: Region, force: bool = False) -> pd.DataFrame:
    w = cfg.weather
    end = min(cfg.end_date, date.today() - timedelta(days=ARCHIVE_LAG_DAYS))
    frames = []
    for c_start, c_end in _chunks(cfg.start_date, end, int(w.get("chunk_years", 5))):
        dest = cfg.raw_dir / "weather" / f"{region.key}_{c_start}_{c_end}.json"
        cached = dest.exists()
        params = {
            "latitude": region.lat,
            "longitude": region.lon,
            "start_date": c_start.isoformat(),
            "end_date": c_end.isoformat(),
            "daily": ",".join(w["daily"]),
            "timezone": w.get("timezone", "UTC"),
        }
        if w.get("hourly"):
            params["hourly"] = ",".join(w["hourly"])
        fetch(w["url"], dest, params=params, force=force)
        if not cached:
            time.sleep(1.0)  # be polite with the free API
        with open(dest, encoding="utf-8") as fh:
            payload = json.load(fh)
        frames.append(_parse(payload))
    df = pd.concat(frames, ignore_index=True)
    df.insert(0, "region", region.key)
    return df


def download_all(cfg: Config, force: bool = False) -> pd.DataFrame:
    """Return one long table: one row per (region, date)."""
    frames = []
    for region in cfg.regions:
        log.info("weather: %s", region.name)
        frames.append(download_region(cfg, region, force=force))
    return pd.concat(frames, ignore_index=True)
