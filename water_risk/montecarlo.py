"""Motore Monte Carlo con copula Student-t gerarchica su bacini (guida, sez. 4-5)."""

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


def interp_ep_2d(
    u_aep: np.ndarray,
    aep_grid_asc: np.ndarray,
    ep_losses: np.ndarray,
) -> np.ndarray:
    """Interpolazione lineare 2D su griglia AEP crescente comune.

    u_aep: (B, N), aep_grid_asc: (K,), ep_losses: (N, K).
    Fuori griglia: sotto AEP[0] -> perdita di coda (col 0), sopra AEP[-1] -> 0.
    """
    k = aep_grid_asc.shape[0]
    idx = np.searchsorted(aep_grid_asc, u_aep, side="right") - 1
    idx_c = np.clip(idx, 0, k - 2)

    x0 = aep_grid_asc[idx_c]
    x1 = aep_grid_asc[idx_c + 1]
    t = (u_aep - x0) / (x1 - x0)

    asset_idx = np.arange(ep_losses.shape[0])[None, :]
    y0 = ep_losses[asset_idx, idx_c]
    y1 = ep_losses[asset_idx, idx_c + 1]
    res = y0 + t * (y1 - y0)

    res = np.where(u_aep <= aep_grid_asc[0], ep_losses[None, :, 0], res)
    res = np.where(u_aep >= aep_grid_asc[-1], 0.0, res)
    return res


def build_ep_losses_matrix(gdf_aal: pd.DataFrame, aep_grid_asc: np.ndarray = AEP_GRID_ASC) -> np.ndarray:
    """Matrice EP (n_assets, len(aep_grid)) allineata ad AEP_GRID_ASC.

    Ordine: [L(Tr=1000 coda), L(Tr=400), L(Tr=150), L(Tr=35), L(Tr=10)=0].
    """
    n_assets = len(gdf_aal)
    loss400 = gdf_aal["loss_tr400_eur"].to_numpy(dtype=np.float64)
    return np.column_stack(
        [
            loss400,
            loss400,
            gdf_aal["loss_tr150_eur"].to_numpy(dtype=np.float64),
            gdf_aal["loss_tr35_eur"].to_numpy(dtype=np.float64),
            np.zeros(n_assets, dtype=np.float64),
        ]
    )


