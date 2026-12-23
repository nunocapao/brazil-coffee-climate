"""El Nino 2026/27 scenario for the Brazilian arabica crop and prices.

Timing. The 2026/27 El Nino peaks over the southern summer, which is the
flowering (Sep-Nov 2026) and bean filling (Dec 2026 - Mar 2027) of the crop
harvested in mid-2027: USDA market year 2027 (the 2027/28 crop).

This is a scenario, not a forecast. Phase 3 showed that weather features do
not beat trend + bienniality out of sample, so the scenario is built from:

1. the **baseline** expectation (trend + bienniality, fitted on final years);
2. the **historical record of El Nino seasons**: how phase weather, production
   residuals and prices behaved in comparable years (analogs), with bootstrap
   intervals that make the small sample explicit.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from .config import Config

# Seasons whose centre month falls in Oct (Y-1) .. Feb (Y): flowering + bean filling of MY Y.
ENSO_WINDOW = [10, 11, 12, 1, 2]


def enso_by_market_year(oni: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Mean and peak ONI over the flowering + bean-filling window of each market year."""
    o = oni.copy()
    o = o[o["date"].dt.month.isin(ENSO_WINDOW)]
    o["market_year"] = np.where(o["date"].dt.month >= 10, o["date"].dt.year + 1, o["date"].dt.year)
    g = o.groupby("market_year")["oni"].agg(oni_mean="mean", oni_peak="max", n_seasons="size")
    thr = cfg.raw["enso"]["el_nino_threshold"]
    strong = cfg.raw["enso"]["strong_threshold"]
    g["enso_class"] = np.select(
        [g["oni_mean"] >= strong, g["oni_mean"] >= thr, g["oni_mean"] <= -thr],
        ["Strong El Niño", "Weak/moderate El Niño", "La Niña"], default="Neutral")
    g["partial"] = g["n_seasons"] < len(ENSO_WINDOW)
    return g


def bootstrap_mean(x: pd.Series, n_boot: int = 4000, seed: int = 0, q=(0.05, 0.95)) -> tuple[float, float, float]:
    x = pd.Series(x).dropna().values
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    boots = rng.choice(x, size=(n_boot, len(x)), replace=True).mean(1)
    return float(x.mean()), float(np.quantile(boots, q[0])), float(np.quantile(boots, q[1]))


