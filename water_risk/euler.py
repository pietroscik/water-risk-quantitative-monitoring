"""Allocazione di Euler sul TVaR 99.5% per asset e per bacino (guida, sez. 6)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import t as student_t

from water_risk.config import (
    AEP_GRID_ASC,
    BATCH_SIZE,
    DF_T,
    N_SIM,
    RHO_BASIN,
    RHO_MACRO,
    SEED,
)
from water_risk.montecarlo import _latent_weights


def compute_euler_allocation(
    ep_losses_matrix: np.ndarray,
    basin_codes: np.ndarray,
    n_basins: int,
    aep_grid_asc: np.ndarray = AEP_GRID_ASC,
    rho_macro: float = RHO_MACRO,
    rho_basin: float = RHO_BASIN,
    df_t: int = DF_T,
    alpha: float = 0.995,
    n_sim: int = N_SIM,
    batch_size: int = BATCH_SIZE,
    seed: int = SEED,
) -> tuple[np.ndarray, dict]:
    """Allocazione di Euler C_i = E[X_i | S >= VaR_alpha(S)] con two-pass CRN.

    Non alloca la matrice completa (n_sim, n_assets): il secondo passaggio valuta
    i singoli asset solo sul tail (alpha) degli scenari.
    """
    n_assets = ep_losses_matrix.shape[0]
    active_idx = np.where(ep_losses_matrix[:, 0] > 0.0)[0]
    w_macro, w_basin, w_idio = _latent_weights(rho_macro, rho_basin)

    rng_p1 = np.random.default_rng(seed)
    portfolio_losses = np.empty(n_sim, dtype=np.float64)
    for start in range(0, n_sim, batch_size):
        end = min(start + batch_size, n_sim)
        b_size = end - start
        z_macro = rng_p1.standard_normal((b_size, 1))
        z_basin = rng_p1.standard_normal((b_size, n_basins))
        z_idio = rng_p1.standard_normal((b_size, n_assets))
        chi2_draws = rng_p1.chisquare(df_t, size=(b_size, 1))
        latent_g = w_macro * z_macro + w_basin * z_basin[:, basin_codes] + w_idio * z_idio
        u_aep = student_t.sf(latent_g * np.sqrt(df_t / chi2_draws), df=df_t)
        batch_loss = np.zeros(b_size, dtype=np.float64)
        for i in active_idx:
            batch_loss += np.interp(
                u_aep[:, i], aep_grid_asc, ep_losses_matrix[i],
                left=ep_losses_matrix[i, 0], right=0.0,
            )
        portfolio_losses[start:end] = batch_loss

    var_alpha = float(np.percentile(portfolio_losses, alpha * 100.0))
    tail_global_mask = portfolio_losses >= var_alpha
    n_tail = int(np.sum(tail_global_mask))
    tvar_alpha = float(np.mean(portfolio_losses[tail_global_mask]))

    rng_p2 = np.random.default_rng(seed)
    tail_asset_sum = np.zeros(n_assets, dtype=np.float64)
    for start in range(0, n_sim, batch_size):
        end = min(start + batch_size, n_sim)
        b_size = end - start
        z_macro = rng_p2.standard_normal((b_size, 1))
        z_basin = rng_p2.standard_normal((b_size, n_basins))
        z_idio = rng_p2.standard_normal((b_size, n_assets))
        chi2_draws = rng_p2.chisquare(df_t, size=(b_size, 1))
        batch_mask = tail_global_mask[start:end]
        if not np.any(batch_mask):
            continue
        z_m_t = z_macro[batch_mask]
        z_b_t = z_basin[batch_mask]
        z_i_t = z_idio[batch_mask]
        scale_t = np.sqrt(df_t / chi2_draws[batch_mask])
        latent_g_t = w_macro * z_m_t + w_basin * z_b_t[:, basin_codes] + w_idio * z_i_t
        u_aep_t = student_t.sf(latent_g_t * scale_t, df=df_t)
        for i in active_idx:
            losses_i_tail = np.interp(
                u_aep_t[:, i], aep_grid_asc, ep_losses_matrix[i],
                left=ep_losses_matrix[i, 0], right=0.0,
            )
            tail_asset_sum[i] += float(np.sum(losses_i_tail))

    euler_tvar_asset = tail_asset_sum / n_tail
    metrics = {
        "var_995_eur": var_alpha,
        "tvar_995_eur": tvar_alpha,
        "euler_sum_check_eur": float(np.sum(euler_tvar_asset)),
        "n_tail_scenarios": n_tail,
    }
    return euler_tvar_asset, metrics


def allocation_report(
    gdf_aal: pd.DataFrame,
    euler_asset: np.ndarray,
    port_metrics: dict,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Report di allocazione per asset e per bacino (pfaf_id)."""
    tvar = port_metrics["tvar_995_eur"]
    var = port_metrics["var_995_eur"]

    df_asset = gdf_aal[["asset_id", "pfaf_id", "asset_value_eur", "aal_eur"]].copy()
    df_asset["euler_tvar995_eur"] = np.round(euler_asset, 2)
    df_asset["share_tvar_pct"] = np.round(df_asset["euler_tvar995_eur"] / tvar * 100.0, 3)
    df_asset["allocated_var995_eur"] = np.round(
        df_asset["euler_tvar995_eur"] / tvar * var, 2
    )
    df_asset["capital_to_aal_ratio"] = np.where(
        df_asset["aal_eur"] > 0,
        np.round(df_asset["allocated_var995_eur"] / df_asset["aal_eur"], 2),
        0.0,
    )
    df_asset = df_asset.sort_values("euler_tvar995_eur", ascending=False)

    df_basin = (
        df_asset.groupby("pfaf_id", dropna=False, as_index=False)
        .agg(
            n_assets=("asset_id", "count"),
            total_value_eur=("asset_value_eur", "sum"),
            aal_eur=("aal_eur", "sum"),
            euler_tvar995_eur=("euler_tvar995_eur", "sum"),
            allocated_var995_eur=("allocated_var995_eur", "sum"),
        )
    )
    df_basin["share_tvar_pct"] = np.round(
        df_basin["euler_tvar995_eur"] / tvar * 100.0, 2
    )
    df_basin["share_aal_pct"] = np.round(
        df_basin["aal_eur"] / df_basin["aal_eur"].sum() * 100.0, 2
    )
    df_basin["tail_concentration_idx"] = np.where(
        df_basin["share_aal_pct"] > 0,
        np.round(df_basin["share_tvar_pct"] / df_basin["share_aal_pct"], 2),
        0.0,
    )
    df_basin = df_basin.sort_values("euler_tvar995_eur", ascending=False)
    return df_asset, df_basin
