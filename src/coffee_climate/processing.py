"""Clean raw tables, run basic quality checks and write ``data/processed``.

Outputs (Parquet, plus CSV copies of the small tables for easy inspection):

* ``weather_daily.parquet``   one row per (region, date)
* ``prices_monthly.parquet``  one row per month, arabica & robusta (US cents/lb)
* ``production_annual.parquet`` one row per USDA market year (1000 60-kg bags)
* ``quality_report.csv``      coverage and gap statistics for every series
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .config import Config

log = logging.getLogger(__name__)

WEATHER_RENAME = {
    "temperature_2m_min": "tmin",
    "temperature_2m_max": "tmax",
    "temperature_2m_mean": "tmean",
    "precipitation_sum": "precip",
    "et0_fao_evapotranspiration": "et0",
    "soil_moisture_0_to_7cm": "soil_moisture_0_7cm",
    "soil_moisture_28_to_100cm": "soil_moisture_28_100cm",
}


def clean_weather(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=WEATHER_RENAME).copy()
    df = df.drop_duplicates(["region", "date"]).sort_values(["region", "date"])

    # Physically impossible values are set to NaN (none expected from ERA5,
    # but the check documents the assumption).
    df.loc[df["precip"] < 0, "precip"] = np.nan
    df.loc[df["et0"] < 0, "et0"] = np.nan
    bad_t = df["tmin"] > df["tmax"]
    if bad_t.any():
        log.warning("%d rows with tmin > tmax set to NaN", int(bad_t.sum()))
        df.loc[bad_t, ["tmin", "tmax", "tmean"]] = np.nan

    # Simple daily water balance (mm): positive = surplus, negative = deficit.
    df["water_balance"] = df["precip"] - df["et0"]
    return df.reset_index(drop=True)


def _gap_stats(dates: pd.Series, values: pd.Series, freq: str) -> dict:
    """Coverage of one series on a regular calendar (D or MS)."""
    valid = dates[values.notna()]
    if valid.empty:
        return {"start": None, "end": None, "expected": 0, "missing": 0, "longest_gap": 0}
    full = pd.date_range(valid.min(), valid.max(), freq=freq)
    present = full.isin(valid)
    # longest run of consecutive missing periods
    runs, cur = 0, 0
    for p in present:
        cur = 0 if p else cur + 1
        runs = max(runs, cur)
    return {
        "start": valid.min().date(),
        "end": valid.max().date(),
        "expected": len(full),
        "missing": int((~present).sum()),
        "longest_gap": runs,
    }


def quality_report(weather: pd.DataFrame | None, prices: pd.DataFrame, production: pd.DataFrame) -> pd.DataFrame:
    rows = []
    weather = weather if weather is not None else pd.DataFrame(columns=["region", "date"])
    value_cols = [c for c in weather.columns if c not in ("region", "date")]
    for region, g in weather.groupby("region"):
        for col in value_cols:
            rows.append({"dataset": "weather", "series": f"{region}.{col}", "freq": "daily",
                         **_gap_stats(g["date"], g[col], "D")})
    for col in ("arabica", "robusta"):
        rows.append({"dataset": "prices", "series": col, "freq": "monthly",
                     **_gap_stats(prices["date"], prices[col], "MS")})
    years = pd.to_datetime(production["market_year"].astype(str) + "-01-01")
    for col in production.columns.drop(["market_year", "crop_year", "preliminary", "brazil_share_world"]):
        rows.append({"dataset": "production", "series": col, "freq": "annual",
                     **_gap_stats(years, production[col], "YS")})
    return pd.DataFrame(rows)


def save(cfg: Config, weather: pd.DataFrame | None, prices: pd.DataFrame, production: pd.DataFrame,
         enso: pd.DataFrame | None = None) -> pd.DataFrame:
    out = cfg.processed_dir
    if enso is not None:
        enso.to_parquet(out / "enso_oni.parquet", index=False)
        enso.to_csv(out / "enso_oni.csv", index=False)
    if weather is not None:
        weather.to_parquet(out / "weather_daily.parquet", index=False)
    prices.to_parquet(out / "prices_monthly.parquet", index=False)
    production.to_parquet(out / "production_annual.parquet", index=False)
    prices.to_csv(out / "prices_monthly.csv", index=False)
    production.to_csv(out / "production_annual.csv", index=False)
    report = quality_report(weather, prices, production)
    report.to_csv(out / "quality_report.csv", index=False)
    log.info("processed data written to %s", out)
    return report
