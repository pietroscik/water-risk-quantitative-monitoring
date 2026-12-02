"""Perdita attesa annua (AAL) via integrazione numerica della curva EP (guida, sez. 3)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from water_risk.config import (
    AEP_GRID_ASC,
    DEPTH_MATRIX_M,
    RETURN_PERIODS,
    TR_CODA,
    TR_INNESCO,
)
from water_risk.damage import damage_ratio


def scenario_losses(row: pd.Series) -> dict[str, float]:
    """Perdita Ground-Up (GUL) per ciascuno scenario di piena (P3/P2/P1).

    Richiede: asset_value_eur, asset_class, pct_p3, pct_p2, pct_p1 (in %).
    """
    val = float(row["asset_value_eur"])
    cls = str(row["asset_class"]).lower()
    f_p3 = float(row["pct_p3"]) / 100.0
    f_p2 = float(row["pct_p2"]) / 100.0
    f_p1 = float(row["pct_p1"]) / 100.0

    losses = {}
    for scen, depths in DEPTH_MATRIX_M.items():
        dr_p3 = damage_ratio(depths["p3"], cls)
        dr_p2 = damage_ratio(depths["p2"], cls)
        dr_p1 = damage_ratio(depths["p1"], cls)
        losses[scen] = val * (f_p3 * dr_p3 + f_p2 * dr_p2 + f_p1 * dr_p1)
    return losses


def compute_asset_aal(row: pd.Series) -> pd.Series:
    """Calcola perdite per scenario e AAL via regola dei trapezi sulla curva EP."""
    losses = scenario_losses(row)
    val = float(row["asset_value_eur"])

    aep = np.array(
        [
            1.0 / TR_INNESCO,
            1.0 / RETURN_PERIODS["P3"],
            1.0 / RETURN_PERIODS["P2"],
            1.0 / RETURN_PERIODS["P1"],
            1.0 / TR_CODA,
        ]
    )
    ep_losses = np.array(
        [0.0, losses["P3"], losses["P2"], losses["P1"], losses["P1"]]
    )

    aal_trap = float(np.sum(0.5 * (ep_losses[:-1] + ep_losses[1:]) * (aep[:-1] - aep[1:])))
    aal_tail = float(aep[-1] * ep_losses[-1])  # rettangolo [0, 1/1000] con perdita L(Tr=1000)
    aal_eur = aal_trap + aal_tail
    pure_rate_permille = (aal_eur / val * 1000.0) if val > 0 else 0.0

    return pd.Series(
        {
            "loss_tr35_eur": round(losses["P3"], 2),
            "loss_tr150_eur": round(losses["P2"], 2),
            "loss_tr400_eur": round(losses["P1"], 2),
            "aal_eur": round(aal_eur, 2),
            "pure_rate_permille": round(pure_rate_permille, 3),
        }
    )


def compute_portfolio_aal(df: pd.DataFrame) -> pd.DataFrame:
    """Applica compute_asset_aal a tutto il portafoglio e restituisce il DataFrame esteso."""
    aal_df = df.apply(compute_asset_aal, axis=1)
    return pd.concat([df, aal_df], axis=1)


def asset_ep_curve(row: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Curva EP dell'asset: (aep decrescente, perdite) con soglia di innesco e coda."""
    losses = scenario_losses(row)
    aep = np.array(
        [
            1.0 / TR_INNESCO,
            1.0 / RETURN_PERIODS["P3"],
            1.0 / RETURN_PERIODS["P2"],
            1.0 / RETURN_PERIODS["P1"],
            1.0 / TR_CODA,
        ]
    )
    ep_losses = np.array(
        [0.0, losses["P3"], losses["P2"], losses["P1"], losses["P1"]]
    )
    return aep, ep_losses


def analytical_aal(aep: np.ndarray, ep_losses: np.ndarray) -> float:
    """AAL analitica: trapezi su AEP decrescente + rettangolo di coda [0, aep[-1]]."""
    aal_trap = float(np.sum(0.5 * (ep_losses[:-1] + ep_losses[1:]) * (aep[:-1] - aep[1:])))
    return aal_trap + float(aep[-1] * ep_losses[-1])


__all__ = [
    "AEP_GRID_ASC",
    "scenario_losses",
    "compute_asset_aal",
    "compute_portfolio_aal",
    "asset_ep_curve",
    "analytical_aal",
]
