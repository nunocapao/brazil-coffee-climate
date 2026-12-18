"""Annual Brazilian coffee supply & demand from USDA FAS PSD Online.

Source: https://apps.fas.usda.gov/psdonline (bulk CSV for "Coffee, Green").
Units: thousand 60-kg bags.

Market year convention: for Brazil, USDA market year ``Y`` is the
``Y/Y+1`` crop, harvested roughly May-September of year ``Y``. E.g. the
2021 frost hit the trees that produced market year 2022 (2022/23).
"""
from __future__ import annotations

import logging
import zipfile

import pandas as pd

from ..config import Config
from .http import fetch

log = logging.getLogger(__name__)


def _snake(name: str) -> str:
    return name.lower().replace("&", "and").replace(" ", "_").replace(",", "")


def download(cfg: Config, force: bool = False) -> pd.DataFrame:
    """Return one row per market year with the configured attributes."""
    psd = cfg.production["usda_psd"]
    dest = cfg.raw_dir / "production" / "psd_coffee_csv.zip"
    fetch(psd["url"], dest, force=force)

    with zipfile.ZipFile(dest) as zf:
        csv_name = next(n for n in zf.namelist() if n.endswith(".csv"))
        with zf.open(csv_name) as fh:
            raw = pd.read_csv(fh)

    sel = raw[
        (raw["Country_Name"] == psd["country"])
        & (raw["Attribute_Description"].isin(psd["attributes"]))
    ]
    units = sel["Unit_Description"].unique()
    if len(units) != 1:
        raise ValueError(f"unexpected mixed units in PSD data: {units}")

    wide = (
        sel.pivot_table(
            index="Market_Year", columns="Attribute_Description", values="Value", aggfunc="first"
        )
        .rename(columns=_snake)
        .rename_axis(columns=None)
        .reset_index()
        .rename(columns={"Market_Year": "market_year"})
        .sort_values("market_year")
    )
    # World production = sum over all PSD countries (consumption-side series are
    # not used for the world: importer coverage changes over time).
    world = (
        raw[raw["Attribute_Description"] == "Production"]
        .groupby("Market_Year")["Value"].sum()
        .rename("world_production")
    )
    wide = wide.join(world, on="market_year")
    wide["brazil_share_world"] = wide["production"] / wide["world_production"]

    # Before USDA reported the arabica/robusta split, robusta is 0 and arabica
    # equals the total. Mark the split as unknown rather than "no robusta".
    no_split = wide["robusta_production"].fillna(0).eq(0)
    wide.loc[no_split, ["arabica_production", "robusta_production"]] = float("nan")

    wide.insert(
        1,
        "crop_year",
        wide["market_year"].astype(str) + "/" + ((wide["market_year"] + 1) % 100).map("{:02d}".format),
    )
    last_release = sel[["Calendar_Year", "Month"]].astype(int).max()
    n_prelim = int(psd.get("preliminary_years", 2))
    wide["preliminary"] = wide["market_year"] > wide["market_year"].max() - n_prelim
    wide.attrs["source_release"] = f"{last_release.Calendar_Year}-{last_release.Month:02d}"
    wide.attrs["unit"] = "1000 60-kg bags"
    log.info("USDA PSD release %s, market years %d-%d",
             wide.attrs["source_release"], wide.market_year.min(), wide.market_year.max())
    return wide.reset_index(drop=True)