def factorize_basins(gdf_aal: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Mappa pfaf_id -> indici interi; ritorna (basin_codes, unique_basins)."""
    basin_codes, unique_basins = pd.factorize(gdf_aal["pfaf_id"].fillna(-1))
    return basin_codes.astype(int), unique_basins


def _latent_weights(rho_macro: float, rho_basin: float) -> tuple[float, float, float]:
    if not 0.0 <= rho_macro <= rho_basin <= 1.0:
        raise ValueError("Deve valere 0 <= rho_macro <= rho_basin <= 1")
    return (
        np.sqrt(rho_macro),
        np.sqrt(rho_basin - rho_macro),
        np.sqrt(1.0 - rho_basin),
    )


def run_portfolio_mc(
    ep_losses_matrix: np.ndarray,
    basin_codes: np.ndarray,
    n_basins: int,
    aep_grid_asc: np.ndarray = AEP_GRID_ASC,
    rho_macro: float = RHO_MACRO,
    rho_basin: float = RHO_BASIN,
    df_t: int = DF_T,
    n_sim: int = N_SIM,
    batch_size: int = BATCH_SIZE,
    seed: int = SEED,
) -> np.ndarray:
    """Simula la distribuzione aggregata delle perdite annue (Copula Student-t gerarchica).

    Fattore macro-climatico + fattore di bacino (pfaf_id) + componente idiosincratica,
    con scala Chi-quadro per la dipendenza di coda. Usa Common Random Numbers (seed fisso).
    """
    n_assets = ep_losses_matrix.shape[0]
    active_idx = np.where(ep_losses_matrix[:, 0] > 0.0)[0]
    w_macro, w_basin, w_idio = _latent_weights(rho_macro, rho_basin)

    rng = np.random.default_rng(seed)
    portfolio_losses = np.empty(n_sim, dtype=np.float64)

    for start in range(0, n_sim, batch_size):
        end = min(start + batch_size, n_sim)
        b_size = end - start

        z_macro = rng.standard_normal((b_size, 1))
        z_basin = rng.standard_normal((b_size, n_basins))
        z_idio = rng.standard_normal((b_size, n_assets))

        latent_g = w_macro * z_macro + w_basin * z_basin[:, basin_codes] + w_idio * z_idio
        chi2_scale = np.sqrt(df_t / rng.chisquare(df_t, size=(b_size, 1)))
        u_aep = student_t.sf(latent_g * chi2_scale, df=df_t)

        batch_loss = interp_ep_2d(
            u_aep[:, active_idx], aep_grid_asc, ep_losses_matrix[active_idx]
        ).sum(axis=1)
        portfolio_losses[start:end] = batch_loss

    return portfolio_losses


def run_portfolio_mc_gaussian(
    ep_losses_matrix: np.ndarray,
    basin_codes: np.ndarray,
    n_basins: int,
    aep_grid_asc: np.ndarray = AEP_GRID_ASC,
    rho_macro: float = RHO_MACRO,
    rho_basin: float = RHO_BASIN,
    n_sim: int = N_SIM,
    batch_size: int = BATCH_SIZE,
    seed: int = SEED,
) -> np.ndarray:
    """Copula Gaussiana (controfattuale): stessi draw normali della t (CRN rigoroso).

    Stesso seed e stesso ordine di estrazione di run_portfolio_mc: le z sono
    identiche, si salta solo la scala Chi-quadro. Lambda_U = 0: sottostima
    sistematicamente la coda (model risk Solvency II).
    """
    from scipy.stats import norm

    n_assets = ep_losses_matrix.shape[0]
    active_idx = np.where(ep_losses_matrix[:, 0] > 0.0)[0]
    w_macro, w_basin, w_idio = _latent_weights(rho_macro, rho_basin)

    rng = np.random.default_rng(seed)
    portfolio_losses = np.empty(n_sim, dtype=np.float64)
    for start in range(0, n_sim, batch_size):
        end = min(start + batch_size, n_sim)
        b_size = end - start
        z_macro = rng.standard_normal((b_size, 1))
        z_basin = rng.standard_normal((b_size, n_basins))
        z_idio = rng.standard_normal((b_size, n_assets))
        rng.chisquare(5, size=(b_size, 1))  # stesso consumo del generatore -> CRN
        latent_g = w_macro * z_macro + w_basin * z_basin[:, basin_codes] + w_idio * z_idio
        u_aep = norm.sf(latent_g)
        batch_loss = interp_ep_2d(
            u_aep[:, active_idx], aep_grid_asc, ep_losses_matrix[active_idx]
        ).sum(axis=1)
        portfolio_losses[start:end] = batch_loss
    return portfolio_losses


def compare_copulas(
    ep_losses_matrix: np.ndarray,
    basin_codes: np.ndarray,
    n_basins: int,
    aep_grid_asc: np.ndarray = AEP_GRID_ASC,
    df_t: int = DF_T,
    n_sim: int = N_SIM,
    seed: int = SEED,
) -> pd.DataFrame:
    """Confronto t-copula vs Gaussiana con CRN: quantifica il model risk di coda."""
    losses_t = run_portfolio_mc(
        ep_losses_matrix, basin_codes, n_basins, aep_grid_asc=aep_grid_asc,
        df_t=df_t, n_sim=n_sim, seed=seed,
    )
    losses_g = run_portfolio_mc_gaussian(
        ep_losses_matrix, basin_codes, n_basins, aep_grid_asc=aep_grid_asc,
        n_sim=n_sim, seed=seed,
    )
    records = []
    for name, losses in (("t_copula_df%d" % df_t, losses_t), ("gaussian", losses_g)):
        records.append(
            {
                "copula": name,
                "aal_mc_eur": round(float(np.mean(losses)), 2),
                "pml_var990_eur": round(float(np.percentile(losses, 99.0)), 2),
                "pml_var995_eur": round(float(np.percentile(losses, 99.5)), 2),
                "tvar995_eur": round(float(np.mean(losses[losses >= np.percentile(losses, 99.5)])), 2),
            }
        )
    df = pd.DataFrame(records)
    t_row, g_row = df.iloc[0], df.iloc[1]
    df.attrs["var995_underestimate_pct"] = round(
        (1.0 - g_row["pml_var995_eur"] / t_row["pml_var995_eur"]) * 100.0, 2
    )
    return df


def portfolio_metrics(
    portfolio_losses: np.ndarray,
    ep_losses_matrix: np.ndarray,
    aal_analytical: float,
    aep_grid_asc: np.ndarray = AEP_GRID_ASC,
) -> pd.Series:
    """Metriche Solvency II: AAL, VaR 99.0/99.5, TVaR 99.5, beneficio di diversificazione."""
    aal_simulated = float(np.mean(portfolio_losses))
    var_995 = float(np.percentile(portfolio_losses, 99.5))
    var_990 = float(np.percentile(portfolio_losses, 99.0))
    tvar_995 = float(np.mean(portfolio_losses[portfolio_losses >= var_995]))

    standalone_var_995 = sum(
        float(
            np.interp(0.005, aep_grid_asc, ep_losses_matrix[i], left=ep_losses_matrix[i, 0], right=0.0)
        )
        for i in range(ep_losses_matrix.shape[0])
    )
    div_benefit_pct = (
        (1.0 - var_995 / standalone_var_995) * 100.0 if standalone_var_995 > 0 else 0.0
    )

    return pd.Series(
        {
            "aal_analytical_eur": round(aal_analytical, 2),
            "aal_simulated_mc_eur": round(aal_simulated, 2),
            "mc_vs_analytical_pct": round((aal_simulated / aal_analytical - 1.0) * 100.0, 2)
            if aal_analytical > 0
            else 0.0,
            "pml_var990_eur": round(var_990, 2),
            "pml_var995_solvency2_eur": round(var_995, 2),
            "tvar995_eur": round(tvar_995, 2),
            "standalone_var995_sum_eur": round(standalone_var_995, 2),
            "diversification_benefit_pct": round(div_benefit_pct, 1),
        }
    )


def export_ep_curve(
    portfolio_losses: np.ndarray,
    return_periods: list[int] | None = None,
) -> pd.DataFrame:
    """Curva EP aggregata di portafoglio (PML e TVaR per tempo di ritorno)."""
    if return_periods is None:
        return_periods = [10, 20, 25, 50, 100, 150, 200, 250, 500]
    records = []
    for tr in return_periods:
        aep = 1.0 / tr
        pct_level = (1.0 - aep) * 100.0
        pml_val = float(np.percentile(portfolio_losses, pct_level))
        tail_vals = portfolio_losses[portfolio_losses >= pml_val]
        tvar_val = float(np.mean(tail_vals)) if tail_vals.size > 0 else pml_val
        records.append(
            {
                "return_period_years": tr,
                "aep": round(aep, 5),
                "confidence_level_pct": round(pct_level, 3),
                "pml_eur": round(pml_val, 2),
                "tvar_eur": round(tvar_val, 2),
            }
        )
    return pd.DataFrame(records)


def sensitivity_analysis(
    ep_losses_matrix: np.ndarray,
    basin_codes: np.ndarray,
    n_basins: int,
    aep_grid_asc: np.ndarray = AEP_GRID_ASC,
    rho_macro: float = RHO_MACRO,
    rho_basin_grid: list[float] | None = None,
    df_t_grid: list[int] | None = None,
    n_sim: int = N_SIM,
    batch_size: int = BATCH_SIZE,
    seed: int = SEED,
) -> pd.DataFrame:
    """Sensitivita' del PML VaR 99.5% al variare di rho_basin e df_t (CRN)."""
    if rho_basin_grid is None:
        rho_basin_grid = [0.40, 0.60, 0.75, 0.85]
    if df_t_grid is None:
        df_t_grid = [3, 5, 10, 30]

    standalone_var_995 = sum(
        float(np.interp(0.005, aep_grid_asc, ep_losses_matrix[i], left=ep_losses_matrix[i, 0], right=0.0))
        for i in range(ep_losses_matrix.shape[0])
    )

    records = []
    for rho_b in rho_basin_grid:
        for df_val in df_t_grid:
            losses = run_portfolio_mc(
                ep_losses_matrix=ep_losses_matrix,
                basin_codes=basin_codes,
                n_basins=n_basins,
                aep_grid_asc=aep_grid_asc,
                rho_macro=rho_macro,
                rho_basin=rho_b,
                df_t=df_val,
                n_sim=n_sim,
                batch_size=batch_size,
                seed=seed,
            )
            var_995 = float(np.percentile(losses, 99.5))
            tvar_995 = float(np.mean(losses[losses >= var_995]))
            div_pct = (
                (1.0 - var_995 / standalone_var_995) * 100.0 if standalone_var_995 > 0 else 0.0
            )
            records.append(
                {
                    "rho_basin": rho_b,
                    "df_t": df_val,
                    "aal_mc_eur": round(float(np.mean(losses)), 2),
                    "pml_var995_eur": round(var_995, 2),
                    "tvar995_eur": round(tvar_995, 2),
                    "div_benefit_pct": round(div_pct, 1),
                }
            )
    return pd.DataFrame(records)


def tail_sensitivity(
    ep_losses_matrix: np.ndarray,
    basin_codes: np.ndarray,
    n_basins: int,
    factors: list[float] | None = None,
    aep_grid_asc: np.ndarray = AEP_GRID_ASC,
    n_sim: int = 20_000,
    batch_size: int = 500,
    seed: int = SEED,
) -> pd.DataFrame:
    """Sensitivity sulla rappresentazione della coda EP (T > 400 anni).

    La prima colonna della matrice EP e' la perdita di coda (L a Tr=1000,
    posta uguale a L(Tr=400)). Qui la si scala di un fattore f: f<1 / f>1
    rappresenta l'incertezza sulla regione T>400, dove vive il percentile 99,5%.
    """
    if factors is None:
        factors = [0.5, 0.75, 1.0, 1.5, 2.0]
    records = []
    for f in factors:
        ep = ep_losses_matrix.copy()
        ep[:, 0] = ep[:, 0] * f
        losses = run_portfolio_mc(
            ep, basin_codes, n_basins,
            aep_grid_asc=aep_grid_asc, n_sim=n_sim, batch_size=batch_size, seed=seed,
        )
        var_995 = float(np.percentile(losses, 99.5))
        records.append(
            {
                "fattore_coda": f,
                "aal_mc_eur": round(float(np.mean(losses)), 2),
                "pml_var995_eur": round(var_995, 2),
                "tvar995_eur": round(float(np.mean(losses[losses >= var_995])), 2),
            }
        )
    return pd.DataFrame(records)


def mc_convergence(
    ep_losses_matrix: np.ndarray,
    basin_codes: np.ndarray,
    n_basins: int,
    n_sims_list: list[int] | None = None,
    aep_grid_asc: np.ndarray = AEP_GRID_ASC,
    batch_size: int = 500,
    seed: int = SEED,
) -> pd.DataFrame:
    """Stabilita' del VaR/TVaR 99,5% al crescere del numero di simulazioni N.

    A N=100.000 ci sono 0,5% x 100.000 = 500 scenari in coda: la convergenza
    quantifica l'errore campionario del quantile estremo.
    """
    if n_sims_list is None:
        n_sims_list = [20_000, 50_000, 100_000, 200_000]
    records = []
    for n in n_sims_list:
        losses = run_portfolio_mc(
            ep_losses_matrix, basin_codes, n_basins,
            aep_grid_asc=aep_grid_asc, n_sim=n, batch_size=batch_size, seed=seed,
        )
        var_995 = float(np.percentile(losses, 99.5))
        records.append(
            {
                "n_sim": n,
                "aal_mc_eur": round(float(np.mean(losses)), 2),
                "pml_var995_eur": round(var_995, 2),
                "tvar995_eur": round(float(np.mean(losses[losses >= var_995])), 2),
                "n_oss_in_coda": int(0.005 * n),
            }
        )
    return pd.DataFrame(records)
