import numpy as np
import pytest

from water_risk.aal import compute_portfolio_aal
from water_risk.config import AEP_GRID_ASC
from water_risk.data import generate_sample_portfolio
from water_risk.montecarlo import (
    build_ep_losses_matrix,
    export_ep_curve,
    factorize_basins,
    portfolio_metrics,
    run_portfolio_mc,
    sensitivity_analysis,
)

N_SIM_SMALL = 20_000


@pytest.fixture(scope="module")
def portfolio():
    df = generate_sample_portfolio(n_assets=30, seed=7)
    gdf_aal = compute_portfolio_aal(df)
    basin_codes, unique_basins = factorize_basins(gdf_aal)
    ep_matrix = build_ep_losses_matrix(gdf_aal)
    return gdf_aal, basin_codes, len(unique_basins), ep_matrix


def test_ep_matrix_shape_and_order(portfolio):
    _, _, _, ep_matrix = portfolio
    assert ep_matrix.shape == (30, len(AEP_GRID_ASC))
    # Prima colonna = coda (Tr=1000) = loss Tr=400; ultima = 0 (soglia innesco)
    assert (ep_matrix[:, -1] == 0.0).all()
    assert (ep_matrix[:, 0] == ep_matrix[:, 1]).all()


def test_mc_converges_to_analytical_aal(portfolio):
    gdf_aal, basin_codes, n_basins, ep_matrix = portfolio
    losses = run_portfolio_mc(ep_matrix, basin_codes, n_basins, n_sim=N_SIM_SMALL, seed=42)
    aal_mc = float(np.mean(losses))
    aal_an = float(gdf_aal["aal_eur"].sum())
    # Coda Student-t pesante (df=5): la media campionaria converge lentamente
    assert abs(aal_mc / aal_an - 1.0) < 0.15


def test_mc_reproducible_with_seed(portfolio):
    _, basin_codes, n_basins, ep_matrix = portfolio
    l1 = run_portfolio_mc(ep_matrix, basin_codes, n_basins, n_sim=5_000, seed=1)
    l2 = run_portfolio_mc(ep_matrix, basin_codes, n_basins, n_sim=5_000, seed=1)
    assert np.array_equal(l1, l2)


def test_invalid_correlation_rejected(portfolio):
    _, basin_codes, n_basins, ep_matrix = portfolio
    with pytest.raises(ValueError):
        run_portfolio_mc(
            ep_matrix, basin_codes, n_basins,
            rho_macro=0.9, rho_basin=0.5, n_sim=1_000,
        )


def test_portfolio_metrics_keys(portfolio):
    gdf_aal, basin_codes, n_basins, ep_matrix = portfolio
    losses = run_portfolio_mc(ep_matrix, basin_codes, n_basins, n_sim=N_SIM_SMALL, seed=42)
    m = portfolio_metrics(losses, ep_matrix, aal_analytical=gdf_aal["aal_eur"].sum())
    for key in [
        "pml_var995_solvency2_eur",
        "pml_var990_eur",
        "tvar995_eur",
        "diversification_benefit_pct",
    ]:
        assert key in m.index
    assert m["pml_var995_solvency2_eur"] >= m["pml_var990_eur"] >= 0
    assert m["tvar995_eur"] >= m["pml_var995_solvency2_eur"]
    assert 0.0 <= m["diversification_benefit_pct"] <= 100.0


def test_ep_curve_monotonic_in_return_period(portfolio):
    _, basin_codes, n_basins, ep_matrix = portfolio
    losses = run_portfolio_mc(ep_matrix, basin_codes, n_basins, n_sim=N_SIM_SMALL, seed=42)
    ep = export_ep_curve(losses)
    assert ep["pml_eur"].is_monotonic_increasing
    assert (ep["tvar_eur"] >= ep["pml_eur"]).all()


def test_sensitivity_grid(portfolio):
    _, basin_codes, n_basins, ep_matrix = portfolio
    sens = sensitivity_analysis(
        ep_matrix, basin_codes, n_basins,
        rho_basin_grid=[0.5, 0.75], df_t_grid=[5, 30],
        n_sim=5_000, seed=42,
    )
    assert len(sens) == 4
    assert set(sens.columns) >= {"rho_basin", "df_t", "pml_var995_eur", "tvar995_eur"}