def class_composites(values: pd.DataFrame, enso: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Mean of each column by ENSO class, with a 90% bootstrap CI and the number of years."""
    d = values.join(enso[["enso_class", "partial"]], how="inner")
    d = d[~d["partial"]]
    rows = []
    for cls, g in d.groupby("enso_class"):
        for c in cols:
            m, lo, hi = bootstrap_mean(g[c])
            rows.append({"enso_class": cls, "variable": c, "mean": m, "ci_lo": lo, "ci_hi": hi,
                         "n_years": int(g[c].notna().sum())})
    return pd.DataFrame(rows)


def baseline_fit(prod: pd.DataFrame, first_year: int = 2001):
    """Trend + bienniality on final (non-preliminary) years; returns model, frame, residuals."""
    p = prod.set_index("market_year")
    df = pd.DataFrame({"y": np.log(p["arabica_production"]), "preliminary": p["preliminary"]}).loc[first_year:]
    df["t"] = df.index - 2000
    df["on"] = (df.index % 2 == 0).astype(int)
    train = df[~df["preliminary"]]
    m = LinearRegression().fit(train[["t", "on"]], train["y"])
    df["expected"] = m.predict(df[["t", "on"]])
    df["resid"] = df["y"] - df["expected"]
    return m, df


def production_scenario(prod: pd.DataFrame, enso: pd.DataFrame, oos_errors: pd.Series,
                        target_year: int = 2027) -> dict:
    """Baseline expectation for ``target_year`` and El Nino-conditioned ranges (million bags)."""
    m, df = baseline_fit(prod)
    t = pd.DataFrame({"t": [target_year - 2000], "on": [int(target_year % 2 == 0)]})
    expected = float(np.exp(m.predict(t)[0]) / 1000)

    final = df[~df["preliminary"]].join(enso[["enso_class", "oni_mean"]], how="left")
    nino = final[final["enso_class"].isin(["Strong El Niño", "Weak/moderate El Niño"])]
    strong = final[final["enso_class"] == "Strong El Niño"]
    shift, lo, hi = bootstrap_mean(nino["resid"])

    q10, q50, q90 = np.quantile(oos_errors.dropna(), [0.1, 0.5, 0.9])
    return {
        "target_year": target_year,
        "on_year": bool(target_year % 2 == 0),
        "baseline": expected,
        "baseline_p10": expected * np.exp(q10),
        "baseline_p90": expected * np.exp(q90),
        "el_nino_shift_pct": float(np.expm1(shift)),
        "el_nino_shift_ci": (float(np.expm1(lo)), float(np.expm1(hi))),
        "el_nino_central": expected * np.exp(shift),
        "n_el_nino_years": len(nino),
        "analogs": pd.DataFrame({
            "enso_class": final.loc[nino.index, "enso_class"],
            "oni_mean": final.loc[nino.index, "oni_mean"],
            "residual_pct": np.expm1(nino["resid"]),
            "scenario_mbags": expected * np.exp(nino["resid"]),
        }).sort_values("oni_mean", ascending=False),
        "strong_years": list(strong.index),
    }


def price_analogs(prices: pd.DataFrame, oni: pd.DataFrame, cfg: Config, start_month: int = 11,
                  horizon: int = 12) -> pd.DataFrame:
    """Arabica price change over the ``horizon`` months after November of each El Nino onset year.

    Onset years: years whose OND/NDJ ONI is at or above the El Nino threshold.
    """
    thr = cfg.raw["enso"]["el_nino_threshold"]
    strong = cfg.raw["enso"]["strong_threshold"]
    o = oni[oni["season"] == "NDJ"].set_index("year")["oni"]
    pr = prices.set_index("date")["arabica"]
    rows = []
    for year, val in o.items():
        start = pd.Timestamp(year=year, month=start_month, day=1)
        end = start + pd.DateOffset(months=horizon)
        if start not in pr.index or end not in pr.index:
            continue
        rows.append({"onset_year": year, "oni_ndj": val,
                     "enso_class": "Strong El Niño" if val >= strong else ("El Niño" if val >= thr else "other"),
                     "price_change_pct": pr.loc[end] / pr.loc[start] - 1})
    return pd.DataFrame(rows).set_index("onset_year")


def price_fan(prices: pd.DataFrame, col: str = "arabica", horizon: int = 12,
              quantiles: tuple[float, ...] = (0.1, 0.25, 0.5, 0.75, 0.9)) -> pd.DataFrame:
    """Empirical range for the price ``h`` months ahead (h = 0..horizon), from the last observation.

    For each horizon, the quantiles of all historical h-month log changes are applied to the
    latest price. This is the distribution of what *has* happened over similar horizons, not a
    model forecast: it assumes the future is as volatile as the past and has no drift beyond the
    historical median. Pass prices already converted to the display unit (e.g. EUR/kg).
    """
    s = prices.dropna(subset=[col]).set_index("date")[col]
    lp = np.log(s)
    last_date, last = s.index[-1], s.iloc[-1]
    rows = []
    for h in range(horizon + 1):
        changes = (lp.shift(-h) - lp).dropna() if h else pd.Series([0.0])
        row = {"date": last_date + pd.DateOffset(months=h), "h": h}
        row.update({f"q{int(q * 100)}": float(last * np.exp(changes.quantile(q))) for q in quantiles})
        rows.append(row)
    fan = pd.DataFrame(rows)
    fan.attrs.update(start=float(last), start_date=last_date, n_obs=int(len(lp) - horizon))
    return fan
