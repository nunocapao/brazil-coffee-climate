"""Load the project configuration (config.yaml) and resolve paths."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"


@dataclass(frozen=True)
class Region:
    key: str
    name: str
    lat: float
    lon: float
    species: str


@dataclass(frozen=True)
class Config:
    raw: dict[str, Any]

    # --- paths -------------------------------------------------------------
    def path(self, name: str) -> Path:
        p = PROJECT_ROOT / self.raw["paths"][name]
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def raw_dir(self) -> Path:
        return self.path("raw")

    @property
    def processed_dir(self) -> Path:
        return self.path("processed")

    @property
    def figures_dir(self) -> Path:
        return self.path("figures")

    # --- period --------------------------------------------------------------
    @property
    def start_date(self) -> date:
        return date.fromisoformat(self.raw["period"]["start_date"])

    @property
    def analysis_start(self) -> date:
        """First day of weather used by the production analysis and models."""
        value = self.raw["period"].get("analysis_start_date", self.raw["period"]["start_date"])
        return date.fromisoformat(str(value))

    @property
    def end_date(self) -> date:
        value = str(self.raw["period"]["end_date"])
        return date.today() if value == "today" else date.fromisoformat(value)

    # --- sections ------------------------------------------------------------
    @property
    def regions(self) -> list[Region]:
        return [Region(key=k, **v) for k, v in self.raw["regions"].items()]

    @property
    def weather(self) -> dict[str, Any]:
        return self.raw["weather"]

    @property
    def prices(self) -> dict[str, Any]:
        return self.raw["prices"]

    @property
    def production(self) -> dict[str, Any]:
        return self.raw["production"]


def load_config(path: str | Path = DEFAULT_CONFIG) -> Config:
    with open(path, encoding="utf-8") as fh:
        return Config(raw=yaml.safe_load(fh))
