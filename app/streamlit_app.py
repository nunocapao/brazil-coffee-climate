"""Brazilian coffee: climate, harvests and price shocks (interactive dashboard).

Spanish by default, with an English switch. Run from the project root, after
``python scripts/run_ingestion.py``:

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

# Streamlit re-runs this script on code changes but keeps imported modules cached, so a deploy that
# changes src/ would otherwise run new app code against old library code. Reload them on each run.
import importlib  # noqa: E402

for _mod in (ph, md, sc):
    importlib.reload(_mod)

# Validated categorical palette (fixed order, colour follows the entity) and a red-grey-blue diverging pair.
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
RED, GREY, TEXT_2 = "#b8322f", "#9c9c9c", "#666666"
DIVERGING = [[0, RED], [0.5, "#efefef"], [1, "#1b64be"]]
PHASES = ["frost_winter", "flowering", "bean_filling", "maturation"]
BASE = "Trend + bienniality (baseline)"
LB_KG = 0.45359237      # kg per pound
BAG_T = 0.06            # tonnes per 60-kg bag
EVENT_DATES = ["1994-06", "2014-01", "2021-07", "2024-09"]

# ----------------------------------------------------------------------------- texts
TXT = {
    "es": {
        "page_title": "Café × Clima · Brasil",
        "title": "☕ Café brasileño: clima, cosechas y shocks de precio",
        "caption": "¿Cuánto explica el clima de las regiones cafeteras de Brasil la producción y los shocks de "
                   "precio? Datos abiertos (Open-Meteo/ERA5, USDA PSD, FMI vía FRED, NOAA ONI). "
                   "No es una herramienta de predicción de precios.",
        "lang": "Idioma / Language",
        "units": "Unidades",
        "u_metric": "Métricas · €/kg, toneladas",
        "u_orig": "Originales · US¢/lb, sacos de 60 kg",
        "no_fx": "Sin tipo de cambio USD/EUR en los datos; se muestran las unidades originales.",
        "cap_metric": "Los precios se publican en centavos de dólar por libra. Conversión: 1 lb = 0,4536 kg y "
                      "tipo de cambio mensual USD/EUR (FRED EXUSEU); por eso los precios en euros empiezan en "
                      "1999 y sus variaciones incluyen el tipo de cambio. Producción: 1 saco = 60 kg. "
                      "Las estadísticas de los notebooks están en USD.",
        "cap_orig": "Unidades publicadas: precios del FMI en centavos de dólar por libra; producción del USDA "
                    "en sacos de 60 kg.",
        "tabs": ["Resumen", "Clima por fase", "Modelo de producción", "Precios y eventos", "El Niño 2026/27"],
        "kpi_price": "Precio arábica, {d}", "kpi_yoy": "{x} en un año",
        "kpi_prod": "Arábica de Brasil, AC {y} (prelim.)",
        "kpi_share": "Cuota de Brasil en la producción mundial", "kpi_oni": "ONI, {s} {y}",
        "el_nino": "El Niño",
        "ch_prices": "Precios mensuales ({u})", "ch_prod": "Producción de Brasil por año comercial USDA ({u}; "
                                                          "atenuado = preliminar)",
        "arabica": "Arábica", "robusta": "Robusta",
        "ov_head": "¿Dónde puede estar el precio del arábica en noviembre de 2027?",
        "ov_text": "Hoy cotiza a **{now}**. Si los próximos 12 meses se mueven como cualquier periodo de 12 meses "
                   "desde {s}, la mitad central de los casos termina entre **{q25} y {q75}** (mediana {q50}), y 8 "
                   "de cada 10 entre **{q10} y {q90}**, es decir de **{c10} a {c90}** respecto a hoy. Tras los "
                   "El Niños fuertes ({yrs}) el precio a 12 meses varió **{a}**: casos "
                   "en la mitad alta o por encima, pero son muy pocos (y en 1997, antes del euro, cayó un 28 % en "
                   "USD) como para mover la horquilla. Es un rango histórico, no una previsión; detalle en la "
                   "pestaña El Niño 2026/27.",
        "findings": "**Conclusiones.** Tendencia + bienalidad explican ~70 % de la variación anual del arábica. "
                    "Las variables climáticas muestran asociación dentro de la muestra pero **ninguna capacidad "
                    "predictiva fuera de ella**. Las caídas se concentran en años extremos (sequía de 2014, helada "
                    "de 2021, floración muy calurosa de 2023). Los precios reaccionan a la *noticia* climática en "
                    "el momento del evento, meses antes de que se coseche la cosecha menor.",
        "region": "Región", "variable": "Variable", "arabica_mean": "arábica (media)",
        "vars": {"water_balance_anom": "Anomalía del balance hídrico (lluvia − ET0, mm)",
                 "tmax_mean_anom": "Anomalía de Tmáx media (°C)", "precip_anom": "Anomalía de lluvia (mm)",
                 "hot_days": "Días calurosos (> p95 propio de Tmáx de verano)",
                 "cold_nights": "Noches frías (< p5 propio de Tmín de invierno)",
                 "tmin_min": "Noche más fría (°C)"},
        "phases": {"frost_winter": "Invierno/heladas (jun–ago, A−1)", "flowering": "Floración (sep–nov, A−1)",
                   "bean_filling": "Llenado del grano (dic–mar)", "maturation": "Maduración (abr–may)"},
        "ch_heat": "Clima por fase fenológica y año comercial al que alimenta",
        "heat_cap": "Año comercial A = cosecha recogida a mediados de A (USDA A/A+1). Anomalías frente a "
                    "2001–2024. Los extremos usan umbrales relativos porque el reanálisis suaviza las heladas "
                    "(20 jul 2021: Tmín de 4,2 °C en el punto de malla).",
        "slider": "Detalle diario: temporada que empieza en",
        "rain": "Lluvia (mm)", "ch_daily": "{r}: clima diario, jun {y} – may {y1}", "rain_axis": "lluvia, mm",
        "model_intro": "Cada año comercial desde 2011 se predice con modelos ajustados **solo con años "
                       "anteriores** (ventana expansiva; umbrales climáticos recalculados en cada paso). "
                       "Skill = 1 − ECM / ECM(referencia).",
        "models": "Modelos", "actual": "Real (USDA)",
        "ch_oos": "Predicciones fuera de muestra, arábica ({u}; círculos vacíos = preliminar)",
        "model_names": {BASE: "Tendencia + bienalidad (referencia)",
                        "Baseline + climate (ridge)": "Referencia + clima (ridge)",
                        "Baseline + heat/water indices (OLS)": "Referencia + índices calor/agua (MCO)",
                        "Baseline + climate (gradient boosting)": "Referencia + clima (gradient boosting)",
                        "Naive biennial (Y-2 + growth)": "Bienal ingenuo (A−2 + crecimiento)",
                        "Mean (no trend)": "Media (sin tendencia)"},
        "score_cols": {"model": "modelo", "n_test": "años de prueba", "MAE_%": "EAM %", "RMSE_%": "RECM %",
                       "skill_vs_baseline": "skill", "skill_CI90_low": "IC90 inf.",
                       "skill_CI90_high": "IC90 sup.", "years_better_than_baseline": "años mejor que ref."},
        "model_info": "Ningún modelo climático supera a tendencia + bienalidad fuera de muestra (14 años de "
                      "prueba). Dentro de la muestra, el clima explica ~40 % de la varianza residual: así de "
                      "fácil es sobreajustar con tan pocos datos.",
        "events": "Eventos", "months_after": "Meses después del evento",
        "pre1999": "Los eventos anteriores a 1999 solo están disponibles en unidades originales (aún no había euro).",
        "event_names": {"1994-06": "Heladas de 1994", "2014-01": "Sequía de 2014", "2021-07": "Helada jul 2021",
                        "2024-09": "Floración seca 2024"},
        "months_from": "meses desde el evento",
        "ch_event": "Precio del arábica en {u} alrededor de eventos climáticos (mes del evento = 100)",
        "price_text": "Los precios saltan **en el momento del evento climático**, meses antes de la cosecha. "
                      "En el conjunto de años, la sorpresa de oferta de Brasil explica solo ~4–7 % de las "
                      "variaciones anuales de precio, y los extremos climáticos de la malla ~1 % de los "
                      "movimientos mensuales.",
        "enso_warn": "Escenario, no previsión. El Niño 2026/27 afecta a la floración (sep–nov 2026) y al llenado "
                     "del grano (dic 2026 – mar 2027) de la cosecha que se recoge a mediados de 2027 "
                     "(año comercial USDA 2027).",
        "sec_prod": "Producción 2027", "sec_price": "Precio: rango de escenarios a noviembre de 2027",
        "m_base": "Referencia, AC 2027 (año bajo)", "m_range": "Rango normal (p10–p90)",
        "m_shift": "Residuo medio en años El Niño", "m_ci": "IC 90 % {a} a {b}", "m_strong": "Análogos fuertes",
        "ch_oni": "Índice Oceánico El Niño (NOAA CPC), °C", "oni_pos": "lado El Niño", "oni_neg": "lado La Niña",
        "ch_scen": "Arábica AC 2027: referencia, rango normal y análogos", "analogs": "análogos El Niño",
        "as_in": "como en",
        "enso_classes": {"Strong El Niño": "El Niño fuerte", "El Niño": "El Niño débil/moderado",
                         "other": "otros años"},
        "ch_analog_price": "Precio tras el inicio de El Niño ({a}–{b})",
        "x_analog": "variación del precio del arábica en {u}, nov → nov+12 (%)",
        "p_now": "Precio actual ({d})", "p_med": "Mediana a nov 2027", "p_mid": "Rango central (p25–p75)",
        "p_wide": "Rango amplio (p10–p90)",
        "ch_fan": "Arábica ({u}): rango histórico de variaciones a 12 meses aplicado al precio actual",
        "fan_hist": "Histórico", "fan_med": "Mediana histórica", "fan_50": "50 % central", "fan_80": "80 % central",
        "fan_analog": "Si se repite un El Niño fuerte ({y})",
        "fan_note": "**Cómo leerlo.** No es una previsión: aplica al precio de {d} ({p}) todas las variaciones a "
                    "12 meses observadas desde {s} ({n} meses). En 8 de cada 10 años el precio terminó dentro "
                    "del rango p10–p90. Los puntos rojos repiten lo ocurrido tras los 4 El Niños fuertes con "
                    "datos de precio; son solo 4 casos y apuntan en direcciones opuestas. La expectativa del "
                    "propio mercado está en la curva de futuros del ICE (contrato «KC», diciembre 2027), que "
                    "este proyecto no descarga.",
        "fan_fx": " En €/kg se supone el tipo de cambio histórico ya incluido en las variaciones.",
        "reading": "**Lectura.** La señal de El Niño en el arábica brasileño es menor que la incertidumbre normal "
                   "y los análogos fuertes no coinciden. La floración de 2026 ya se ha observado: **húmeda y algo "
                   "fresca** (lo contrario de las floraciones calurosas de 2015 y 2023), lo que es favorable. El "
                   "riesgo abierto es el calor o la sequía durante el **llenado del grano, ene–mar 2027**.",
        "footer": "Código y método: notebooks 02–04 del repositorio. Datos: Open-Meteo (ERA5, CC BY 4.0), USDA "
                  "FAS PSD, FMI vía FRED, NOAA CPC. Proyecto de aprendizaje/portfolio.",
        "missing": "No hay datos. Ejecuta `python scripts/run_ingestion.py` (y `scripts/export_app_snapshot.py`).",
        "q_unit_metric": "miles de toneladas", "q_unit_orig": "millones de sacos de 60 kg",
        "q_short_metric": "kt", "q_short_orig": "M sacos",
    },
    "en": {
        "page_title": "Coffee × Climate · Brazil",
        "title": "☕ Brazilian coffee: climate, harvests and price shocks",
        "caption": "How much does weather in Brazil's coffee regions explain production and price shocks? "
                   "Open data (Open-Meteo/ERA5, USDA PSD, IMF via FRED, NOAA ONI). Not a price-forecasting tool.",
        "lang": "Idioma / Language",
        "units": "Units",
        "u_metric": "Metric · €/kg, tonnes",
        "u_orig": "Original · US¢/lb, 60-kg bags",
        "no_fx": "No USD/EUR rate in the data; showing original units.",
        "cap_metric": "Prices are published in US cents per pound. Converted with 1 lb = 0.4536 kg and the monthly "
                      "USD/EUR rate (FRED EXUSEU), so euro prices start in 1999 and their changes include the "
                      "exchange rate. Production: 1 bag = 60 kg. Statistics in the notebooks are in USD.",
        "cap_orig": "Units as published: IMF prices in US cents per pound; USDA production in 60-kg bags.",
        "tabs": ["Overview", "Weather by phase", "Production model", "Prices & events", "El Niño 2026/27"],
        "kpi_price": "Arabica price, {d}", "kpi_yoy": "{x} vs a year ago",
        "kpi_prod": "Brazil arabica, MY {y} (prelim.)",
        "kpi_share": "Brazil share of world output", "kpi_oni": "ONI, {s} {y}",
        "el_nino": "El Niño",
        "ch_prices": "Monthly prices ({u})", "ch_prod": "Brazil production by USDA market year ({u}; faded = "
                                                        "preliminary)",
        "arabica": "Arabica", "robusta": "Robusta",
        "ov_head": "Where could the arabica price be in November 2027?",
        "ov_text": "Today it trades at **{now}**. If the next 12 months move like any 12-month period since {s}, "
                   "the central half of outcomes ends between **{q25} and {q75}** (median {q50}), and 8 in 10 "
                   "between **{q10} and {q90}**, i.e. **{c10} to {c90}** from today. After strong El Niños "
                   "({yrs}) the 12-month change was **{a}**: in the upper half or above, but too few "
                   "cases to shift the range (and in 1997, before the euro, it fell 28% in USD). "
                   "A historical range, not a forecast; details in the El Niño 2026/27 tab.",
        "findings": "**Key findings.** Trend + bienniality explain ~70% of arabica's year-to-year variation. Weather "
                    "features add association in-sample but **no out-of-sample skill**. Shortfalls concentrate in "
                    "extreme years (2014 drought, 2021 frost, 2023 hot flowering). Prices react to weather *news* at "
                    "the event, months before the smaller crop is harvested.",
        "region": "Region", "variable": "Variable", "arabica_mean": "arabica (mean)",
        "vars": {"water_balance_anom": "Water balance anomaly (rain − ET0, mm)",
                 "tmax_mean_anom": "Mean Tmax anomaly (°C)", "precip_anom": "Rain anomaly (mm)",
                 "hot_days": "Hot days (> own p95 summer Tmax)",
                 "cold_nights": "Cold nights (< own p5 winter Tmin)", "tmin_min": "Coldest night (°C)"},
        "phases": {"frost_winter": "Frost winter (Jun–Aug, Y−1)", "flowering": "Flowering (Sep–Nov, Y−1)",
                   "bean_filling": "Bean filling (Dec–Mar)", "maturation": "Maturation (Apr–May)"},
        "ch_heat": "Weather by phenological phase and the market year it feeds into",
        "heat_cap": "Market year Y = crop harvested in mid-Y (USDA Y/Y+1). Anomalies vs 2001–2024. Extremes use "
                    "relative thresholds because reanalysis smooths frost (20 Jul 2021: Tmin 4.2 °C at the grid "
                    "point).",
        "slider": "Daily detail: season starting in",
        "rain": "Rain (mm)", "ch_daily": "{r}: daily weather, Jun {y} – May {y1}", "rain_axis": "rain, mm",
        "model_intro": "Each market year from 2011 is predicted by models fitted **only on earlier years** "
                       "(expanding window, weather thresholds recomputed per fold). Skill = 1 − MSE / MSE(baseline).",
        "models": "Models", "actual": "Actual (USDA)",
        "ch_oos": "Out-of-sample predictions, arabica ({u}; open circles = preliminary)",
        "model_names": {},
        "score_cols": {},
        "model_info": "No weather model beats trend + bienniality out of sample with 14 test years. In-sample, "
                      "weather explains ~40% of the residual variance, which shows how easily this little data "
                      "overfits.",
        "events": "Events", "months_after": "Months after the event",
        "pre1999": "Events before 1999 are only available in original units (no euro yet).",
        "event_names": {"1994-06": "1994 frosts", "2014-01": "2014 drought", "2021-07": "Jul 2021 frost",
                        "2024-09": "2024 dry flowering"},
        "months_from": "months from event",
        "ch_event": "Arabica price in {u} around weather events (event month = 100)",
        "price_text": "Prices jump **at the weather event**, months before the smaller crop is harvested. Across "
                      "all years, the annual Brazilian supply surprise explains only ~4–7% of annual price "
                      "changes, and monthly grid-point weather extremes ~1% of monthly moves.",
        "enso_warn": "Scenario, not a forecast. The 2026/27 El Niño affects the flowering (Sep–Nov 2026) and bean "
                     "filling (Dec 2026 – Mar 2027) of the crop harvested in mid-2027 (USDA market year 2027).",
        "sec_prod": "2027 production", "sec_price": "Price: scenario range to November 2027",
        "m_base": "Baseline, MY 2027 (off-year)", "m_range": "Normal range (p10–p90)",
        "m_shift": "Avg. El Niño residual", "m_ci": "90% CI {a} to {b}", "m_strong": "Strong analogs",
        "ch_oni": "Oceanic Niño Index (NOAA CPC), °C", "oni_pos": "El Niño side", "oni_neg": "La Niña side",
        "ch_scen": "MY 2027 arabica: baseline, normal range, analogs", "analogs": "El Niño analogs",
        "as_in": "as in",
        "enso_classes": {"Strong El Niño": "Strong El Niño", "El Niño": "Weak/moderate El Niño",
                         "other": "Other years"},
        "ch_analog_price": "Price after El Niño onsets ({a}–{b})",
        "x_analog": "arabica price change in {u}, Nov → Nov+12 (%)",
        "p_now": "Current price ({d})", "p_med": "Median, Nov 2027", "p_mid": "Central range (p25–p75)",
        "p_wide": "Wide range (p10–p90)",
        "ch_fan": "Arabica ({u}): historical range of 12-month changes applied to today's price",
        "fan_hist": "History", "fan_med": "Historical median", "fan_50": "Central 50%", "fan_80": "Central 80%",
        "fan_analog": "If a strong El Niño repeats ({y})",
        "fan_note": "**How to read it.** Not a forecast: it applies every 12-month change observed since {s} "
                    "({n} months) to the {d} price ({p}). In 8 of 10 years the price ended inside the p10–p90 "
                    "range. Red dots replay what followed the 4 strong El Niños with price data; that is only "
                    "4 cases, pointing in opposite directions. The market's own expectation is the ICE futures "
                    "curve (\"KC\" contract, December 2027), which this project does not download.",
        "fan_fx": " In €/kg, the changes already include past exchange-rate moves.",
        "reading": "**Reading.** The El Niño signal on Brazilian arabica is smaller than the normal uncertainty, "
                   "and the strong analogs disagree. The 2026 flowering is already observed: **wet and slightly "
                   "cool** (the opposite of the hot 2015 and 2023 flowerings), which is favourable. The open risk "
                   "is heat or dry spells during **bean filling, Jan–Mar 2027**.",
        "footer": "Code and method: notebooks 02–04 in the repository. Data: Open-Meteo (ERA5, CC BY 4.0), USDA FAS "
                  "PSD, IMF via FRED, NOAA CPC. Built as a learning/portfolio project.",
        "missing": "No data found. Run `python scripts/run_ingestion.py` (and `scripts/export_app_snapshot.py`).",
        "q_unit_metric": "thousand tonnes", "q_unit_orig": "M 60-kg bags",
        "q_short_metric": "kt", "q_short_orig": "M bags",
    },
}

st.set_page_config(page_title="Café × Clima · Brasil", page_icon="☕", layout="wide")

with st.sidebar:
    LANG = st.radio("Idioma / Language", ["es", "en"], format_func={"es": "Español", "en": "English"}.get,
                    horizontal=True)
T = TXT[LANG]
ES = LANG == "es"


def nf(x: float, dec: int = 0, pct: bool = False, sign: bool = False) -> str:
    """Number format: Spanish uses a decimal comma and a thousands point."""
    v = x * 100 if pct else x
    s = f"{v:{'+' if sign else ''},.{dec}f}"
    if ES:
        s = s.replace(",", "§").replace(".", ",").replace("§", ".")
    return s + (" %" if pct and ES else "%" if pct else "")


def layout(fig: go.Figure, title: str = "", height: int = 380, **kw) -> go.Figure:
    kw.setdefault("hovermode", "x unified")
    fig.update_layout(title=dict(text=title, x=0, font=dict(size=15)), height=height,
                      margin=dict(l=10, r=10, t=50 if title else 20, b=10),
                      legend=dict(orientation="h", y=-0.15), plot_bgcolor="rgba(0,0,0,0)",
                      separators=",." if ES else ".,", **kw)
    fig.update_xaxes(showgrid=False, linecolor=TEXT_2)
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.2)", zeroline=False)
    return fig


def date_axis(fig: go.Figure) -> None:
    """Numeric month/year on date axes (plotly's month names are English-only here)."""
    if ES:
        fig.update_xaxes(tickformat="%Y", hoverformat="%m/%Y")


def mname(m: str) -> str:
    return T["model_names"].get(m, m)


# ----------------------------------------------------------------------------- data
SNAPSHOT = ROOT / "app" / "data"   # versioned copy used when deployed (scripts/export_app_snapshot.py)


@st.cache_resource
def get_cfg():
    return load_config(ROOT / "config.yaml")


@st.cache_data
def load() -> dict[str, pd.DataFrame]:
    """Local processed data if present (fresh runs), otherwise the versioned snapshot."""
    names = ["weather_daily", "prices_monthly", "production_annual", "enso_oni"]
    local = ROOT / get_cfg().raw["paths"]["processed"]
    for folder in (local, SNAPSHOT):
        if all((folder / f"{n}.parquet").exists() for n in names):
            return {n: pd.read_parquet(folder / f"{n}.parquet") for n in names}
    st.error(TXT["es"]["missing"])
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


def to_display_prices(prices: pd.DataFrame, metric_units: bool) -> pd.DataFrame:
    """US cents/lb (as published) or EUR/kg (converted with the monthly USD/EUR rate, from 1999)."""
    if not metric_units:
        return prices
    out = prices.copy()
    for col in ("arabica", "robusta"):
        out[col] = prices[col] / 100 / LB_KG / prices["usd_per_eur"]
    return out.dropna(subset=["arabica"])


@st.cache_data
def scenario(metric_units: bool):
    cfg, d = get_cfg(), load()
    enso = sc.enso_by_market_year(d["enso_oni"], cfg)
    preds = oos_predictions()
    base = preds[(preds.model == BASE) & ~preds.preliminary]
    S = sc.production_scenario(d["production_annual"], enso, base.y - base.pred, target_year=2027)
    shown = to_display_prices(d["prices_monthly"], metric_units)
    pa = sc.price_analogs(shown, d["enso_oni"], cfg)
    fan = sc.price_fan(shown, horizon=12)
    return enso, S, pa, fan


cfg, data = get_cfg(), load()
prod, weather, oni = data["production_annual"], data["weather_daily"], data["enso_oni"]
names = {r.key: r.name for r in cfg.regions}

with st.sidebar:
    units = st.radio(T["units"], ["metric", "orig"], format_func={"metric": T["u_metric"], "orig": T["u_orig"]}.get)
METRIC = units == "metric"
if METRIC and "usd_per_eur" not in data["prices_monthly"]:
    st.sidebar.warning(T["no_fx"])
    METRIC = False
prices = to_display_prices(data["prices_monthly"], METRIC)
PX_UNIT = "€/kg" if METRIC else "US¢/lb"
PX_DEC = 2 if METRIC else 0
Q_UNIT = T["q_unit_metric"] if METRIC else T["q_unit_orig"]
Q_SHORT = T["q_short_metric"] if METRIC else T["q_short_orig"]
Q_DEC = 0 if METRIC else 1
st.sidebar.caption(T["cap_metric"] if METRIC else T["cap_orig"])


def qty(thousand_bags):
    """USDA thousand 60-kg bags -> thousand tonnes or million bags."""
    return thousand_bags * BAG_T if METRIC else thousand_bags / 1000


def px(v: float) -> str:
    return f"{nf(v, PX_DEC)} {PX_UNIT}"


def fdate(d: pd.Timestamp) -> str:
    return f"{d:%m/%Y}" if ES else f"{d:%b %Y}"


st.title(T["title"])
st.caption(T["caption"])

tab_over, tab_weather, tab_model, tab_price, tab_enso = st.tabs(T["tabs"])

# ----------------------------------------------------------------------------- overview
with tab_over:
    last_px = prices.dropna(subset=["arabica"]).iloc[-1]
    yoy = prices.set_index("date")["arabica"].pct_change(12).iloc[-1]
    p = prod.set_index("market_year")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(T["kpi_price"].format(d=fdate(last_px.date)), px(last_px.arabica),
              T["kpi_yoy"].format(x=nf(yoy, 0, pct=True, sign=True)))
    c2.metric(T["kpi_prod"].format(y=p.index.max()), f"{nf(qty(p.arabica_production.iloc[-1]), Q_DEC)} {Q_SHORT}")
    c3.metric(T["kpi_share"], nf(p.brazil_share_world.iloc[-1], 0, pct=True))
    c4.metric(T["kpi_oni"].format(s=oni.iloc[-1].season, y=oni.iloc[-1].year), f"{nf(oni.iloc[-1].oni, 1, sign=True)} °C",
              T["el_nino"], delta_color="off")

    _, _, pa_o, fan_o = scenario(METRIC)
    end, start = fan_o.iloc[-1], fan_o.attrs["start"]
    strong_o = pa_o[pa_o.enso_class == "Strong El Niño"].price_change_pct
    with st.container(border=True):
        st.subheader(T["ov_head"])
        c1, c2, c3 = st.columns(3)
        c1.metric(T["p_now"].format(d=fdate(fan_o.attrs["start_date"])), px(start))
        c2.metric(T["p_mid"], f"{nf(end.q25, PX_DEC)}–{nf(end.q75, PX_DEC)} {PX_UNIT}",
                  f"{nf(end.q25 / start - 1, 0, pct=True, sign=True)} / {nf(end.q75 / start - 1, 0, pct=True, sign=True)}",
                  delta_color="off")
        c3.metric(T["p_wide"], f"{nf(end.q10, PX_DEC)}–{nf(end.q90, PX_DEC)} {PX_UNIT}",
                  f"{nf(end.q10 / start - 1, 0, pct=True, sign=True)} / {nf(end.q90 / start - 1, 0, pct=True, sign=True)}",
                  delta_color="off")
        st.markdown(T["ov_text"].format(
            now=px(start), s=int(prices.date.dt.year.min()), q25=px(end.q25), q75=px(end.q75), q50=px(end.q50),
            q10=px(end.q10), q90=px(end.q90), c10=nf(end.q10 / start - 1, 0, pct=True, sign=True),
            c90=nf(end.q90 / start - 1, 0, pct=True, sign=True), yrs=", ".join(map(str, strong_o.index)),
            a=" / ".join(nf(v, 0, pct=True, sign=True) for v in strong_o)))

    left, right = st.columns(2)
    with left:
        fig = go.Figure()
        fig.add_scatter(x=prices.date, y=prices.arabica, name=T["arabica"], line=dict(color=BLUE, width=2))
        fig.add_scatter(x=prices.date, y=prices.robusta, name=T["robusta"], line=dict(color=ORANGE, width=2))
        for d in EVENT_DATES:
            if pd.Timestamp(d) < prices.date.min():
                continue
            fig.add_vline(x=pd.Timestamp(d), line=dict(color=GREY, dash="dot", width=1))
            fig.add_annotation(x=pd.Timestamp(d), y=1.02, yref="paper", text=T["event_names"][d], showarrow=False,
                               font=dict(size=10), xanchor="right")
        date_axis(fig)
        st.plotly_chart(layout(fig, T["ch_prices"].format(u=PX_UNIT)), width="stretch")
    with right:
        pp = p.loc[1990:]
        fig = go.Figure()
        op = np.where(pp.preliminary, 0.45, 1.0)
        fig.add_bar(x=pp.index, y=qty(pp.arabica_production), name=T["arabica"], marker=dict(color=BLUE, opacity=op))
        fig.add_bar(x=pp.index, y=qty(pp.robusta_production), name=T["robusta"], marker=dict(color=ORANGE, opacity=op))
        fig.update_layout(barmode="stack", bargap=0.15)
        st.plotly_chart(layout(fig, T["ch_prod"].format(u=Q_UNIT)), width="stretch")
    st.markdown(T["findings"])

# ----------------------------------------------------------------------------- weather by phase
with tab_weather:
    pt = phase_table()
    c1, c2 = st.columns([1, 1])
    region = c1.selectbox(T["region"], ["arabica (mean)"] + list(names),
                          format_func=lambda k: T["arabica_mean"] if k == "arabica (mean)" else names.get(k, k))
    metric = c2.selectbox(T["variable"], list(T["vars"]), format_func=T["vars"].get)
    g = pt[pt.region == region].pivot_table(index="phase", columns="market_year", values=metric).reindex(PHASES)
    is_anom = metric.endswith("_anom")
    lim = float(np.nanmax(np.abs(g.values))) if is_anom else None
    scale = DIVERGING if metric != "tmax_mean_anom" else [[0, "#1b64be"], [0.5, "#efefef"], [1, RED]]
    fig = go.Figure(go.Heatmap(z=g.values, x=g.columns, y=[T["phases"][p] for p in g.index],
                               colorscale=scale if is_anom else "Blues", zmid=0 if is_anom else None,
                               zmin=-lim if is_anom else None, zmax=lim if is_anom else None,
                               hovertemplate="%{x}<br>%{y}<br>%{z:.1f}<extra></extra>"))
    st.plotly_chart(layout(fig, T["ch_heat"], height=320), width="stretch")
    st.caption(T["heat_cap"])

    yr = st.slider(T["slider"], 2000, int(weather.date.dt.year.max()), 2021)
    reg_key = region if region in names else "sul_de_minas"
    wd = weather[(weather.region == reg_key) & weather.date.between(f"{yr}-06-01", f"{yr + 1}-05-31")]
    fig = go.Figure()
    fig.add_bar(x=wd.date, y=wd.precip, name=T["rain"], marker_color="#84b9f3", yaxis="y2")
    fig.add_scatter(x=wd.date, y=wd.tmax, name="Tmáx" if ES else "Tmax", line=dict(color=RED, width=1.5))
    fig.add_scatter(x=wd.date, y=wd.tmin, name="Tmín" if ES else "Tmin", line=dict(color=BLUE, width=1.5))
    fig.update_layout(yaxis=dict(title="°C"), yaxis2=dict(title=T["rain_axis"], overlaying="y", side="right",
                                                          showgrid=False))
    if ES:
        fig.update_xaxes(tickformat="%m/%Y", hoverformat="%d/%m/%Y")
    st.plotly_chart(layout(fig, T["ch_daily"].format(r=names[reg_key], y=yr, y1=yr + 1)), width="stretch")

# ----------------------------------------------------------------------------- production model
with tab_model:
    preds = oos_predictions()
    scores = md.score(preds, baseline=BASE)
    st.markdown(T["model_intro"])
    all_models = list(preds.model.unique())
    show = st.multiselect(T["models"], all_models, format_func=mname,
                          default=[BASE, "Baseline + climate (ridge)", "Naive biennial (Y-2 + growth)"])
    act = preds.drop_duplicates("market_year").set_index("market_year")
    fig = go.Figure()
    fig.add_scatter(x=act.index, y=qty(np.exp(act.y)), mode="markers", name=T["actual"],
                    marker=dict(color="#191919", size=9, symbol=np.where(act.preliminary, "circle-open", "circle")))
    palette = [GREY, BLUE, AQUA, ORANGE, YELLOW, RED]
    for i, m in enumerate(show):
        s = preds[preds.model == m].set_index("market_year")
        fig.add_scatter(x=s.index, y=qty(np.exp(s.pred)), name=mname(m),
                        line=dict(color=palette[i % len(palette)], width=2, dash="dash" if m == BASE else "solid"))
    st.plotly_chart(layout(fig, T["ch_oos"].format(u=Q_UNIT)), width="stretch")
    table = scores.assign(model=scores.model.map(mname))
    fmt = {"MAE_%": lambda v: nf(v, 1), "RMSE_%": lambda v: nf(v, 1), "skill_vs_baseline": lambda v: nf(v, 2, sign=True),
           "skill_CI90_low": lambda v: nf(v, 2, sign=True), "skill_CI90_high": lambda v: nf(v, 2, sign=True)}
    for c, f in fmt.items():
        table[c] = table[c].map(f)
    st.dataframe(table.rename(columns=T["score_cols"]), hide_index=True, width="stretch")
    st.info(T["model_info"])

# ----------------------------------------------------------------------------- prices & events
with tab_price:
    available = [d for d in EVENT_DATES if pd.Timestamp(d) - pd.DateOffset(months=6) >= prices.date.min()]
    if len(available) < len(EVENT_DATES):
        st.caption(T["pre1999"])
    ev = st.multiselect(T["events"], available, default=available, format_func=T["event_names"].get)
    months = st.slider(T["months_after"], 6, 24, 18)
    pr = prices.set_index("date")["arabica"]
    fig = go.Figure()
    for i, d in enumerate(EVENT_DATES):
        if d not in ev:
            continue
        t = pd.Timestamp(d)
        win = pr.loc[t - pd.DateOffset(months=6): t + pd.DateOffset(months=months)]
        rel = (win.index.year - t.year) * 12 + (win.index.month - t.month)
        fig.add_scatter(x=rel, y=100 * win / pr.loc[t], name=T["event_names"][d],
                        line=dict(color=[BLUE, ORANGE, AQUA, YELLOW][i], width=2))
    fig.add_vline(x=0, line=dict(color=GREY, width=1))
    fig.add_hline(y=100, line=dict(color=GREY, width=1))
    fig.update_xaxes(title=T["months_from"])
    st.plotly_chart(layout(fig, T["ch_event"].format(u=PX_UNIT)), width="stretch")
    st.markdown(T["price_text"])

# ----------------------------------------------------------------------------- El Niño
with tab_enso:
    enso, S, pa, fan = scenario(METRIC)
    k = BAG_T * 1000 if METRIC else 1.0   # scenario values are in M bags
    st.warning(T["enso_warn"])

    o = oni.set_index("date")["oni"].loc["1980":]
    fig = go.Figure()
    fig.add_scatter(x=o.index, y=o.clip(lower=0), fill="tozeroy", line=dict(width=0), fillcolor="rgba(244,114,48,0.5)",
                    name=T["oni_pos"], hoverinfo="skip")
    fig.add_scatter(x=o.index, y=o.clip(upper=0), fill="tozeroy", line=dict(width=0), fillcolor="rgba(37,125,224,0.45)",
                    name=T["oni_neg"], hoverinfo="skip")
    fig.add_scatter(x=o.index, y=o, line=dict(color="#191919", width=1), name="ONI")
    for thr in (0.5, 1.5, -0.5):
        fig.add_hline(y=thr, line=dict(color=GREY, dash="dot", width=1))
    date_axis(fig)
    st.plotly_chart(layout(fig, T["ch_oni"], height=280), width="stretch")

    # --- price range to Nov 2027
    st.subheader(T["sec_price"])
    last = fan.iloc[-1]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(T["p_now"].format(d=fdate(fan.attrs["start_date"])), px(fan.attrs["start"]))
    c2.metric(T["p_med"], px(last.q50))
    c3.metric(T["p_mid"], f"{nf(last.q25, PX_DEC)}–{nf(last.q75, PX_DEC)} {PX_UNIT}")
    c4.metric(T["p_wide"], f"{nf(last.q10, PX_DEC)}–{nf(last.q90, PX_DEC)} {PX_UNIT}")
    hist = prices.set_index("date")["arabica"].loc[fan.attrs["start_date"] - pd.DateOffset(years=5):]
    fig = go.Figure()
    fig.add_scatter(x=fan.date, y=fan.q90, line=dict(width=0), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=fan.date, y=fan.q10, fill="tonexty", fillcolor="rgba(37,125,224,0.15)", line=dict(width=0),
                    name=T["fan_80"], hovertemplate="p10: %{y:.2f}<extra></extra>")
    fig.add_scatter(x=fan.date, y=fan.q75, line=dict(width=0), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=fan.date, y=fan.q25, fill="tonexty", fillcolor="rgba(37,125,224,0.30)", line=dict(width=0),
                    name=T["fan_50"], hovertemplate="p25: %{y:.2f}<extra></extra>")
    fig.add_scatter(x=fan.date, y=fan.q50, line=dict(color=BLUE, width=2, dash="dash"), name=T["fan_med"])
    fig.add_scatter(x=hist.index, y=hist.values, line=dict(color="#191919", width=2), name=T["fan_hist"])
    strong = pa[pa.enso_class == "Strong El Niño"]
    end = fan.date.iloc[-1]
    fig.add_scatter(x=[end] * len(strong), y=fan.attrs["start"] * (1 + strong.price_change_pct.values),
                    mode="markers+text", text=[str(y) for y in strong.index], textposition="middle right",
                    marker=dict(color=RED, size=9), name=T["fan_analog"].format(y=", ".join(map(str, strong.index))))
    date_axis(fig)
    fig.update_yaxes(title=PX_UNIT)
    st.plotly_chart(layout(fig, T["ch_fan"].format(u=PX_UNIT), hovermode="closest"), width="stretch")
    first_year = int(prices.date.dt.year.min())
    st.markdown(T["fan_note"].format(d=fdate(fan.attrs["start_date"]), p=px(fan.attrs["start"]), s=first_year,
                                     n=nf(fan.attrs["n_obs"])) + (T["fan_fx"] if METRIC else ""))

    # --- production 2027
    st.subheader(T["sec_prod"])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(T["m_base"], f"{nf(S['baseline'] * k, Q_DEC)} {Q_SHORT}")
    c2.metric(T["m_range"], f"{nf(S['baseline_p10'] * k, Q_DEC)}–{nf(S['baseline_p90'] * k, Q_DEC)} {Q_SHORT}")
    lo, hi = S["el_nino_shift_ci"]
    c3.metric(T["m_shift"], nf(S["el_nino_shift_pct"], 0, pct=True, sign=True),
              T["m_ci"].format(a=nf(lo, 0, pct=True, sign=True), b=nf(hi, 0, pct=True, sign=True)), delta_color="off")
    c4.metric(T["m_strong"], " / ".join(f"{y}: {nf(S['analogs'].loc[y, 'residual_pct'], 0, pct=True, sign=True)}"
                                        for y in S["strong_years"]))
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
                        name=T["analogs"], hovertemplate=T["as_in"] + " %{text}: %{y:,.1f} " + Q_SHORT + "<extra></extra>")
        fig.update_xaxes(visible=False, range=[-0.6, 1.2])
        fig.update_yaxes(title=Q_UNIT)
        st.plotly_chart(layout(fig, T["ch_scen"]), width="stretch")
    with right:
        fig = go.Figure()
        for cls, color in [("other", GREY), ("El Niño", ORANGE), ("Strong El Niño", RED)]:
            d = pa[pa.enso_class == cls]
            fig.add_box(x=d.price_change_pct * 100, name=T["enso_classes"][cls], marker_color=color, boxpoints="all",
                        jitter=0.4, pointpos=0, text=d.index.astype(str), hovertemplate="%{text}: %{x:+.0f} %<extra></extra>")
        fig.update_xaxes(title=T["x_analog"].format(u=PX_UNIT))
        st.plotly_chart(layout(fig, T["ch_analog_price"].format(a=pa.index.min(), b=pa.index.max()),
                               hovermode="closest"), width="stretch")
    st.markdown(T["reading"])

st.divider()
st.caption(T["footer"])
