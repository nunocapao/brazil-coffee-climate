# Brazilian coffee: climate, harvests and price shocks

[![Open the dashboard](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://brazil-coffee-climate-ivf4njgjrrbqc7vpqimai8.streamlit.app/)

> **How much does the weather in Brazil's coffee regions explain production and price shocks?**

An end-to-end, reproducible analysis built entirely on open data: daily reanalysis weather for four
producing regions, USDA production, IMF prices (via FRED) and NOAA's El Niño index. It is
deliberately **not** a price-forecasting bot. The aim is to understand the climate → harvest → price
chain, to measure what weather can and cannot explain, and to report that honestly with the
uncertainty that ~24 harvests imply.

![Arabica production vs trend + bienniality](reports/figures/eda_01_production_bienniality.png)

## TL;DR

| Question | Answer from this data |
|---|---|
| What drives year-to-year arabica output? | **Trend (+1.9 %/yr) and bienniality** (on-years about +22 %). Together they explain ~70 % of the log-variance. |
| Does weather add predictive skill? | **Not out of sample.** In-sample, phase weather explains ~40 % of the remaining variance (F-test p = 0.14). Under expanding-window validation (2011–2024) no weather model beats the baseline, and gradient boosting is clearly worse. |
| When does weather matter? | **In extremes:** the 2014 drought (−12 %), the July 2021 frost (MY 2022, −19 %) and the record-hot 2023 flowering (MY 2024, −13 %). Seasonal grid-point averages capture these poorly. |
| How much of the price signal is this? | A small share on average. The supply surprise explains ~4–7 % of annual price changes and weather extremes ~1 % of monthly moves. But the **big shocks are weather events**, priced as news months before the harvest (+33–49 % within six months). |
| What about the 2026/27 El Niño? | Baseline for the 2027 off-year crop: ~44 M bags of arabica (normal range 35–50). The El Niño signal is smaller than that uncertainty (−3 %, CI includes 0). The 2026 flowering was the wettest since 1996, which is favourable. **Jan–Mar 2027 bean filling is the open risk.** |

## Data

| Dataset | Source | Coverage |
|---|---|---|
| Daily weather: Tmin, Tmax, Tmean, rain, ET0, soil moisture | [Open-Meteo Historical API](https://open-meteo.com/en/docs/historical-weather-api) (ERA5 reanalysis, no key) | 2000 → today (1981 → for ENSO composites) |
| Arabica (`PCOFFOTMUSDM`) and robusta (`PCOFFROBUSDM`) prices, monthly | [FRED](https://fred.stlouisfed.org/) / IMF | 1992 → today |
| Brazil coffee supply and demand by market year | [USDA FAS PSD Online](https://apps.fas.usda.gov/psdonline) | 1960 → 2026/27 |
| Oceanic Niño Index | [NOAA CPC](https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt) | 1950 → today |

There is one representative point per region, editable in [`config.yaml`](config.yaml): Sul de
Minas (Varginha), Cerrado Mineiro (Patrocínio) and Mogiana (Franca) for arabica, and Espírito
Santo (Linhares) for conilon. The **USDA market year Y** is the crop harvested in mid-Y.

## Method

1. **Phenological features.** Daily weather is mapped to the crop it affects: frost winter (Jun–Aug,
   Y−1), flowering (Sep–Nov, Y−1), bean filling (Dec–Mar) and maturation (Apr–May). Each phase
   gets water balance (rain − ET0), temperature anomalies, and counts of hot days and cold nights
   **relative to each point's own climate**. Reanalysis smooths frost: on 20 July 2021 the grid
   point read 4.2 °C, so fixed agronomic thresholds barely trigger.
2. **Baselines first:** the mean, a naive biennial rule, and trend + bienniality.
3. **Weather models** predict the baseline's residual: ridge on six agronomy-chosen features, an
   OLS on heat/water indices, and gradient boosting.
4. **Strict temporal validation:** an expanding window where each test year sees only earlier
   years. Thresholds and anomalies are recomputed per fold from past data, a unit test guards
   against leakage, and skill is reported with 90 % bootstrap intervals.
5. **Price:** the out-of-sample supply surprise against annual price changes (pre-harvest and
   harvest windows), monthly weather-news regressions with HAC errors, and event studies.
6. **El Niño scenario:** ENSO composites of phase weather, the production residuals of El Niño
   crops applied to the 2027 baseline, and price paths after past El Niño onsets. These are
   analogs, not forecasts.

## Results

### Exploratory analysis ([notebook](notebooks/02_exploratory_analysis.ipynb))

| | |
|---|---|
| ![phases](reports/figures/eda_02_phase_heatmap.png) | ![events](reports/figures/eda_07_events.png) |

- There is a clear warming signal: Tmax anomalies are mostly positive since 2015, and the hottest
  flowerings on record were 2023 and 2024.
- Univariate screening of phase features against production anomalies finds nothing robust
  (best |ρ| ≈ 0.38 among ~30 features, n = 24).

### Production model ([notebook](notebooks/03_modelling.ipynb))

| Model (log arabica production) | MAE | Skill vs baseline [90 % CI] |
|---|---|---|
| **Trend + bienniality (baseline)** | 11.7 % | 0 |
| Baseline + 6 weather features (ridge) | 11.6 % | 0.00 [−0.01, 0.01] |
| Baseline + heat/water indices (OLS) | 12.4 % | −0.05 [−0.38, 0.22] |
| Baseline + weather (gradient boosting) | 14.4 % | −0.22 [−0.65, −0.03] |
| Naive biennial (Y−2 + growth) | 11.5 % | 0.14 [−0.61, 0.45] |

![oos](reports/figures/model_01_oos_predictions_skill.png)

Heat (flowering and bean filling) and winter dryness are the most consistent signals. Controlling
for heat steepens the underlying yield trend from +1.9 % to +3.1 % a year. That suggests a
hypothesis worth testing: **warming may be masking technological gains.**

### Prices ([notebook](notebooks/03_modelling.ipynb))

![event study](reports/figures/eda_05_event_study.png)

### El Niño 2026/27 scenario ([notebook](notebooks/04_el_nino_scenario.ipynb))

| | |
|---|---|
| ![production scenario](reports/figures/scen_03_production_scenario.png) | ![price analogs](reports/figures/scen_04_price_analogs.png) |

The ONI reached +2.7 °C in SON 2026, a very strong event. The weather record (from 1981) holds four
earlier strong El Niños, and their arabica-belt flowerings went both ways: hot in 2015 (+1.7 °C Tmax)
and 2023 (+2.4 °C), mild in 1997 (+0.8 °C), and cool and wet in 1982 (−0.9 °C, +160 mm), much like the
observed 2026 flowering (−0.5 °C, +227 mm, the wettest since 1996). The two strong events with
production data in the model (MY 2016 and 2024) went +3 % and −13 % against the baseline. After the
four strong onsets with price data, arabica moved −28 % to +54 % over 12 months. ENSO alone is a weak
guide; the regional weather it brings is what counts.

## Limitations

- **Small n.** There are ~24 harvests and 14 test years, so every interval is wide. Conclusions are
  about what can be *demonstrated* with this data.
- One reanalysis grid point per region, with equal weights, which smooths frost and local drought.
- The target is a national USDA estimate (revised over time, and different from Conab), and there
  is no quality or price differentiation.
- The price analysis leaves out global stocks, other origins, FX and positioning.

## Next steps

- **More observations:** municipal yields (IBGE PAM) or state series (Conab), which give hundreds of
  region-years instead of 24 national years.
- **Better extremes:** INMET station data for frost, consecutive dry days and degree-days.
- Production-weighted regions, a robusta model with Espírito Santo weather, and a price model with
  global stocks and BRL/USD.

## Reproduce it (Windows)

Requires Python 3.11 or newer.

```powershell
git clone https://github.com/nunocapao/brazil-coffee-climate.git
cd brazil-coffee-climate
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1           # in cmd: .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python scripts\run_ingestion.py       # downloads everything into data/raw (cached) and builds data/processed
python -m pytest                      # unit tests, including the leakage test and a dashboard smoke test
jupyter lab notebooks                 # 02 EDA · 03 modelling · 04 El Niño scenario
streamlit run app\streamlit_app.py    # interactive dashboard
```

If PowerShell blocks the activation script, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once. Open-Meteo's free tier has a daily
quota per IP address: if a download stops with "Daily API request limit exceeded", re-run the
next day. Chunks that already downloaded stay cached.

### Dashboard

**Live:** [brazil-coffee-climate-ivf4njgjrrbqc7vpqimai8.streamlit.app](https://brazil-coffee-climate-ivf4njgjrrbqc7vpqimai8.streamlit.app/)
(the free tier puts the app to sleep after a few days without visits; the first load can take a
minute). A sidebar switch shows **metric units (€/kg, tonnes; the default)** or the original units (US¢/lb,
60-kg bags). Euro prices use the monthly USD/EUR rate from FRED (`EXUSEU`), so they start in 1999 and
their changes include the exchange rate; the statistics in the notebooks stay in USD, the market's
currency. `app/streamlit_app.py` has five tabs:

- an overview with KPIs, prices and production;
- weather by phenological phase, by region and variable, with daily detail;
- the out-of-sample production models;
- price event studies;
- the El Niño 2026/27 scenario.

### Deploy the dashboard (Streamlit Community Cloud, free)

The app ships with a ~1 MB data snapshot in `app/data/`, so it needs no API calls on start-up.
It uses the lean `app/requirements.txt`.

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub. If the repository is
   private, grant access to private repositories.
2. **Create app → Deploy a public app from GitHub:** repository `nunocapao/brazil-coffee-climate`,
   branch `main`, main file `app/streamlit_app.py`. Under *Advanced settings*, choose Python 3.12.
3. Pick a URL (for example `brazil-coffee-climate.streamlit.app`) and deploy.

To refresh the data later, run `python scripts\run_ingestion.py`, then
`python scripts\export_app_snapshot.py`, then commit `app/data/`. The app redeploys on push.

## Project structure

```
├── config.yaml                 # regions, periods, phenology, ENSO thresholds (edit here)
├── scripts/run_ingestion.py    # download -> clean -> data/processed -> quick-look figures
├── src/coffee_climate/
│   ├── ingest/                 # weather.py, prices.py, production.py, enso.py, http.py (cache + retries)
│   ├── processing.py           # cleaning, quality report
│   ├── phases.py               # daily weather -> phase x market-year features (relative extremes)
│   ├── modeling.py             # baselines, weather models, expanding-window validation, scoring
│   ├── price.py                # supply surprise and weather news -> prices
│   ├── scenario.py             # ENSO classification, composites, El Niño scenario
│   └── summary.py              # quick-look figures and shared style
├── notebooks/                  # 02 EDA, 03 modelling, 04 El Niño scenario (executed)
├── app/                        # streamlit_app.py, lean requirements.txt, data/ snapshot for deployment
├── reports/figures/
└── tests/
```

## License

Code: MIT. Data belongs to its providers: Open-Meteo/ECMWF ERA5 (CC BY 4.0), IMF/FRED, USDA FAS
and NOAA CPC.
