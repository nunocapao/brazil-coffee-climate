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
