"""Oceanic Nino Index (ONI) from NOAA's Climate Prediction Center.

The ONI is the 3-month running mean of ERSSTv5 sea-surface temperature
anomalies in the Nino-3.4 region. El Nino conditions: ONI >= +0.5 °C;
NOAA calls an episode only after five consecutive overlapping seasons above
the threshold. Source: https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt
"""
from __future__ import annotations

import logging

import pandas as pd

from ..config import Config
from .http import fetch

log = logging.getLogger(__name__)

SEASON_CENTER = {"DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6,
                 "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12}


def download(cfg: Config, force: bool = False) -> pd.DataFrame:
    """Return one row per 3-month season: season, year, center month date, oni."""
    dest = cfg.raw_dir / "enso" / "oni.ascii.txt"
    fetch(cfg.raw["enso"]["oni_url"], dest, force=force)
    raw = pd.read_csv(dest, sep=r"\s+")
    df = raw.rename(columns={"SEAS": "season", "YR": "year", "ANOM": "oni"})[["season", "year", "oni"]]
    # DJF of year Y is centred on January of Y (NOAA convention).
    df["date"] = pd.to_datetime(dict(year=df["year"], month=df["season"].map(SEASON_CENTER), day=1))
    log.info("ONI: %s to %s", df["date"].min().date(), df["date"].max().date())
    return df[["date", "season", "year", "oni"]]
