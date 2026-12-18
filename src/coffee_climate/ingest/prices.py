"""Monthly coffee prices from FRED (IMF Primary Commodity Prices).

* PCOFFOTMUSDM: Coffee, Other Mild Arabica, US cents per pound
* PCOFFROBUSDM: Coffee, Robustas, US cents per pound

The public ``fredgraph.csv`` endpoint needs no API key.
"""
from __future__ import annotations

import logging

import pandas as pd

from ..config import Config
from .http import fetch

log = logging.getLogger(__name__)


def download_series(cfg: Config, series_id: str, force: bool = False) -> pd.DataFrame:
    dest = cfg.raw_dir / "prices" / f"{series_id}.csv"
    fetch(cfg.prices["url"], dest, params={"id": series_id}, force=force)
    df = pd.read_csv(dest)
    date_col = "observation_date" if "observation_date" in df.columns else "DATE"
    df = df.rename(columns={date_col: "date", series_id: "value"})
    df["date"] = pd.to_datetime(df["date"])
    # FRED writes missing values as "." in some exports
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df[["date", "value"]]


def download_all(cfg: Config, force: bool = False) -> pd.DataFrame:
    """Return a wide monthly table: date, arabica, robusta (US cents/lb)."""
    out = None
    for name, series_id in cfg.prices["series"].items():
        log.info("prices: %s (%s)", name, series_id)
        s = download_series(cfg, series_id, force=force).rename(columns={"value": name})
        out = s if out is None else out.merge(s, on="date", how="outer")
    return out.sort_values("date").reset_index(drop=True)
