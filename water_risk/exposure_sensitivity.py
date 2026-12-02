"""Sensitivita' sul valore unitario di esposizione (es. 450.000 EUR/unita' locale).

Le perdite di ciascun asset scalano linearmente con asset_value_eur, quindi
AAL / VaR / TVaR scalano proporzionalmente. Cio' che NON scala linearmente e'
la ripartizione del Risk Layering PPP: ritenzione (2 Mld EUR) e Cat XL
(15 Mld EUR) sono fissate in euro assoluti, quindi al variare del valore
unitario cambiano le quote di AAL e VaR 99.5% assorbite da Imprese,
Assicuratori e Stato.

Riferimenti per calibrare il valore unitario reale: ISTAT (unita' locali e
addetti per settore ATECO,ESHY) e l'analisi delle performance delle imprese
italiane nel repository cat-nat-analisi-spaziale.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from water_risk.aal import compute_portfolio_aal
from water_risk.montecarlo import (
    build_ep_losses_matrix,
    factorize_basins,
    portfolio_metrics,
    run_portfolio_mc,
)
from water_risk.ppp import risk_layering

DEFAULT_VALUE_GRID = [250_000.0, 350_000.0, 450_000.0, 550_000.0, 650_000.0]


def exposure_sensitivity(
    df: pd.DataFrame,
    base_value_per_unit_eur: float = 450_000.0,
    value_grid: list[float] | None = None,
    n_sim: int = 100_000,
    seed: int = 42,
    retention: float = 2.0e9,
    cat_xl_limit: float = 15.0e9,
    value_col: str = "n_imprese_tot",
) -> pd.DataFrame:
    """Ricalcola metriche di portafoglio e PPP layering al variare del valore unitario.

    df deve contenere le colonne del dataset nazionale (asset_id, pfaf_id,
    pct_p3/p2/p1, bws/drr/gtd_score, asset_class, n_imprese_tot). Il campo
    asset_value_eur viene ricalcolato come n_imprese_tot * valore_unitario.
    """
    if value_grid is None:
        value_grid = DEFAULT_VALUE_GRID
    if value_col not in df.columns:
        raise KeyError(f"Colonna '{value_col}' mancante: serve il numero di unita' locali per ancorare il valore")

    basin_codes, unique_basins = factorize_basins(df)
    n_basins = len(unique_basins)

    records = []
    for v in value_grid:
        scaled = df.copy()
        scaled["asset_value_eur"] = scaled[value_col] * v
        gdf = compute_portfolio_aal(scaled)
        ep = build_ep_losses_matrix(gdf)
        losses = run_portfolio_mc(ep, basin_codes, n_basins, n_sim=n_sim, seed=seed)
        m = portfolio_metrics(losses, ep, aal_analytical=gdf["aal_eur"].sum())
        lay = risk_layering(losses, retention=retention, cat_xl_limit=cat_xl_limit)
        state = lay[lay["layer"] == "3_Backstop_Stato"].iloc[0]
        firm = lay[lay["layer"] == "1_Ritenzione_Impresa"].iloc[0]
        cat = lay[lay["layer"] == "2_CatXL_Assicuratore"].iloc[0]
        records.append(
            {
                "value_per_unit_eur": v,
                "total_exposure_eur": round(float(scaled["asset_value_eur"].sum()), 2),
                "aal_eur": m["aal_analytical_eur"],
                "pml_var995_eur": m["pml_var995_solvency2_eur"],
                "tvar995_eur": m["tvar995_eur"],
                "mc_vs_analytical_pct": m["mc_vs_analytical_pct"],
                "div_benefit_pct": m["diversification_benefit_pct"],
                "share_aal_firm_pct": firm["share_aal_pct"],
                "share_aal_catxl_pct": cat["share_aal_pct"],
                "share_aal_state_pct": state["share_aal_pct"],
                "share_var995_firm_pct": firm["share_var995_pct"],
                "share_var995_catxl_pct": cat["share_var995_pct"],
                "share_var995_state_pct": state["share_var995_pct"],
            }
        )
    return pd.DataFrame(records)
