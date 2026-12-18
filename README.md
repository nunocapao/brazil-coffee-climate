# Brazilian coffee: climate, harvests and price shocks

> **How much does the weather in Brazil's coffee regions explain production and price shocks?**

This is a learning and portfolio project built on open data. It is **not** a price-forecasting
bot. The goals are to:

1. understand how climate, harvest and price relate to each other;
2. model Brazilian coffee production from weather during each phenological phase;
3. measure how much of that signal reaches world prices.

A bonus at the end is an El Niño scenario for the 2026/27 season.

**Status:** Phase 1 (setup and data ingestion) is done. Exploratory analysis, modelling and
the dashboard come next.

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
│   └── summary.py              # quick-look figures
├── data/raw | data/processed   # not versioned
├── notebooks/                  # exploratory analysis (phase 2)
├── reports/figures/
└── tests/
```

## Roadmap

- [x] **Phase 1:** setup and reproducible ingestion
- [ ] **Phase 2:** exploratory analysis: weather by phenological phase vs production vs price;
      notable events such as the 2014 drought and the 2021 frost
- [ ] **Phase 3:** phase-based features, baselines (mean, bienniality, linear), production
      model with temporal validation, then production/climate → price
- [ ] **Phase 4:** portfolio write-up, Streamlit dashboard, El Niño 2026/27 scenario

## License

Code: MIT. Data belongs to its providers (Open-Meteo/ECMWF ERA5 under CC BY 4.0, IMF/FRED,
USDA FAS).
