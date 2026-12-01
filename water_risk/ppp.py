"""Risk Layering Pubblico-Privato: taglio della curva EP in 3 strati.

Layer: (1) Ritenzione aziendale (alta frequenza/bassa severita'),
(2) strato assicurativo/riassicurativo Cat XL (priorita' R, portata L),
(3) backstop pubblico/Statale per la coda estrema (oltre T_r di soglia).
Plus dimensionamento di un trigger parametrico satellitare (indennizzo
automatico al superamento di una soglia di area allagata osservata).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def apply_cat_xl(portfolio_losses: np.ndarray, retention: float, limit: float) -> dict:
    """Trattato Excess of Loss: ceduto = min(L, max(0, S - R))."""
    ceded = np.minimum(limit, np.maximum(0.0, portfolio_losses - retention))
    net = portfolio_losses - ceded
    return {
        "gross_var995_eur": float(np.percentile(portfolio_losses, 99.5)),
        "ceded_var995_eur": float(np.percentile(ceded, 99.5)),
        "net_var995_eur": float(np.percentile(net, 99.5)),
        "expected_ceded_eur": float(np.mean(ceded)),
    }


def risk_layering(
    portfolio_losses: np.ndarray,
    retention: float,
    cat_xl_limit: float,
    backstop_return_period: float = 200.0,
) -> pd.DataFrame:
    """Ripartisce la distribuzione delle perdite annue nei 3 layer PPP.

    Ritorna un DataFrame con AAL e VaR 99.5% per strato:
    Impresa (min(S,R)), Assicuratore/CatXL (min(L, max(0,S-R))),
    Stato/Backstop (max(0, S - R - L)).
    """
    layer_firm = np.minimum(portfolio_losses, retention)
    layer_cat = np.minimum(cat_xl_limit, np.maximum(0.0, portfolio_losses - retention))
    layer_state = np.maximum(0.0, portfolio_losses - retention - cat_xl_limit)

    aep_backstop = 1.0 / backstop_return_period
    pct = (1.0 - aep_backstop) * 100.0

    records = []
    for name, arr in [
        ("1_Ritenzione_Impresa", layer_firm),
        ("2_CatXL_Assicuratore", layer_cat),
        ("3_Backstop_Stato", layer_state),
    ]:
        records.append(
            {
                "layer": name,
                "aal_eur": round(float(np.mean(arr)), 2),
                "var995_eur": round(float(np.percentile(arr, 99.5)), 2),
                "share_aal_pct": 0.0,
                "share_var995_pct": 0.0,
            }
        )
    df = pd.DataFrame(records)
    tot_aal = df["aal_eur"].sum()
    tot_var = df["var995_eur"].sum()
    if tot_aal > 0:
        df["share_aal_pct"] = (df["aal_eur"] / tot_aal * 100.0).round(2)
    if tot_var > 0:
        df["share_var995_pct"] = (df["var995_eur"] / tot_var * 100.0).round(2)
    df.attrs["backstop_trigger_aep"] = aep_backstop
    return df


def parametric_trigger_sizing(
    portfolio_losses: np.ndarray,
    trigger_aep: float = 1.0 / 50.0,
    payout_per_event: float = 1.0e6,
) -> dict:
    """Dimensiona una polizza parametrica: paga `payout_per_event` quando la
    perdita di portafoglio supera la soglia al livello 1-trigger_aep."""
    threshold = float(np.percentile(portfolio_losses, (1.0 - trigger_aep) * 100.0))
    p_trigger = float(np.mean(portfolio_losses >= threshold))
    return {
        "trigger_aep": trigger_aep,
        "trigger_return_period_years": 1.0 / trigger_aep,
        "loss_threshold_eur": round(threshold, 2),
        "trigger_probability": round(p_trigger, 5),
        "expected_annual_payout_eur": round(p_trigger * payout_per_event, 2),
    }
