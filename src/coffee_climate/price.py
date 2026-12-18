"""From weather and supply to prices.

Two views:

* **Annual:** does the Brazilian arabica supply surprise (actual production
  vs the trend + bienniality expectation, out of sample) explain the change in
  average arabica prices? Prices anticipate, so the price window that precedes
  the harvest (Jul Y-1 to Jun Y) is tested alongside the harvest window.
* **Monthly:** do weather extremes in the arabica regions during sensitive
  months line up with price moves in the same weeks? This is the "weather news"
  channel seen in the event study.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from .config import Config


def marketing_year_prices(prices: pd.DataFrame, col: str = "arabica") -> pd.Series:
    """Average price over Jul Y - Jun Y+1, indexed by Y."""
    pr = prices.set_index("date")[col]
    my = np.where(pr.index.month >= 7, pr.index.year, pr.index.year - 1)
    counts = pr.groupby(my).size()
    return pr.groupby(my).mean()[counts == 12]


def annual_table(prices: pd.DataFrame, surprise: pd.Series) -> pd.DataFrame:
    """Join the supply surprise of market year Y with price changes around its harvest."""
    px = np.log(marketing_year_prices(prices))
    d = pd.DataFrame({"surprise": surprise})
    d["dprice_harvest_year"] = px.diff().reindex(d.index)            # Jul Y   - Jun Y+1 vs year before
    d["dprice_pre_harvest"] = px.diff().reindex(d.index - 1).values            # Jul Y-1 - Jun Y vs year before
    return d


def ols(y: pd.Series, X: pd.DataFrame, hac_lags: int = 0):
    data = pd.concat([y, X], axis=1).dropna()
    model = sm.OLS(data.iloc[:, 0], sm.add_constant(data.iloc[:, 1:]))
    if hac_lags:
        return model.fit(cov_type="HAC", cov_kwds={"maxlags": hac_lags})
    return model.fit()


def monthly_weather_news(weather: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Monthly weather-extreme indicators for the arabica regions (equal-weight mean).

    * ``dry_flowering``: water-balance deficit vs that month's climatology, Aug-Nov (mm, positive = drier)
    * ``dry_filling``:   the same for Dec-Mar
    * ``cold_nights``:   days below each region's p5 winter Tmin, Jun-Aug
    * ``hot_days``:      days above each region's p95 summer Tmax, Sep-Mar
    """
    regions = cfg.raw["region_groups"]["arabica"]
    w = weather[weather["region"].isin(regions)].copy()
    winter = w[w["date"].dt.month.isin([6, 7, 8])].groupby("region")["tmin"].quantile(0.05)
    summer = w[w["date"].dt.month.isin([12, 1, 2, 3])].groupby("region")["tmax"].quantile(0.95)
    w["cold"] = w["tmin"] < w["region"].map(winter)
    w["hot"] = w["tmax"] > w["region"].map(summer)
    w["month"] = w["date"].dt.to_period("M").dt.to_timestamp()
    m = w.groupby(["region", "month"]).agg(wb=("water_balance", "sum"), cold=("cold", "sum"),
                                           hot=("hot", "sum")).reset_index()
    m["moy"] = m["month"].dt.month
    m["wb_anom"] = m["wb"] - m.groupby(["region", "moy"])["wb"].transform("mean")
    m = m.groupby("month")[["wb_anom", "cold", "hot"]].mean()
    moy = m.index.month
    out = pd.DataFrame(index=m.index)
    out["dry_flowering"] = np.where(np.isin(moy, [8, 9, 10, 11]), -m["wb_anom"], 0.0)
    out["dry_filling"] = np.where(np.isin(moy, [12, 1, 2, 3]), -m["wb_anom"], 0.0)
    out["cold_nights"] = np.where(np.isin(moy, [6, 7, 8]), m["cold"], 0.0)
    out["hot_days"] = np.where(np.isin(moy, [9, 10, 11, 12, 1, 2, 3]), m["hot"], 0.0)
    # drop the last month if it is incomplete
    last = weather["date"].max()
    if last.day < last.days_in_month:
        out = out.iloc[:-1]
    return out


def monthly_returns(prices: pd.DataFrame, col: str = "arabica") -> pd.Series:
    """Log change from the month before the news to the month after it.

    Prices are monthly averages, so news late in month t shows up partly in t+1.
    """
    lp = np.log(prices.set_index("date")[col])
    return (lp.shift(-1) - lp.shift(1)).rename("ret")
