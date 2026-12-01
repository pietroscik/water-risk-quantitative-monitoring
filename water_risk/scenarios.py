"""Scenari climatici IPCC: non-stazionarieta' dei Tr + effetto compound (guida, sez. 7)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import t as student_t

from water_risk.aal import scenario_losses
from water_risk.config import (
    AEP_GRID_ASC,
    BATCH_SIZE,
    DEFAULT_SOIL_BETA,
    DEPTH_MATRIX_M,
    DF_T,
    N_SIM,
    RHO_BASIN,
    RHO_MACRO,
    SEED,
    TAU_SPI,
)
from water_risk.damage import damage_ratio
from water_risk.montecarlo import _latent_weights

# Orizzonte ~2040-2050: lambda_freq comprime i Tr, spi_shift sposta l'SPI,
# compound_on attiva il moltiplicatore di tirante da suolo compattato.
SCENARIOS: dict[str, dict] = {
    "1_Baseline_Stazionario": {"lambda_freq": 1.00, "spi_shift": 0.00, "compound_on": False},
    "2_SSP245_Solo_NonStaz": {"lambda_freq": 1.60, "spi_shift": -0.35, "compound_on": False},
    "3_SSP245_NonStaz_Compound": {"lambda_freq": 1.60, "spi_shift": -0.35, "compound_on": True},
    "4_SSP585_NonStaz_Compound": {"lambda_freq": 2.40, "spi_shift": -0.70, "compound_on": True},
}


def build_ep_matrix_for_depth_mult(gdf: pd.DataFrame, depth_mult: np.ndarray) -> np.ndarray:
    """Matrice EP (n_assets, 5) con moltiplicatore di tirante asset-specifico.

    Preserva la non-linearita' delle curve JRC applicando il moltiplicatore
    alla profondita' prima dell'interpolazione.
    """
    n_assets = len(gdf)
    ep_mat = np.zeros((n_assets, 5), dtype=np.float64)
    for idx, (_, row) in enumerate(gdf.iterrows()):
        val = float(row["asset_value_eur"])
        cls = str(row["asset_class"]).lower()
        m = float(depth_mult[idx])
        f_p3 = float(row["pct_p3"]) / 100.0
        f_p2 = float(row["pct_p2"]) / 100.0
        f_p1 = float(row["pct_p1"]) / 100.0
        losses = {}
        for scen, depths in DEPTH_MATRIX_M.items():
            dr_p3 = damage_ratio(depths["p3"] * m, cls)
            dr_p2 = damage_ratio(depths["p2"] * m, cls)
            dr_p1 = damage_ratio(depths["p1"] * m, cls)
            losses[scen] = val * (f_p3 * dr_p3 + f_p2 * dr_p2 + f_p1 * dr_p1)
        ep_mat[idx] = [losses["P1"], losses["P1"], losses["P2"], losses["P3"], 0.0]
    return ep_mat


def soil_beta_array(gdf: pd.DataFrame) -> np.ndarray:
    if "soil_beta" in gdf.columns:
        return gdf["soil_beta"].to_numpy(dtype=np.float64)
    return np.full(len(gdf), DEFAULT_SOIL_BETA)


def build_regime_ep_matrices(gdf: pd.DataFrame) -> dict[str, np.ndarray]:
    """Matrici EP per i tre regimi di umidita' del suolo (Normale/Severa/Estrema)."""
    beta = soil_beta_array(gdf)
    return {
        "normal": build_ep_matrix_for_depth_mult(gdf, np.ones(len(gdf))),
        "severe": build_ep_matrix_for_depth_mult(gdf, 1.0 + beta * 0.50),
        "extreme": build_ep_matrix_for_depth_mult(gdf, 1.0 + beta * 1.50),
    }


