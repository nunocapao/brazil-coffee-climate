"""Smoke test: the dashboard renders every tab without exceptions (needs processed data)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data/processed/enso_oni.parquet").exists()
                                and not (ROOT / "app/data/enso_oni.parquet").exists(),
                                reason="processed data not available; run scripts/run_ingestion.py")


def test_dashboard_renders():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120).run()
    assert not at.exception, at.exception
    assert len(at.tabs) == 5


def test_dashboard_original_units():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120).run()
    at.sidebar.radio[1].set_value("orig").run()
    assert not at.exception, at.exception
    assert any("¢/lb" in m.value for m in at.metric)


def test_dashboard_metric_units_by_default():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120).run()
    assert any("€/kg" in m.value for m in at.metric)
    assert any("kt" in m.value for m in at.metric)


def test_dashboard_english_and_price_range():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120).run()
    assert any("6,38" in m.value for m in at.metric)            # Spanish decimal comma by default
    at.sidebar.radio[0].set_value("en").run()
    assert not at.exception, at.exception
    labels = [m.label for m in at.metric]
    assert any(label.startswith("Median, Nov 2027") for label in labels)
