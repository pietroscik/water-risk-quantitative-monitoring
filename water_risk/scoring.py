"""Scoring composito non compensativo del water risk (guida, sez. 2)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from water_risk.config import (
    CRONIC_WEIGHTS,
    FLOOR_ALPHA,
    ISPRA_H_SCORES,
    W_ACUTO,
    W_CRONICO,
)


def chronic_wri_score(bws: float, drr: float, gtd: float) -> float:
    """Combinazione ponderata degli indicatori cronici WRI Aqueduct (scala 0-5)."""
    return (
        CRONIC_WEIGHTS["bws"] * float(bws)
        + CRONIC_WEIGHTS["drr"] * float(drr)
        + CRONIC_WEIGHTS["gtd"] * float(gtd)
    )


def composite_water_risk_score(
    h_ispra: float,
    c_wri: float,
    v_asset: float = 1.0,
    w_acuto: float = W_ACUTO,
    w_cronico: float = W_CRONICO,
    floor_alpha: float = FLOOR_ALPHA,
) -> float:
    """Score composito con floor non compensativo sul rischio acuto.

    R_tot = min(5, V_asset * max(w_a * H_ISPRA + w_c * C_WRI, alpha * H_ISPRA))
    """
    media_pond = w_acuto * h_ispra + w_cronico * c_wri
    return float(min(5.0, v_asset * max(media_pond, floor_alpha * h_ispra)))


def score_portfolio(df: pd.DataFrame) -> pd.DataFrame:
    """Aggiunge a un DataFrame di asset le colonne di scoring.

    Colonne richieste: classe_ispra (P1/P2/P3/FUORI_FASCIA), bws_score,
    drr_score, gtd_score, vulnerabilita (opzionale, default 1.0).
    """
    out = df.copy()
    out["h_ispra"] = out["classe_ispra"].map(ISPRA_H_SCORES).fillna(0.0)
    out["c_wri"] = [
        chronic_wri_score(b, d, g)
        for b, d, g in zip(out["bws_score"], out["drr_score"], out["gtd_score"])
    ]
    out["v_asset"] = out.get("vulnerabilita", pd.Series(1.0, index=out.index)).fillna(1.0)
    out["water_risk_score"] = [
        composite_water_risk_score(h, c, v)
        for h, c, v in zip(out["h_ispra"], out["c_wri"], out["v_asset"])
    ]
    return out