def run_compound_mc(
    ep_regimes: dict[str, np.ndarray],
    basin_codes: np.ndarray,
    n_basins: int,
    aep_base_asc: np.ndarray = AEP_GRID_ASC,
    lambda_freq: float = 1.0,
    spi_shift: float = 0.0,
    compound_on: bool = False,
    rho_macro: float = RHO_MACRO,
    rho_basin: float = RHO_BASIN,
    df_t: int = DF_T,
    n_sim: int = N_SIM,
    batch_size: int = BATCH_SIZE,
    seed: int = SEED,
) -> np.ndarray:
    """Simula perdite aggregate con compressione dei Tr e regime-switching da SPI."""
    ep_extreme = ep_regimes["extreme"]
    n_assets = len(basin_codes)
    active_idx = np.where(ep_extreme[:, 0] > 0.0)[0]

    aep_proj = np.minimum(1.0, aep_base_asc * lambda_freq)
    w_macro, w_basin, w_idio = _latent_weights(rho_macro, rho_basin)

    rng = np.random.default_rng(seed)
    portfolio_losses = np.empty(n_sim, dtype=np.float64)

    for start in range(0, n_sim, batch_size):
        end = min(start + batch_size, n_sim)
        b_size = end - start

        spi_year = rng.normal(loc=spi_shift, scale=1.0, size=b_size)
        z_macro = rng.standard_normal((b_size, 1))
        z_basin = rng.standard_normal((b_size, n_basins))
        z_idio = rng.standard_normal((b_size, n_assets))
        chi2_scale = np.sqrt(df_t / rng.chisquare(df_t, size=(b_size, 1)))

        latent_g = w_macro * z_macro + w_basin * z_basin[:, basin_codes] + w_idio * z_idio
        u_aep = student_t.sf(latent_g * chi2_scale, df=df_t)

        if compound_on:
            mask_ext = spi_year < -2.5
            mask_sev = (spi_year >= -2.5) & (spi_year < -TAU_SPI)
            mask_norm = ~(mask_ext | mask_sev)
        else:
            mask_norm = np.ones(b_size, dtype=bool)
            mask_sev = np.zeros(b_size, dtype=bool)
            mask_ext = np.zeros(b_size, dtype=bool)

        batch_loss = np.zeros(b_size, dtype=np.float64)
        for i in active_idx:
            if np.any(mask_norm):
                batch_loss[mask_norm] += np.interp(
                    u_aep[mask_norm, i], aep_proj, ep_regimes["normal"][i],
                    left=ep_regimes["normal"][i, 0], right=0.0,
                )
            if np.any(mask_sev):
                batch_loss[mask_sev] += np.interp(
                    u_aep[mask_sev, i], aep_proj, ep_regimes["severe"][i],
                    left=ep_regimes["severe"][i, 0], right=0.0,
                )
            if np.any(mask_ext):
                batch_loss[mask_ext] += np.interp(
                    u_aep[mask_ext, i], aep_proj, ep_regimes["extreme"][i],
                    left=ep_regimes["extreme"][i, 0], right=0.0,
                )
        portfolio_losses[start:end] = batch_loss

    return portfolio_losses


def run_climate_stress_test(
    gdf_aal: pd.DataFrame,
    basin_codes: np.ndarray,
    n_basins: int,
    scenarios: dict[str, dict] | None = None,
    n_sim: int = N_SIM,
    batch_size: int = BATCH_SIZE,
    seed: int = SEED,
) -> pd.DataFrame:
    """Confronta gli scenari climatici e misura il delta su AAL, VaR 99.5% e TVaR 99.5%."""
    if scenarios is None:
        scenarios = SCENARIOS
    ep_regimes = build_regime_ep_matrices(gdf_aal)

    records = []
    base_aal = base_var995 = base_tvar995 = None
    for name, cfg in scenarios.items():
        losses = run_compound_mc(
            ep_regimes=ep_regimes,
            basin_codes=basin_codes,
            n_basins=n_basins,
            lambda_freq=cfg["lambda_freq"],
            spi_shift=cfg["spi_shift"],
            compound_on=cfg["compound_on"],
            n_sim=n_sim,
            batch_size=batch_size,
            seed=seed,
        )
        aal = float(np.mean(losses))
        var_995 = float(np.percentile(losses, 99.5))
        tvar_995 = float(np.mean(losses[losses >= var_995]))
        if base_aal is None:
            base_aal, base_var995, base_tvar995 = aal, var_995, tvar_995
        records.append(
            {
                "scenario": name,
                "aal_eur": round(aal, 2),
                "delta_aal_pct": round((aal / base_aal - 1.0) * 100.0, 1) if base_aal > 0 else 0.0,
                "pml_var995_eur": round(var_995, 2),
                "delta_var995_pct": round((var_995 / base_var995 - 1.0) * 100.0, 1)
                if base_var995 > 0
                else 0.0,
                "tvar995_eur": round(tvar_995, 2),
                "delta_tvar995_pct": round((tvar_995 / base_tvar995 - 1.0) * 100.0, 1)
                if base_tvar995 > 0
                else 0.0,
            }
        )
    return pd.DataFrame(records)


__all__ = [
    "SCENARIOS",
    "build_ep_matrix_for_depth_mult",
    "build_regime_ep_matrices",
    "run_compound_mc",
    "run_climate_stress_test",
    "scenario_losses",
]
