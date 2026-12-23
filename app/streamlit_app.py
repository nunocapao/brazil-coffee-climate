"""Brazilian coffee: climate, harvests and price shocks (interactive dashboard).

Run from the project root, after ``python scripts/run_ingestion.py``:

    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from coffee_climate import modeling as md  # noqa: E402
from coffee_climate import phases as ph  # noqa: E402
from coffee_climate import scenario as sc  # noqa: E402
from coffee_climate.config import load_config  # noqa: E402

# Validated categorical palette (fixed order, colour follows the entity) and a red-grey-blue diverging pair.
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
RED, GREY, TEXT_2 = "#b8322f", "#9c9c9c", "#666666"
REGION_COLORS = {"sul_de_minas": BLUE, "cerrado_mineiro": ORANGE, "mogiana": AQUA, "espirito_santo": YELLOW}
DIVERGING = [[0, RED], [0.5, "#efefef"], [1, "#1b64be"]]
PHASES = ["frost_winter", "flowering", "bean_filling", "maturation"]
PHASE_LABEL = {"frost_winter": "Frost winter (Jun–Aug, Y−1)", "flowering": "Flowering (Sep–Nov, Y−1)",
               "bean_filling": "Bean filling (Dec–Mar)", "maturation": "Maturation (Apr–May)"}
EVENTS = {"1994-06": "1994 frosts", "2014-01": "2014 drought", "2021-07": "Jul 2021 frost",
          "2024-09": "2024 dry flowering"}
BASE = "Trend + bienniality (baseline)"
LB_KG = 0.45359237      # kg per pound
BAG_T = 0.06            # tonnes per 60-kg bag

st.set_page_config(page_title="Coffee × Climate · Brazil", page_icon="☕", layout="wide")


def layout(fig: go.Figure, title: str = "", height: int = 380, **kw) -> go.Figure:
    kw.setdefault("hovermode", "x unified")
    fig.update_layout(title=dict(text=title, x=0, font=dict(size=15)), height=height,
                      margin=dict(l=10, r=10, t=50 if title else 20, b=10),
                      legend=dict(orientation="h", y=-0.15), plot_bgcolor="rgba(0,0,0,0)", **kw)
    fig.update_xaxes(showgrid=False, linecolor=TEXT_2)
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.2)", zeroline=False)
    return fig


# ----------------------------------------------------------------------------- data
@st.cache_resource
def get_cfg():
    return load_config(ROOT / "config.yaml")


SNAPSHOT = ROOT / "app" / "data"   # versioned copy used when deployed (scripts/export_app_snapshot.py)


@st.cache_data
def load() -> dict[str, pd.DataFrame]:
    """Local processed data if present (fresh runs), otherwise the versioned snapshot."""
    names = ["weather_daily", "prices_monthly", "production_annual", "enso_oni"]
    local = ROOT / get_cfg().raw["paths"]["processed"]
    for folder in (local, SNAPSHOT):
        if all((folder / f"{n}.parquet").exists() for n in names):
            return {n: pd.read_parquet(folder / f"{n}.parquet") for n in names}
    st.error("No data found. Run `python scripts/run_ingestion.py` (and `scripts/export_app_snapshot.py`).")
    st.stop()


@st.cache_data
def phase_table() -> pd.DataFrame:
    cfg, d = get_cfg(), load()
    w = d["weather_daily"]
    w = w[w["date"] >= pd.Timestamp(cfg.analysis_start)]
    feat = ph.add_anomalies(ph.phase_features(w, cfg), ref_years=(2001, 2024))
    groups = cfg.raw["region_groups"]
    return pd.concat([feat, ph.group_mean(feat, groups["arabica"], "arabica (mean)")], ignore_index=True)


@st.cache_data
def oos_predictions() -> pd.DataFrame:
    d = load()
    return md.expanding_window(d["production_annual"], d["weather_daily"], get_cfg(), first_test=2011)


@st.cache_data
def scenario(metric_units: bool):
    cfg, d = get_cfg(), load()
    enso = sc.enso_by_market_year(d["enso_oni"], cfg)
    preds = oos_predictions()
    base = preds[(preds.model == BASE) & ~preds.preliminary]
    S = sc.production_scenario(d["production_annual"], enso, base.y - base.pred, target_year=2027)
    pa = sc.price_analogs(to_display_prices(d["prices_monthly"], metric_units), d["enso_oni"], cfg)
    return enso, S, pa


def to_display_prices(prices: pd.DataFrame, metric_units: bool) -> pd.DataFrame:
    """US cents/lb (as published) or EUR/kg (converted with the monthly USD/EUR rate, from 1999)."""
    if not metric_units:
        return prices
    out = prices.copy()
    for col in ("arabica", "robusta"):
        out[col] = prices[col] / 100 / LB_KG / prices["usd_per_eur"]
    return out.dropna(subset=["arabica"])


cfg, data = get_cfg(), load()
prod, weather, oni = data["production_annual"], data["weather_daily"], data["enso_oni"]
names = {r.key: r.name for r in cfg.regions}

with st.sidebar:
    units = st.radio("Units", ["Metric · €/kg, tonnes", "Original · US¢/lb, 60-kg bags"])
METRIC = units.startswith("Metric")
if METRIC and "usd_per_eur" not in data["prices_monthly"]:
    st.sidebar.warning("No USD/EUR rate in the data; showing original units. Re-run the ingestion.")
    METRIC = False
prices = to_display_prices(data["prices_monthly"], METRIC)
PX_UNIT = "€/kg" if METRIC else "US¢/lb"
PX_FMT = "{:.2f}" if METRIC else "{:.0f}"
Q_UNIT = "thousand tonnes" if METRIC else "M 60-kg bags"
Q_SHORT = "kt" if METRIC else "M bags"


def qty(thousand_bags):
    """USDA thousand 60-kg bags -> thousand tonnes or million bags."""
    return thousand_bags * BAG_T if METRIC else thousand_bags / 1000


with st.sidebar:
    if METRIC:
        st.caption("Prices are published in US cents per pound. Converted with 1 lb = 0.4536 kg and the monthly "
                   "USD/EUR rate (FRED EXUSEU), so euro prices start in 1999 and their changes include the "
                   "exchange rate. Production: 1 bag = 60 kg. Statistics in the notebooks are in USD.")
    else:
        st.caption("Units as published: IMF prices in US cents per pound; USDA production in 60-kg bags.")

st.title("☕ Brazilian coffee: climate, harvests and price shocks")
st.caption("How much does weather in Brazil's coffee regions explain production and price shocks? "
           "Open data (Open-Meteo/ERA5, USDA PSD, IMF via FRED, NOAA ONI). Not a price-forecasting tool.")

tab_over, tab_weather, tab_model, tab_price, tab_enso = st.tabs(
    ["Overview", "Weather by phase", "Production model", "Prices & events", "El Niño 2026/27"])

# ----------------------------------------------------------------------------- overview
with tab_over:
    last_px = prices.dropna(subset=["arabica"]).iloc[-1]
    yoy = prices.set_index("date")["arabica"].pct_change(12).iloc[-1]
    p = prod.set_index("market_year")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"Arabica price, {last_px.date:%b %Y}", f"{PX_FMT.format(last_px.arabica)} {PX_UNIT}",
              f"{yoy:+.0%} vs a year ago")
    c2.metric(f"Brazil arabica, MY {p.index.max()} (prelim.)",
              f"{qty(p.arabica_production.iloc[-1]):,.0f} {Q_SHORT}" if METRIC
              else f"{qty(p.arabica_production.iloc[-1]):.1f} {Q_SHORT}")
    c3.metric("Brazil share of world output", f"{p.brazil_share_world.iloc[-1]:.0%}")
    c4.metric(f"ONI, {oni.iloc[-1].season} {oni.iloc[-1].year}", f"{oni.iloc[-1].oni:+.1f} °C", "El Niño", delta_color="off")

    left, right = st.columns(2)
    with left:
        fig = go.Figure()
        fig.add_scatter(x=prices.date, y=prices.arabica, name="Arabica", line=dict(color=BLUE, width=2))
        fig.add_scatter(x=prices.date, y=prices.robusta, name="Robusta", line=dict(color=ORANGE, width=2))
        for d, txt in EVENTS.items():
            if pd.Timestamp(d) < prices.date.min():
                continue
            fig.add_vline(x=pd.Timestamp(d), line=dict(color=GREY, dash="dot", width=1))
            fig.add_annotation(x=pd.Timestamp(d), y=1.02, yref="paper", text=txt, showarrow=False,
                               font=dict(size=10), xanchor="right")
        st.plotly_chart(layout(fig, f"Monthly prices ({PX_UNIT})"), width="stretch")
    with right:
        pp = p.loc[1990:]
        fig = go.Figure()
        op = np.where(pp.preliminary, 0.45, 1.0)
        fig.add_bar(x=pp.index, y=qty(pp.arabica_production), name="Arabica", marker=dict(color=BLUE, opacity=op))
        fig.add_bar(x=pp.index, y=qty(pp.robusta_production), name="Robusta", marker=dict(color=ORANGE, opacity=op))
        fig.update_layout(barmode="stack", bargap=0.15)
        st.plotly_chart(layout(fig, f"Brazil production by USDA market year ({Q_UNIT}; faded = preliminary)"),
                        width="stretch")
    st.markdown(
        "**Key findings.** Trend + bienniality explain ~70% of arabica's year-to-year variation. Weather "
        "features add association in-sample but **no out-of-sample skill**. Shortfalls concentrate in extreme "
        "years (2014 drought, 2021 frost, 2023 hot flowering). Prices react to weather *news* at the event, "
        "months before the smaller crop is harvested.")

# ----------------------------------------------------------------------------- weather by phase
with tab_weather:
    pt = phase_table()
    c1, c2 = st.columns([1, 1])
    region = c1.selectbox("Region", ["arabica (mean)"] + list(names), format_func=lambda k: names.get(k, k))
    metric = c2.selectbox("Variable", ["water_balance_anom", "tmax_mean_anom", "precip_anom", "hot_days",
                                       "cold_nights", "tmin_min"],
                          format_func=lambda m: {"water_balance_anom": "Water balance anomaly (rain − ET0, mm)",
                                                 "tmax_mean_anom": "Mean Tmax anomaly (°C)",
                                                 "precip_anom": "Rain anomaly (mm)",
                                                 "hot_days": "Hot days (> own p95 summer Tmax)",
                                                 "cold_nights": "Cold nights (< own p5 winter Tmin)",
                                                 "tmin_min": "Coldest night (°C)"}[m])
    g = pt[pt.region == region].pivot_table(index="phase", columns="market_year", values=metric).reindex(PHASES)
    is_anom = metric.endswith("_anom")
    lim = float(np.nanmax(np.abs(g.values))) if is_anom else None
    scale = DIVERGING if metric != "tmax_mean_anom" else [[0, "#1b64be"], [0.5, "#efefef"], [1, RED]]
    fig = go.Figure(go.Heatmap(z=g.values, x=g.columns, y=[PHASE_LABEL[p] for p in g.index],
                               colorscale=scale if is_anom else "Blues", zmid=0 if is_anom else None,
                               zmin=-lim if is_anom else None, zmax=lim if is_anom else None,
                               hovertemplate="MY %{x}<br>%{y}<br>%{z:.1f}<extra></extra>"))
    st.plotly_chart(layout(fig, "Weather by phenological phase and the market year it feeds into", height=320),
                    width="stretch")
    st.caption("Market year Y = crop harvested in mid-Y (USDA Y/Y+1). Anomalies vs 2001–2024. Extremes use "
               "relative thresholds because reanalysis smooths frost (20 Jul 2021: Tmin 4.2 °C at the grid point).")

    yr = st.slider("Daily detail: season starting in", 2000, int(weather.date.dt.year.max()), 2021)
    reg_key = region if region in names else "sul_de_minas"
    wd = weather[(weather.region == reg_key) & weather.date.between(f"{yr}-06-01", f"{yr + 1}-05-31")]
    fig = go.Figure()
    fig.add_bar(x=wd.date, y=wd.precip, name="Rain (mm)", marker_color="#84b9f3", yaxis="y2")
    fig.add_scatter(x=wd.date, y=wd.tmax, name="Tmax", line=dict(color=RED, width=1.5))
    fig.add_scatter(x=wd.date, y=wd.tmin, name="Tmin", line=dict(color=BLUE, width=1.5))
    fig.update_layout(yaxis=dict(title="°C"), yaxis2=dict(title="rain, mm", overlaying="y", side="right",
                                                          showgrid=False))
    st.plotly_chart(layout(fig, f"{names[reg_key]}: daily weather, Jun {yr} – May {yr + 1}"), width="stretch")

# ----------------------------------------------------------------------------- production model
with tab_model:
    preds = oos_predictions()
    scores = md.score(preds, baseline=BASE)
    st.markdown("Each market year from 2011 is predicted by models fitted **only on earlier years** "
                "(expanding window, weather thresholds recomputed per fold). Skill = 1 − MSE / MSE(baseline).")
    show = st.multiselect("Models", list(preds.model.unique()),
                          default=[BASE, "Baseline + climate (ridge)", "Naive biennial (Y-2 + growth)"])
    act = preds.drop_duplicates("market_year").set_index("market_year")
    fig = go.Figure()
    fig.add_scatter(x=act.index, y=qty(np.exp(act.y)), mode="markers", name="Actual (USDA)",
                    marker=dict(color="#191919", size=9, symbol=np.where(act.preliminary, "circle-open", "circle")))
    palette = [GREY, BLUE, AQUA, ORANGE, YELLOW, RED]
    for i, m in enumerate(show):
        s = preds[preds.model == m].set_index("market_year")
        fig.add_scatter(x=s.index, y=qty(np.exp(s.pred)), name=m,
                        line=dict(color=palette[i % len(palette)], width=2, dash="dash" if m == BASE else "solid"))
    st.plotly_chart(layout(fig, f"Out-of-sample predictions, arabica ({Q_UNIT}; open circles = preliminary)"),
                    width="stretch")
    st.dataframe(scores.style.format({"MAE_%": "{:.1f}", "RMSE_%": "{:.1f}", "skill_vs_baseline": "{:+.2f}",
                                      "skill_CI90_low": "{:+.2f}", "skill_CI90_high": "{:+.2f}"}),
                 hide_index=True, width="stretch")
    st.info("No weather model beats trend + bienniality out of sample with 14 test years. In-sample, weather "
            "explains ~40% of the residual variance, which shows how easily this little data overfits.")

# ----------------------------------------------------------------------------- prices & events
with tab_price:
    available = {d: t for d, t in EVENTS.items() if pd.Timestamp(d) - pd.DateOffset(months=6) >= prices.date.min()}
    if len(available) < len(EVENTS):
        st.caption("Events before 1999 are only available in original units (no euro yet).")
    ev = st.multiselect("Events", list(available.values()), default=list(available.values()))
    months = st.slider("Months after the event", 6, 24, 18)
    pr = prices.set_index("date")["arabica"]
    fig = go.Figure()
    for i, (d, txt) in enumerate(EVENTS.items()):
        if txt not in ev:
            continue
        t = pd.Timestamp(d)
        win = pr.loc[t - pd.DateOffset(months=6): t + pd.DateOffset(months=months)]
        rel = (win.index.year - t.year) * 12 + (win.index.month - t.month)
        fig.add_scatter(x=rel, y=100 * win / pr.loc[t], name=txt, line=dict(color=[BLUE, ORANGE, AQUA, YELLOW][i], width=2))
    fig.add_vline(x=0, line=dict(color=GREY, width=1))
    fig.add_hline(y=100, line=dict(color=GREY, width=1))
    fig.update_xaxes(title="months from event")
    st.plotly_chart(layout(fig, f"Arabica price in {PX_UNIT} around weather events (event month = 100)"),
                    width="stretch")
    st.markdown("Prices jump **at the weather event**, months before the smaller crop is harvested. "
                "Across all years, the annual Brazilian supply surprise explains only ~4–7% of annual "
                "price changes, and monthly grid-point weather extremes ~1% of monthly moves.")

# ----------------------------------------------------------------------------- El Niño
with tab_enso:
    enso, S, pa = scenario(METRIC)
    k = BAG_T * 1000 if METRIC else 1.0   # scenario values are in M bags
    st.warning("Scenario, not a forecast. The 2026/27 El Niño affects the flowering (Sep–Nov 2026) and bean "
               "filling (Dec 2026 – Mar 2027) of the crop harvested in mid-2027 (USDA market year 2027).")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Baseline, MY 2027 (off-year)", f"{S['baseline'] * k:,.0f} {Q_SHORT}" if METRIC
              else f"{S['baseline']:.1f} {Q_SHORT}")
    c2.metric("Normal range (p10–p90)", f"{S['baseline_p10'] * k:,.0f}–{S['baseline_p90'] * k:,.0f} {Q_SHORT}")
    lo, hi = S["el_nino_shift_ci"]
    c3.metric("Avg. El Niño residual", f"{S['el_nino_shift_pct']:+.0%}", f"90% CI {lo:+.0%} to {hi:+.0%}",
              delta_color="off")
    c4.metric("Strong analogs", " / ".join(f"{y}: {S['analogs'].loc[y, 'residual_pct']:+.0%}" for y in S["strong_years"]))

    o = oni.set_index("date")["oni"].loc["1980":]
    fig = go.Figure()
    fig.add_scatter(x=o.index, y=o.clip(lower=0), fill="tozeroy", line=dict(width=0), fillcolor="rgba(244,114,48,0.5)",
                    name="El Niño side", hoverinfo="skip")
    fig.add_scatter(x=o.index, y=o.clip(upper=0), fill="tozeroy", line=dict(width=0), fillcolor="rgba(37,125,224,0.45)",
                    name="La Niña side", hoverinfo="skip")
    fig.add_scatter(x=o.index, y=o, line=dict(color="#191919", width=1), name="ONI")
    for thr in (0.5, 1.5, -0.5):
        fig.add_hline(y=thr, line=dict(color=GREY, dash="dot", width=1))
    st.plotly_chart(layout(fig, "Oceanic Niño Index (NOAA CPC), °C", height=300), width="stretch")

    left, right = st.columns(2)
    with left:
        a = S["analogs"].reset_index()
        fig = go.Figure()
        fig.add_shape(type="rect", x0=-0.4, x1=0.4, y0=S["baseline_p10"] * k, y1=S["baseline_p90"] * k,
                      fillcolor="rgba(156,156,156,0.2)", line=dict(color=GREY))
        fig.add_shape(type="line", x0=-0.4, x1=0.4, y0=S["baseline"] * k, y1=S["baseline"] * k,
                      line=dict(color="#191919", width=3))
        fig.add_scatter(x=np.full(len(a), 0.6), y=a.scenario_mbags * k, mode="markers+text",
                        text=a.market_year.astype(str), textposition="middle right",
                        marker=dict(size=10, color=[RED if c == "Strong El Niño" else ORANGE for c in a.enso_class]),
                        name="El Niño analogs", hovertemplate="as in %{text}: %{y:,.1f} " + Q_SHORT + "<extra></extra>")
        fig.update_xaxes(visible=False, range=[-0.6, 1.2])
        fig.update_yaxes(title=Q_UNIT)
        st.plotly_chart(layout(fig, "MY 2027 arabica: baseline, normal range, analogs"), width="stretch")
    with right:
        fig = go.Figure()
        for cls, color in [("other", GREY), ("El Niño", ORANGE), ("Strong El Niño", RED)]:
            d = pa[pa.enso_class == cls]
            fig.add_box(x=d.price_change_pct * 100, name=cls, marker_color=color, boxpoints="all", jitter=0.4,
                        pointpos=0, text=d.index.astype(str), hovertemplate="%{text}: %{x:+.0f}%<extra></extra>")
        fig.update_xaxes(title=f"arabica price change in {PX_UNIT}, Nov → Nov+12 (%)")
        st.plotly_chart(layout(fig, f"Price after El Niño onsets ({pa.index.min()}–{pa.index.max()})",
                               hovermode="closest"),
                        width="stretch")
    st.markdown(
        "**Reading.** The El Niño signal on Brazilian arabica is smaller than the normal uncertainty, and the "
        "strong analogs disagree. The 2026 flowering is already observed: **wet and slightly cool** (the "
        "opposite of the hot 2015 and 2023 flowerings), which is favourable. The open risk is heat or dry spells "
        "during **bean filling, Jan–Mar 2027**.")

st.divider()
st.caption("Code and method: notebooks 02–04 in the repository. Data: Open-Meteo (ERA5, CC BY 4.0), USDA FAS PSD, "
           "IMF via FRED, NOAA CPC. Built as a learning/portfolio project.")
