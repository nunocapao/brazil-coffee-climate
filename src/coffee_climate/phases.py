"""Aggregate daily weather by phenological phase and USDA market year.

Each daily row is mapped to the market year whose crop it affects, using the
calendar in ``config.yaml`` (``phenology``). Example for market year 2022
(the 2022/23 crop, harvested mid-2022):

* frost_winter  Jun-Aug 2021   (the July 2021 frost)
* flowering     Sep-Nov 2021
* bean_filling  Dec 2021 - Mar 2022
* maturation    Apr-May 2022

Anomalies are computed against a reference period. When these features feed a
model, the reference must come from the training years only (see phase 3);
for exploration the full period is used and that is stated in the output.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import Config


def phase_calendar(cfg: Config) -> pd.DataFrame:
    """One row per calendar month -> (phase, year offset relative to market year)."""
    rows = []
    for phase, spec in cfg.raw["phenology"].items():
        months = spec["months"]
        offsets = spec["offset"]
        if isinstance(offsets, list):
            # A phase spanning New Year: months before January use the first offset.
            jan = months.index(1)
            month_offsets = [offsets[0]] * jan + [offsets[1]] * (len(months) - jan)
        else:
            month_offsets = [offsets] * len(months)
        rows += [{"month": m, "offset": o, "phase": phase} for m, o in zip(months, month_offsets)]
    cal = pd.DataFrame(rows)
    if cal["month"].duplicated().any():
        raise ValueError("phenology phases overlap in config.yaml")
    return cal


def assign_phases(weather: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Add ``phase`` and ``market_year`` columns; days outside any phase are dropped."""
    cal = phase_calendar(cfg)
    w = weather.assign(month=weather["date"].dt.month).merge(cal, on="month", how="inner")
    w["market_year"] = w["date"].dt.year - w["offset"]
    return w.drop(columns=["month", "offset"])


def _complete(g: pd.DataFrame, cal: pd.DataFrame) -> bool:
    expected = cal.groupby("phase").size()
    have = g.assign(m=g["date"].dt.month).groupby("phase")["m"].nunique()
    return bool((have.reindex(expected.index, fill_value=0) >= expected).all())


def phase_features(weather: pd.DataFrame, cfg: Config, cold_q: float = 0.05,
                   hot_q: float = 0.95, ref_years: tuple[int, int] | None = None) -> pd.DataFrame:
    """Per (region, market_year, phase) weather summaries.

    Relative thresholds: ``cold_nights`` counts days with Tmin below the
    region's ``cold_q`` quantile of Jun-Aug Tmin; ``hot_days`` counts days with
    Tmax above the region's ``hot_q`` quantile of Dec-Mar Tmax. The quantiles
    are estimated on ``ref_years`` (calendar years) only, so that a model's test
    years never inform its thresholds. Reanalysis
    smooths extremes, so absolute agronomic thresholds (e.g. Tmin < 3 °C)
    almost never trigger at the grid-point scale.
    """
    w = assign_phases(weather, cfg)
    ref = weather if ref_years is None else weather[weather["date"].dt.year.between(*ref_years)]
    winter = ref[ref["date"].dt.month.isin([6, 7, 8])]
    summer = ref[ref["date"].dt.month.isin([12, 1, 2, 3])]
    cold_thr = winter.groupby("region")["tmin"].quantile(cold_q).rename("cold_thr")
    hot_thr = summer.groupby("region")["tmax"].quantile(hot_q).rename("hot_thr")
    w = w.join(cold_thr, on="region").join(hot_thr, on="region")
    w["is_cold"] = w["tmin"] < w["cold_thr"]
    w["is_hot"] = w["tmax"] > w["hot_thr"]
    w["is_hot32"] = w["tmax"] > 32

    agg = w.groupby(["region", "market_year", "phase"]).agg(
        n_days=("date", "size"),
        precip=("precip", "sum"),
        et0=("et0", "sum"),
        water_balance=("water_balance", "sum"),
        tmean=("tmean", "mean"),
        tmax_mean=("tmax", "mean"),
        tmin_min=("tmin", "min"),
        cold_nights=("is_cold", "sum"),
        hot_days=("is_hot", "sum"),
        hot_days_32=("is_hot32", "sum"),
        soil_moisture_deep=("soil_moisture_28_100cm", "mean"),
    ).reset_index()

    # Drop phases that are only partially covered by the data (first/last years).
    expected_days = (
        w.groupby(["phase", "market_year"])["date"].nunique().groupby("phase").max().rename("max_days")
    )
    agg = agg.join(expected_days, on="phase")
    agg = agg[agg["n_days"] >= agg["max_days"] - 1].drop(columns="max_days")
    return agg.reset_index(drop=True)


def add_anomalies(feat: pd.DataFrame, ref_years: tuple[int, int] | None = None,
                  cols: tuple[str, ...] = ("precip", "water_balance", "tmean", "tmax_mean",
                                           "soil_moisture_deep")) -> pd.DataFrame:
    """Add ``<col>_anom`` (difference from the reference mean of the same region and phase)."""
    ref = feat if ref_years is None else feat[feat["market_year"].between(*ref_years)]
    clim = ref.groupby(["region", "phase"])[list(cols)].mean().add_suffix("_clim")
    out = feat.join(clim, on=["region", "phase"])
    for c in cols:
        out[f"{c}_anom"] = out[c] - out[f"{c}_clim"]
    return out.drop(columns=[f"{c}_clim" for c in cols])


def group_mean(feat: pd.DataFrame, regions: list[str], name: str) -> pd.DataFrame:
    """Equal-weight mean of several regions' phase features."""
    num = feat.select_dtypes(include=[np.number]).columns.drop("market_year")
    g = feat[feat["region"].isin(regions)].groupby(["market_year", "phase"])[list(num)].mean()
    return g.reset_index().assign(region=name)


def wide(feat: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Pivot to one row per market year with ``<phase>__<col>`` columns."""
    p = feat.pivot_table(index="market_year", columns="phase", values=cols)
    p.columns = [f"{phase}__{col}" for col, phase in p.columns]
    return p.sort_index(axis=1)
