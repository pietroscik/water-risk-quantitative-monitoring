"""Sensitivita' sull'esposizione: valore unitario medio + eterogeneita' settoriale.

Due dimensioni di analisi:
1. `exposure_sensitivity`: shift uniforme del valore medio unitario
   (450.000 EUR/unita' locale) -> AAL/VaR/TVaR scalano linearmente, le quote
   PPP no (soglie fissate in EUR assoluti).
2. `heterogeneity_sensitivity`: a parita' di esposizione totale, shock
   multiplicativi log-normali a media 1 con CV crescente (eterogeneita'
   dimensionale/settoriale ISTAT ATECO / immobilizzazioni materiali AIDA,
   come in cat-nat-analisi-spaziale) -> impatto NON lineare su VaR/TVaR,
   beneficio di diversificazione e quota di coda del Backstop Stato.

Compatibilita' parquet nazionale: se `n_imprese_tot` manca, viene derivata
da `asset_value_eur / base_value_per_unit_eur` (no KeyError).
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
DEFAULT_CV_GRID = [0.0, 0.5, 1.0, 1.5, 2.0]
NATIONAL_RETENTION_EUR = 2.0e9
NATIONAL_CAT_XL_LIMIT_EUR = 15.0e9


def ensure_units_column(df: pd.DataFrame, base_value_per_unit_eur: float,
                        value_col: str = "n_imprese_tot") -> pd.DataFrame:
    """Deriva n_imprese_tot da asset_value_eur se mancante (parquet nazionale)."""
    out = df.copy()
    if value_col not in out.columns:
        if "asset_value_eur" not in out.columns:
            raise KeyError("Servono 'n_imprese_tot' o 'asset_value_eur' per ancorare il valore")
        out[value_col] = out["asset_value_eur"] / base_value_per_unit_eur
    return out


def auto_ppp_thresholds(total_exposure_eur: float, national: bool = False) -> tuple[float, float]:
    """Soglie PPP: 2/15 Mld EUR sul nazionale reale, 5%/40% dell'esposizione sul benchmark."""
    if national:
        return NATIONAL_RETENTION_EUR, NATIONAL_CAT_XL_LIMIT_EUR
    return 0.02 * total_exposure_eur, 0.10 * total_exposure_eur


def _run_once(df: pd.DataFrame, n_sim: int, seed: int,
              retention: float, cat_xl_limit: float) -> dict:
    basin_codes, unique_basins = factorize_basins(df)
    gdf = compute_portfolio_aal(df)
    ep = build_ep_losses_matrix(gdf)
    losses = run_portfolio_mc(ep, basin_codes, len(unique_basins), n_sim=n_sim, seed=seed)
    m = portfolio_metrics(losses, ep, aal_analytical=gdf["aal_eur"].sum())
    lay = risk_layering(losses, retention=retention, cat_xl_limit=cat_xl_limit)
    state = lay[lay["layer"] == "3_Backstop_Stato"].iloc[0]
    firm = lay[lay["layer"] == "1_Ritenzione_Impresa"].iloc[0]
    cat = lay[lay["layer"] == "2_CatXL_Assicuratore"].iloc[0]
    return {
        "share_var995_firm_pct": firm["share_var995_pct"],
        "share_var995_catxl_pct": cat["share_var995_pct"],
        "total_exposure_eur": float(df["asset_value_eur"].sum()),
        "aal_eur": m["aal_analytical_eur"],
        "pml_var995_eur": m["pml_var995_solvency2_eur"],
        "tvar995_eur": m["tvar995_eur"],
        "mc_vs_analytical_pct": m["mc_vs_analytical_pct"],
        "div_benefit_pct": m["diversification_benefit_pct"],
        "share_var995_state_pct": state["share_var995_pct"],
    }


def exposure_sensitivity(
    df: pd.DataFrame,
    base_value_per_unit_eur: float = 450_000.0,
    value_grid: list[float] | None = None,
    n_sim: int = 100_000,
    seed: int = 42,
    retention: float | None = None,
    cat_xl_limit: float | None = None,
    national: bool = False,
    value_col: str = "n_imprese_tot",
) -> pd.DataFrame:
    """Sensitivita' sul valore medio unitario (shift uniforme)."""
    if value_grid is None:
        value_grid = DEFAULT_VALUE_GRID
    df = ensure_units_column(df, base_value_per_unit_eur, value_col)
    total_exposure = float((df[value_col] * base_value_per_unit_eur).sum())
    if retention is None or cat_xl_limit is None:
        retention, cat_xl_limit = auto_ppp_thresholds(total_exposure, national=national)

    records = []
    for v in value_grid:
        scaled = df.copy()
        scaled["asset_value_eur"] = scaled[value_col] * v
        rec = _run_once(scaled, n_sim, seed, retention, cat_xl_limit)
        rec["value_per_unit_eur"] = v
        records.append(rec)
    return pd.DataFrame(records)


def heterogeneity_sensitivity(
    df: pd.DataFrame,
    cv_grid: list[float] | None = None,
    n_sim: int = 100_000,
    seed: int = 42,
    retention: float | None = None,
    cat_xl_limit: float | None = None,
    national: bool = False,
) -> pd.DataFrame:
    """A parita' di esposizione totale, shock log-normali a media 1 con CV dato.

    CV = 0 -> portefeuille uniforme (omotetia). CV crescenti -> concentrazione
    aziendale crescente (coda paretiana delle immobilizzazioni materiali).
    """
    if cv_grid is None:
        cv_grid = DEFAULT_CV_GRID
    total_exposure = float(df["asset_value_eur"].sum())
    if retention is None or cat_xl_limit is None:
        retention, cat_xl_limit = auto_ppp_thresholds(total_exposure, national=national)

    records = []
    for cv in cv_grid:
        rng = np.random.default_rng(seed)
        if cv == 0.0:
            weights = np.ones(len(df))
        else:
            sigma = np.sqrt(np.log(1.0 + cv**2))
            mu = -0.5 * sigma**2  # E[W] = 1
            weights = rng.lognormal(mean=mu, sigma=sigma, size=len(df))
            # normalizzazione ponderata: stessa esposizione TOTALE esatta a ogni CV
            base = df["asset_value_eur"].to_numpy(dtype=np.float64)
            weights = weights * (base.sum() / float((base * weights).sum()))
        scaled = df.copy()
        scaled["asset_value_eur"] = scaled["asset_value_eur"] * weights
        rec = _run_once(scaled, n_sim, seed, retention, cat_xl_limit)
        rec["cv"] = cv
        rec["eff_cv"] = float(np.std(weights) / np.mean(weights))
        records.append(rec)
    return pd.DataFrame(records)
