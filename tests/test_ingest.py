"""Offline unit tests for parsing and quality checks (no network)."""
from datetime import date

import numpy as np
import pandas as pd

from coffee_climate.ingest.weather import _chunks, _parse
from coffee_climate.processing import _gap_stats, clean_weather


def test_chunks_cover_period_without_overlap():
    chunks = _chunks(date(2000, 1, 1), date(2012, 3, 15), years=5)
    assert chunks[0] == (date(2000, 1, 1), date(2004, 12, 31))
    assert chunks[-1] == (date(2010, 1, 1), date(2012, 3, 15))
    for (_, end), (start, _) in zip(chunks, chunks[1:]):
        assert (start - end).days == 1


def test_parse_aggregates_hourly_soil_moisture_to_daily_mean():
    payload = {
        "daily": {"time": ["2021-07-20", "2021-07-21"], "temperature_2m_min": [4.2, 7.0]},
        "hourly": {
            "time": ["2021-07-20T00:00", "2021-07-20T12:00", "2021-07-21T00:00"],
            "soil_moisture_0_to_7cm": [0.2, 0.4, 0.1],
        },
    }
    df = _parse(payload)
    assert list(df["soil_moisture_0_to_7cm"].round(3)) == [0.3, 0.1]


def test_clean_weather_flags_impossible_values():
    raw = pd.DataFrame({
        "region": ["a", "a"],
        "date": pd.to_datetime(["2020-01-01", "2020-01-02"]),
        "temperature_2m_min": [10.0, 30.0],
        "temperature_2m_max": [25.0, 20.0],   # second row: tmin > tmax
        "temperature_2m_mean": [18.0, 25.0],
        "precipitation_sum": [5.0, -1.0],     # negative rain
        "et0_fao_evapotranspiration": [4.0, 3.0],
    })
    out = clean_weather(raw)
    assert out.loc[0, "water_balance"] == 1.0
    assert np.isnan(out.loc[1, "tmin"]) and np.isnan(out.loc[1, "precip"])


def test_gap_stats_counts_longest_missing_run():
    dates = pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-05", "2020-01-06"])
    stats = _gap_stats(pd.Series(dates), pd.Series([1, 1, 1, 1]), "D")
    assert stats["expected"] == 6 and stats["missing"] == 2 and stats["longest_gap"] == 2


def test_phase_calendar_maps_months_to_market_year():
    from coffee_climate.config import load_config
    from coffee_climate.phases import assign_phases

    cfg = load_config()
    days = pd.DataFrame({"date": pd.to_datetime(["2021-07-20", "2021-10-01", "2021-12-15",
                                                 "2022-02-01", "2022-05-10", "2022-06-01"])})
    out = assign_phases(days, cfg).set_index("date")
    # The July 2021 frost, the 2021 flowering and the 2021/22 summer all belong to MY 2022.
    assert out.loc["2021-07-20", "phase"] == "frost_winter"
    assert set(out.loc[["2021-07-20", "2021-10-01", "2021-12-15", "2022-02-01", "2022-05-10"],
                       "market_year"]) == {2022}
    assert out.loc["2022-06-01", "market_year"] == 2023
