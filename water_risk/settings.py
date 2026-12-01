"""Caricamento di config.yaml: ogni assunzione di scenario in un file leggibile."""

from __future__ import annotations

from pathlib import Path

import yaml

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"


def load_config(path: str | Path | None = None) -> dict:
    """Carica config.yaml; solleva FileNotFoundError se mancante."""
    cfg_path = Path(path) if path else DEFAULT_CONFIG_PATH
    with open(cfg_path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def get_section(config: dict, section: str) -> dict:
    if section not in config:
        raise KeyError(f"Sezione '{section}' mancante in config.yaml")
    return config[section]
