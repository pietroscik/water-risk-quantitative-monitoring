import numpy as np
import pytest

from water_risk.aal import compute_portfolio_aal
from water_risk.data import generate_sample_portfolio
from water_risk.euler import allocation_report, compute_euler_allocation
from water_risk.montecarlo import build_ep_losses_matrix, factorize_basins
from water_risk.scenarios import (
    SCENARIOS,
    build_regime_ep_matrices,
    run_climate_stress_test,
    run_compound_mc,
)

N_SIM_SMALL = 20_000


@pytest.fixture(scope="module")
def portfolio():
    df = generate_sample_portfolio(n_assets=30, seed=7)
    gdf_aal = compute_portfolio_aal(df)
    basin_codes, unique_basins = factorize_basins(gdf_aal)
    ep_matrix = build_ep_losses_matrix(gdf_aal)
    return gdf_aal, basin_codes, len(unique_basins), ep_matrix


def test_euler_full_allocation(portfolio):
    gdf_aal, basin_codes, n_basins, ep_matrix = portfolio
    euler_asset, metrics = compute_euler_allocation(
        ep_matrix, basin_codes, n_basins, n_sim=N_SIM_SMALL, seed=42
    )
    assert abs(metrics["tvar_995_eur"] - metrics["euler_sum_check_eur"]) < 1.0
    assert euler_asset.shape[0] == len(gdf_aal)
    assert metrics["n_tail_scenarios"] > 0


def test_allocation_report_shares_sum_to_100(portfolio):
    gdf_aal, basin_codes, n_basins, ep_matrix = portfolio
    euler_asset, metrics = compute_euler_allocation(
        ep_matrix, basin_codes, n_basins, n_sim=N_SIM_SMALL, seed=42
    )
    df_asset, df_basin = allocation_report(gdf_aal, euler_asset, metrics)
    assert abs(df_asset["share_tvar_pct"].sum() - 100.0) < 0.01
    assert abs(df_basin["share_tvar_pct"].sum() - 100.0) < 0.05
    assert "tail_concentration_idx" in df_basin.columns


def test_regime_ep_matrices_ordered():
    df = generate_sample_portfolio(n_assets=10, seed=3)
    regimes = build_regime_ep_matrices(df)
    assert set(regimes.keys()) == {"normal", "severe", "extreme"}
    assert (regimes["extreme"] >= regimes["severe"]).all()
    assert (regimes["severe"] >= regimes["normal"]).all()


def test_baseline_scenario_is_stationary(portfolio):
    _, basin_codes, n_basins, _ = portfolio
    df = generate_sample_portfolio(n_assets=30, seed=7)
    regimes = build_regime_ep_matrices(df)
    losses = run_compound_mc(
        regimes, basin_codes, n_basins,
        lambda_freq=1.0, spi_shift=0.0, compound_on=False,
        n_sim=N_SIM_SMALL, seed=42,
    )
    assert float(np.mean(losses)) > 0.0


def test_climate_stress_test_deltas(portfolio):
    gdf_aal, basin_codes, n_basins, _ = portfolio
    stress = run_climate_stress_test(gdf_aal, basin_codes, n_basins, n_sim=N_SIM_SMALL, seed=42)
    assert len(stress) == len(SCENARIOS)
    base = stress.iloc[0]
    assert base["scenario"] == "1_Baseline_Stazionario"
    assert base["delta_aal_pct"] == 0.0
    assert base["delta_var995_pct"] == 0.0
    ssp585 = stress[stress["scenario"] == "4_SSP585_NonStaz_Compound"].iloc[0]
    assert ssp585["pml_var995_eur"] >= base["pml_var995_eur"]
    assert ssp585["delta_var995_pct"] > 0.0
