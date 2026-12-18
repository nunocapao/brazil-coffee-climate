"""Quick-look summary of the processed data: a coverage table and a few figures.

These are sanity-check figures for phase 1, not the exploratory analysis.
"""
from __future__ import annotations

import logging

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

from .config import Config

log = logging.getLogger(__name__)

# Validated categorical palette (fixed order; colour follows the entity).
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight",
    "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.edgecolor": TEXT_2, "axes.labelcolor": TEXT_2,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "text.color": TEXT,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "legend.frameon": False, "lines.linewidth": 2,
})


def _label_end(ax, x, y, text, color_text=TEXT):
    ax.annotate(text, (x, y), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=9, color=color_text)


def fig_prices(prices: pd.DataFrame, cfg: Config) -> None:
    fig, ax = plt.subplots(figsize=(10, 4))
    for i, col in enumerate(["arabica", "robusta"]):
        s = prices.dropna(subset=[col])
        ax.plot(s["date"], s[col], color=SERIES[i], label=col.capitalize())
        _label_end(ax, s["date"].iloc[-1], s[col].iloc[-1], col.capitalize())
    ax.set_title("Monthly coffee prices (IMF via FRED)")
    ax.set_ylabel("US cents per pound")
    ax.legend(loc="upper left")
    fig.text(0, -0.02, "Arabica = Other Mild Arabicas (PCOFFOTMUSDM); Robusta = PCOFFROBUSDM.",
             fontsize=8, color=TEXT_2)
    fig.savefig(cfg.figures_dir / "01_prices_monthly.png")
    plt.close(fig)


def fig_production(prod: pd.DataFrame, cfg: Config, since: int = 1990) -> None:
    p = prod[prod["market_year"] >= since]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    x = p["market_year"]
    w = 0.8
    ara = p["arabica_production"] / 1000
    rob = p["robusta_production"] / 1000
    alpha = p["preliminary"].map({True: 0.45, False: 1.0})
    for xi, a, r, al in zip(x, ara, rob, alpha):
        ax.bar(xi, a, width=w, color=SERIES[0], alpha=al, edgecolor="white", linewidth=1)
        ax.bar(xi, r, bottom=a, width=w, color=SERIES[1], alpha=al, edgecolor="white", linewidth=1)
    ax.legend(handles=[Patch(color=SERIES[0], label="Arabica"),
                       Patch(color=SERIES[1], label="Robusta (conilon)")], loc="upper left")
    ax.set_title("Brazil coffee production by USDA market year")
    ax.set_ylabel("million 60-kg bags")
    ax.set_xlabel("Market year (Y = crop Y/Y+1, harvested mid-Y)")
    fig.text(0, -0.04, "Source: USDA FAS PSD Online. Faded bars = preliminary estimates/forecasts. "
             "Note the on/off-year alternation (bienniality) in arabica.", fontsize=8, color=TEXT_2)
    fig.savefig(cfg.figures_dir / "02_production_annual.png")
    plt.close(fig)


def fig_climatology(weather: pd.DataFrame, cfg: Config) -> None:
    names = {r.key: r.name for r in cfg.regions}
    w = weather.assign(month=weather["date"].dt.month, year=weather["date"].dt.year)
    monthly = w.groupby(["region", "year", "month"])[["precip", "et0"]].sum().reset_index()
    clim = monthly.groupby(["region", "month"])[["precip", "et0"]].mean().reset_index()
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.5), sharey=True)
    for ax, (key, g) in zip(axes.flat, clim.groupby("region", sort=False)):
        ax.bar(g["month"], g["precip"], color=SERIES[0], width=0.75, label="Precipitation")
        ax.plot(g["month"], g["et0"], color=SERIES[1], marker="o", ms=4, label="ET0")
        ax.set_title(names.get(key, key), fontsize=10)
        ax.set_xticks(range(1, 13), list("JFMAMJJASOND"))
    axes[0, 0].set_ylabel("mm / month")
    axes[1, 0].set_ylabel("mm / month")
    axes[0, 0].legend(loc="upper center")
    period = f"{weather['date'].min():%Y}-{weather['date'].max():%Y}"
    fig.suptitle(f"Monthly climatology, {period} (Open-Meteo / ERA5)", x=0.01, ha="left",
                 fontweight="bold")
    fig.tight_layout()
    fig.savefig(cfg.figures_dir / "03_climatology_precip_et0.png")
    plt.close(fig)


def fig_extremes(weather: pd.DataFrame, cfg: Config) -> None:
    names = {r.key: r.name.split(" (")[0] for r in cfg.regions}
    w = weather.assign(year=weather["date"].dt.year)
    last_full = w.groupby("year")["date"].max().dt.month.eq(12)
    w = w[w["year"].isin(last_full[last_full].index)]
    stats = w.groupby(["region", "year"]).agg(
        min_tmin=("tmin", "min"),
        hot_days=("tmax", lambda s: (s > 32).sum()),
    ).reset_index()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    panels = [("min_tmin", axes[0], "Coldest night of the year (frost-risk proxy)", "°C"),
              ("hot_days", axes[1], "Days with Tmax > 32 °C", "days per calendar year")]
    for col, ax, title, ylabel in panels:
        for i, key in enumerate(names):
            g = stats[stats["region"] == key]
            ax.plot(g["year"], g[col], color=SERIES[i], label=names[key])
        ax.set_title(title, fontsize=11)
        ax.set_ylabel(ylabel)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=4,
               bbox_to_anchor=(0.5, 1.07), fontsize=9)
    fig.text(0, -0.03, "Grid-point reanalysis smooths local extremes: on the 20 Jul 2021 frost the Sul de Minas "
             "grid Tmin was 4.2 °C, although frost hit the farms. Use relative thresholds, not absolute ones.",
             fontsize=8, color=TEXT_2)
    fig.tight_layout()
    fig.savefig(cfg.figures_dir / "04_extreme_days.png")
    plt.close(fig)


def make_all(cfg: Config) -> None:
    proc = cfg.processed_dir
    prices = pd.read_parquet(proc / "prices_monthly.parquet")
    prod = pd.read_parquet(proc / "production_annual.parquet")
    fig_prices(prices, cfg)
    fig_production(prod, cfg)
    weather_path = proc / "weather_daily.parquet"
    if weather_path.exists():
        weather = pd.read_parquet(weather_path)
        fig_climatology(weather, cfg)
        fig_extremes(weather, cfg)
    else:
        log.warning("no weather data yet: skipping weather figures")
    log.info("figures written to %s", cfg.figures_dir)
