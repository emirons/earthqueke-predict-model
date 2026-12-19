"""Config dosyalarını okur. Tüm modüller yolları ve parametreleri buradan alır."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
FROZEN_DIR = CONFIG_DIR / "frozen"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
DOCS_DIR = ROOT / "docs"

USER_AGENT = "eqds/0.1 (research dataset builder)"


@lru_cache(maxsize=None)
def load(name: str) -> dict[str, Any]:
    """config/<name>.yaml dosyasını sözlük olarak döndürür."""
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)
