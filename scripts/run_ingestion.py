"""Download all raw data, clean it and write data/processed + quick-look figures.

Usage (from the project root, with the virtual environment active):

    python scripts/run_ingestion.py            # uses the local cache in data/raw
    python scripts/run_ingestion.py --force    # re-download everything
    python scripts/run_ingestion.py --only prices production
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from coffee_climate import processing, summary  # noqa: E402
from coffee_climate.config import load_config  # noqa: E402
from coffee_climate.ingest import enso, prices, production, weather  # noqa: E402
from coffee_climate.ingest.http import DownloadError  # noqa: E402

SOURCES = ("weather", "prices", "production", "enso")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="ignore the cache and re-download")
    ap.add_argument("--only", nargs="+", choices=SOURCES, default=list(SOURCES))
    ap.add_argument("--config", default=None, help="path to config.yaml")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log = logging.getLogger("ingestion")
    cfg = load_config(args.config) if args.config else load_config()
    proc = cfg.processed_dir

    def load_existing(name: str) -> pd.DataFrame | None:
        path = proc / f"{name}.parquet"
        return pd.read_parquet(path) if path.exists() else None

    failed = []
    w = load_existing("weather_daily")
    if "weather" in args.only:
        try:
            w = processing.clean_weather(weather.download_all(cfg, force=args.force))
        except DownloadError as err:
            log.error("weather download failed: %s", err)
            failed.append("weather")

    p = load_existing("prices_monthly")
    if "prices" in args.only:
        p = prices.download_all(cfg, force=args.force)

    y = load_existing("production_annual")
    if "production" in args.only:
        y = production.download(cfg, force=args.force)

    e = load_existing("enso_oni")
    if "enso" in args.only:
        e = enso.download(cfg, force=args.force)

    if p is None or y is None:
        log.error("prices and production are required; run without --only first")
        return 1

    report = processing.save(cfg, w, p, y, e)
    summary.make_all(cfg)
    with pd.option_context("display.width", 140, "display.max_rows", 100):
        print(report.to_string(index=False))
    if failed:
        log.error("finished with failures: %s (cached data kept; re-run later)", ", ".join(failed))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
