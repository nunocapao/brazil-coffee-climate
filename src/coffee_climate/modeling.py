"""Production models with strict temporal validation.

Target: ``log(arabica production)`` per USDA market year. Every model is
evaluated with an expanding window: to predict market year ``Y`` it is fitted
only on market years ``< Y``, and the weather features themselves (relative
thresholds and anomalies) are recomputed from data that was available before
year ``Y``'s weather season started. Nothing from the test year or the future
leaks into training.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from . import phases as ph
from .config import Config

# A short list chosen from agronomy, not from the exploratory screen
# (choosing the top in-sample correlations would leak the test years).
CLIMATE_FEATURES = [
    "flowering__hot_days",              # heat aborts flowers
    "flowering__water_balance_anom",    # dry flowering -> poor fruit set
    "bean_filling__water_balance_anom", # drought during bean filling -> small beans
    "bean_filling__hot_days",           # heat during bean filling
    "frost_winter__cold_nights",        # relative frost proxy
    "frost_winter__water_balance_anom", # dry winter -> stressed trees before flowering
]


def base_frame(prod: pd.DataFrame, first_year: int = 2001) -> pd.DataFrame:
    """Target and deterministic regressors (trend, on-year dummy)."""
    p = prod.set_index("market_year")
    df = pd.DataFrame({
        "y": np.log(p["arabica_production"]),
        "preliminary": p["preliminary"],
    }).loc[first_year:]
    df["t"] = df.index - 2000
    df["on"] = (df.index % 2 == 0).astype(int)  # even market years are on-years (phase 2)
    return df


def climate_matrix(weather: pd.DataFrame, cfg: Config, test_year: int,
                   features: list[str] = CLIMATE_FEATURES) -> pd.DataFrame:
    """Phase features for all market years, using only information available before ``test_year``.

    Thresholds use calendar years up to ``test_year - 2`` (the test year's
    weather season starts in June of ``test_year - 1``); anomalies use market
    years before ``test_year``.
    """
    weather = weather[weather["date"] >= pd.Timestamp(cfg.analysis_start)]
    first = int(weather["date"].dt.year.min())
    feat = ph.phase_features(weather, cfg, ref_years=(first, test_year - 2))
    feat = ph.add_anomalies(feat, ref_years=(first, test_year - 1))
    ara = ph.group_mean(feat, cfg.raw["region_groups"]["arabica"], "arabica")
    cols = sorted({f.split("__")[1] for f in features})
    return ph.wide(ara, cols)[features]


# --- models ------------------------------------------------------------------
# Each model: fit(train_df, X_train) -> predict(test_df, X_test) -> log prediction.

@dataclass
class Model:
    name: str
    uses_climate: bool
    fit_predict: Callable[[pd.DataFrame, pd.DataFrame | None, pd.DataFrame, pd.DataFrame | None], float]


def _mean(tr, Xtr, te, Xte):
    return float(tr["y"].mean())


def _naive_biennial(tr, Xtr, te, Xte):
    # Same point of the cycle two years earlier, scaled by the average 2-year growth.
    y = tr["y"]
    year = te.index[0]
    growth = (y - y.shift(2)).mean()
    return float(y.loc[year - 2] + growth)


def _trend_biennial(tr, Xtr, te, Xte):
    m = LinearRegression().fit(tr[["t", "on"]], tr["y"])
    return float(m.predict(te[["t", "on"]])[0])


def _residual_model(make_est):
    """Fit trend + bienniality, then model its residuals from climate features."""
    def fit_predict(tr, Xtr, te, Xte):
        base = LinearRegression().fit(tr[["t", "on"]], tr["y"])
        resid = tr["y"] - base.predict(tr[["t", "on"]])
        est = make_est().fit(Xtr.values, resid.values)
        return float(base.predict(te[["t", "on"]])[0] + est.predict(Xte.values)[0])
    return fit_predict


def ridge():
    return make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-1, 3, 30)))


def _stress_indices(Z: np.ndarray) -> np.ndarray:
    """Two agronomic composites from standardized features (column order of CLIMATE_FEATURES).

    heat  = flowering hot days + bean-filling hot days
    water = flowering + bean-filling water balance anomalies
    """
    cols = {f: i for i, f in enumerate(CLIMATE_FEATURES)}
    heat = Z[:, cols["flowering__hot_days"]] + Z[:, cols["bean_filling__hot_days"]]
    water = Z[:, cols["flowering__water_balance_anom"]] + Z[:, cols["bean_filling__water_balance_anom"]]
    return np.column_stack([heat, water])


def stress_ols():
    return make_pipeline(StandardScaler(), FunctionTransformer(_stress_indices), LinearRegression())


def gbr():
    return GradientBoostingRegressor(n_estimators=150, max_depth=2, learning_rate=0.05,
                                     subsample=0.8, min_samples_leaf=3, random_state=0)


MODELS = [
    Model("Mean (no trend)", False, _mean),
    Model("Naive biennial (Y-2 + growth)", False, _naive_biennial),
    Model("Trend + bienniality (baseline)", False, _trend_biennial),
    Model("Baseline + climate (ridge)", True, _residual_model(ridge)),
    Model("Baseline + heat/water indices (OLS)", True, _residual_model(stress_ols)),
    Model("Baseline + climate (gradient boosting)", True, _residual_model(gbr)),
]


def expanding_window(prod: pd.DataFrame, weather: pd.DataFrame, cfg: Config,
                     first_test: int = 2011, last_test: int | None = None,
                     models: list[Model] = MODELS, features: list[str] = CLIMATE_FEATURES) -> pd.DataFrame:
    """One out-of-sample prediction per (model, test year).

    The first test year leaves 10 final seasons (2001-2010) for the first fit.
    """
    base = base_frame(prod)
    last_test = last_test or int(base.index.max())
    rows = []
    for year in range(first_test, last_test + 1):
        tr = base.loc[: year - 1]
        tr = tr[~tr["preliminary"]]               # never train on preliminary estimates
        te = base.loc[[year]]
        X = climate_matrix(weather, cfg, year, features)
        Xtr, Xte = X.loc[tr.index], X.loc[[year]]
        for m in models:
            pred = m.fit_predict(tr, Xtr if m.uses_climate else None, te, Xte if m.uses_climate else None)
            rows.append({"model": m.name, "market_year": year, "y": te["y"].iloc[0], "pred": pred,
                         "preliminary": bool(te["preliminary"].iloc[0]), "n_train": len(tr)})
    out = pd.DataFrame(rows)
    out["error_pct"] = np.exp(out["y"] - out["pred"]) - 1   # actual vs predicted, in %
    return out


def score(preds: pd.DataFrame, baseline: str = "Trend + bienniality (baseline)",
          n_boot: int = 2000, seed: int = 0) -> pd.DataFrame:
    """MAE/RMSE in log points, skill vs the baseline and a bootstrap 90% CI for the skill."""
    final = preds[~preds["preliminary"]]
    err = final.assign(e=final["y"] - final["pred"]).pivot(index="market_year", columns="model", values="e")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(err), size=(n_boot, len(err)))
    base_sq = err[baseline].values ** 2
    rows = []
    for m in err.columns:
        sq = err[m].values ** 2
        boot = 1 - sq[idx].mean(1) / base_sq[idx].mean(1)
        rows.append({
            "model": m,
            "n_test": len(err),
            "MAE_%": 100 * np.abs(err[m]).mean(),
            "RMSE_%": 100 * np.sqrt(sq.mean()),
            "skill_vs_baseline": 1 - sq.mean() / base_sq.mean(),
            "skill_CI90_low": np.quantile(boot, 0.05),
            "skill_CI90_high": np.quantile(boot, 0.95),
            "years_better_than_baseline": int((np.abs(err[m]) < np.abs(err[baseline])).sum()),
        })
    return pd.DataFrame(rows).sort_values("RMSE_%").reset_index(drop=True)
