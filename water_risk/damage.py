"""Curve di danno profundidad-danno JRC Europa (Huizinga et al., 2017)."""

from __future__ import annotations

import numpy as np

from water_risk.config import DEFAULT_ASSET_CLASS, DEPTH_GRID, JRC_CURVES_EU


def damage_ratio(depth_m: float, asset_class: str) -> float:
    """Frazione di danno [0, 1] per profondita' idrica, interpolazione lineare JRC."""
    curve = JRC_CURVES_EU.get(str(asset_class).lower(), JRC_CURVES_EU[DEFAULT_ASSET_CLASS])
    return float(np.interp(depth_m, DEPTH_GRID, curve))
