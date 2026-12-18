# Brazilian coffee: climate, harvests and price shocks

> **How much does the weather in Brazil's coffee regions explain production and price shocks?**

This is a learning and portfolio project built on open data. It is **not** a price-forecasting
bot. The goals are to:

1. understand how climate, harvest and price relate to each other;
2. model Brazilian coffee production from weather during each phenological phase;
3. measure how much of that signal reaches world prices.

A bonus at the end is an El Niño scenario for the 2026/27 season.

**Status:** Phases 1 (data), 2 (exploratory analysis) and 3 (modelling) are done. The portfolio
write-up, the dashboard and the El Niño scenario come next.

## Data

| Dataset | Source | Frequency | Coverage |
|---|---|---|---|
| Daily weather: Tmin, Tmax, Tmean, precipitation, ET0, soil moisture (0–7 cm, 28–100 cm) | [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) (ERA5 reanalysis, no key) | daily | 2000 to present |
| Coffee prices: Other Mild Arabicas (`PCOFFOTMUSDM`) and Robustas (`PCOFFROBUSDM`), US cents/lb | [FRED](https://fred.stlouisfed.org/) (IMF Primary Commodity Prices) | monthly | 1992 to present |
| Brazil coffee supply and demand: total, arabica and robusta production, exports, stocks | [USDA FAS PSD Online](https://apps.fas.usda.gov/psdonline) | annual (market year) | 1960 to present |

There is one representative grid point per producing region. You can edit them in
[`config.yaml`](config.yaml).

| Region | Point | Main species |
|---|---|---|
| Sul de Minas | Varginha (-21.55, -45.43) | arabica |
| Cerrado Mineiro | Patrocínio (-18.94, -46.99) | arabica |
| Mogiana | Franca (-20.54, -47.40) | arabica |
| Espírito Santo | Linhares (-19.39, -40.07) | robusta (conilon) |

**Market year convention.** USDA market year `Y` for Brazil is the `Y/Y+1` crop, harvested
roughly May–September of year `Y`. The weather that drives it falls in the preceding months:
flowering runs Sep–Nov of `Y-1` and bean filling runs Dec–Mar. The July 2021 frost therefore
shows up mainly in market year 2022 (2022/23).

### Known data caveats

- **Reanalysis smooths extremes.** A 9–25 km grid cell cannot see frost settling in a valley.
  On the night of the 20 July 2021 frost, the Sul de Minas grid point recorded Tmin = 4.2 °C.
  Absolute thresholds such as "Tmin < 3 °C" almost never trigger, so features will use
  thresholds relative to each point's own climatology (percentiles and anomalies).
- **Few seasons.** The weather data starts in 2000, which leaves about 25 harvests for
  modelling. Every result will be reported with that uncertainty in mind.
- USDA reports no arabica/robusta split before 1975 (stored as missing). The latest two market
  years are preliminary estimates and are flagged as such.

## Quick-look figures

| | |
|---|---|
| ![prices](reports/figures/01_prices_monthly.png) | ![production](reports/figures/02_production_annual.png) |
| ![climatology](reports/figures/03_climatology_precip_et0.png) | ![extremes](reports/figures/04_extreme_days.png) |

## Exploratory findings (phase 2)

Full notebook: [`notebooks/02_exploratory_analysis.ipynb`](notebooks/02_exploratory_analysis.ipynb).
Every number below is in-sample over about 24 harvests, so read them as descriptions, not
proofs.

- **Bienniality dominates year-to-year variation.** Arabica grows by about 1.9 % a year, and
  on-years (even market years) produce about 22 % more. The sign of the yearly change follows the
  cycle in 88 % of years. Trend plus cycle leaves a residual of about 11 %.
- **The biggest shortfalls line up with known weather.** MY 2022 was −19 % after the July 2021
  frost, MY 2024 −13 % after the record-hot 2023 El Niño flowering, and MY 2014 −12 % after the
  Jan–Feb 2014 drought (the driest bean filling on record).
- **Seasonal weather averages explain little on their own.** No single phase feature is
  significant once multiple testing is taken into account (best |ρ| ≈ 0.38, p ≈ 0.07). The signs
  match agronomy, which suggests damage comes from rare extremes that seasonal means dilute.
- **Reanalysis under-represents frost.** Grid-point Tmin stayed above 4 °C on 20 July 2021.
  Thresholds relative to each point's own climate pick up part of the signal.
- **The market prices weather news at the event.** Arabica was up 33–49 % six months after the
  2014, 2021 and 2024 events. The annual supply surprise relates only weakly to the annual price
  change (ρ ≈ −0.3).

| | |
|---|---|
| ![bienniality](reports/figures/eda_01_production_bienniality.png) | ![phases](reports/figures/eda_02_phase_heatmap.png) |
| ![events](reports/figures/eda_07_events.png) | ![event study](reports/figures/eda_05_event_study.png) |

## Modelling results (phase 3)

Full notebook: [`notebooks/03_modelling.ipynb`](notebooks/03_modelling.ipynb).

The validation is an **expanding window**. Each market year from 2011 to 2024 is predicted by
models fitted only on earlier years. Weather thresholds and anomalies are recomputed for each
fold from past data only, and a unit test guards against leakage. The weather features were
fixed from agronomy before any test.

| Model (target: log arabica production) | MAE | Skill vs baseline [90% CI] |
|---|---|---|
| **Trend + bienniality (baseline)** | 11.7 % | 0 |
| Baseline + 6 weather features (ridge) | 11.6 % | 0.00 [−0.01, 0.01] |
| Baseline + heat/water indices (OLS) | 12.4 % | −0.05 [−0.38, 0.22] |
| Baseline + weather (gradient boosting) | 14.4 % | −0.22 [−0.65, −0.03] |
| Naive biennial (Y−2 + growth) | 11.5 % | 0.14 [−0.61, 0.45] |

- **Weather does not beat trend + bienniality out of sample.** In-sample it explains about 40 % of
  the residual variance (R² 0.71 → 0.84, F-test p = 0.14). Out of sample that share is about 0:
  with 10–23 training seasons the signal cannot be told apart from noise.
- The baseline's big misses are the event years: 2014 (−25 %), 2022 (−26 %) and 2024 (−16 %).
  Weather matters in extremes that seasonal, grid-point features capture poorly.
- **Heat** (in flowering and bean filling) and **winter dryness** are the most consistent signals.
  Controlling for heat steepens the yield trend from +1.9 % to +3.1 % a year, a hypothesis that
  warming masks technological gains.
- **Price:** the Brazilian supply surprise explains about 4–7 % of annual arabica price changes,
  and grid-point weather extremes about 1 % of monthly moves. The large shocks are event-driven:
  2014, and the 2021 frost, which was priced a year before its harvest.

![oos](reports/figures/model_01_oos_predictions_skill.png)

## Getting started (Windows)

Requires Python 3.11 or newer.

```powershell
git clone https://github.com/nunocapao/brazil-coffee-climate.git
cd brazil-coffee-climate
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1        # PowerShell; in cmd use .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python scripts\run_ingestion.py    # downloads everything (about 2 minutes) and builds data/processed
python -m pytest                   # offline unit tests
jupyter lab notebooks              # exploratory notebook
```

If PowerShell blocks the activation script, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

On macOS or Linux, use `python3 -m venv .venv && source .venv/bin/activate`.

Useful options:

```powershell
python scripts\run_ingestion.py --only prices production   # refresh one source
python scripts\run_ingestion.py --force                    # ignore the cache and re-download
```

Raw responses are cached in `data/raw/`, so every later step can be re-run offline. Neither
`data/raw/` nor `data/processed/` is versioned: the scripts rebuild them from scratch.

> Open-Meteo's free tier has a daily request quota per IP address. If you see "Daily API
> request limit exceeded", wait until the next day. Chunks that already downloaded stay
> cached.

## Project structure

```
├── config.yaml                 # regions, period, variables, series (edit here)
├── scripts/run_ingestion.py    # download -> clean -> data/processed -> figures
├── src/coffee_climate/
│   ├── config.py               # config loader
│   ├── ingest/                 # weather.py, prices.py, production.py, http.py (cache + retries)
│   ├── processing.py           # cleaning, quality checks, quality_report.csv
│   ├── phases.py               # weather -> phenological phase x market year features
│   ├── modeling.py             # baselines, weather models, expanding-window validation
│   ├── price.py                # supply surprise / weather news -> price
│   └── summary.py              # quick-look figures
├── data/raw | data/processed   # not versioned
├── notebooks/                  # exploratory analysis (phase 2)
├── reports/figures/
└── tests/
```

## Roadmap

- [x] **Phase 1:** setup and reproducible ingestion
- [x] **Phase 2:** exploratory analysis: weather by phenological phase vs production vs price;
      notable events such as the 2014 drought, the 2021 frost and the 2024 flowering
- [x] **Phase 3:** phase-based features, baselines (mean, bienniality, linear), production
      model with temporal validation, then production/climate → price
- [ ] **Phase 4:** portfolio write-up, Streamlit dashboard, El Niño 2026/27 scenario

## License

Code: MIT. Data belongs to its providers (Open-Meteo/ECMWF ERA5 under CC BY 4.0, IMF/FRED,
USDA FAS).
