"""Copy the processed tables the dashboard needs into app/data (versioned).

The deployed dashboard cannot download data on start-up (the free weather API has a
per-IP daily quota), so it ships with a small snapshot (~1 MB). Refresh it after
re-running the ingestion:

    python scripts/run_ingestion.py
    python scripts/export_app_snapshot.py
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from coffee_climate.config import load_config  # noqa: E402

TABLES = ["weather_daily", "prices_monthly", "production_annual", "enso_oni"]


def main() -> int:
    cfg = load_config()
    dest = ROOT / "app" / "data"
    dest.mkdir(parents=True, exist_ok=True)
    for name in TABLES:
        src = cfg.processed_dir / f"{name}.parquet"
        if not src.exists():
            print(f"missing {src}; run scripts/run_ingestion.py first")
            return 1
        shutil.copy2(src, dest / src.name)
        print(f"{src.name}: {src.stat().st_size / 1024:.0f} kB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
