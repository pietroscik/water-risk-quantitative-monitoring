import numpy as np
import pytest

from water_risk.aal import compute_portfolio_aal
from water_risk.benchmark import generate_benchmark_portfolio
from water_risk.exposure_sensitivity import (
    DEFAULT_CV_GRID,
    DEFAULT_VALUE_GRID,
    auto_ppp_thresholds,
    ensure_units_column,
    exposure_sensitivity,
    heterogeneity_sensitivity,
)
from water_risk.montecarlo import (
    build_ep_losses_matrix,
    compare_copulas,
    factorize_basins,
)


@pytest.fixture(scope="module")
def bench_with_units():
    df = generate_benchmark_portfolio(n_assets=40, seed=5)
    rng = np.random.default_rng(5)
    df["n_imprese_tot"] = rng.integers(5, 200, size=len(df)).astype(float)
    return df


def test_ensure_units_derives_from_value(bench_with_units):
    df = bench_with_units.drop(columns=["n_imprese_tot"])
    out = ensure_units_column(df, base_value_per_unit_eur=450_000.0)
    assert "n_imprese_tot" in out.columns
    assert np.allclose(out["n_imprese_tot"] * 450_000.0, out["asset_value_eur"])


def test_sensitivity_linear_scaling_of_capital(bench_with_units):
    grid = [450_000.0, 900_000.0]
    res = exposure_sensitivity(bench_with_units, value_grid=grid, n_sim=10_000, seed=42)
    r0, r1 = res.iloc[0], res.iloc[1]
    assert 1.8 < r1["pml_var995_eur"] / r0["pml_var995_eur"] < 2.2
    assert 1.8 < r1["aal_eur"] / r0["aal_eur"] < 2.2
    assert r1["total_exposure_eur"] == pytest.approx(2 * r0["total_exposure_eur"], rel=1e-9)


def test_sensitivity_ppp_auto_thresholds_activate_all_layers(bench_with_units):
    # soglie auto (5%/40% esposizione): il backstop deve essere attivo almeno ai valori alti
    res = exposure_sensitivity(bench_with_units, value_grid=[450_000.0, 2_000_000.0], n_sim=10_000, seed=42)
    assert res["share_var995_state_pct"].max() > 0.0


def test_auto_ppp_thresholds_national():
    r, l = auto_ppp_thresholds(2.247e12, national=True)
    assert (r, l) == (2.0e9, 15.0e9)
    r2, l2 = auto_ppp_thresholds(1.0e9, national=False)
    assert (r2, l2) == (2.0e7, 1.0e8)


def test_heterogeneity_increases_tail(bench_with_units):
    res = heterogeneity_sensitivity(bench_with_units, cv_grid=[0.0, 2.0], n_sim=10_000, seed=42)
    assert len(res) == 2
    assert res.iloc[0]["cv"] == 0.0
    # stessa esposizione attesa, ma coda piu' pesante con CV alto
    assert res.iloc[1]["pml_var995_eur"] >= res.iloc[0]["pml_var995_eur"]
    assert res.iloc[1]["eff_cv"] > 1.0  # CV teorico 2.0, campionario su 40 asset
    assert res.iloc[0]["eff_cv"] == 0.0


def test_heterogeneity_default_grid():
    assert DEFAULT_CV_GRID == [0.0, 0.5, 1.0, 1.5, 2.0]


def test_copula_comparison_gaussian_underestimates_tail():
    df = generate_benchmark_portfolio(n_assets=40, seed=5)
    gdf = compute_portfolio_aal(df)
    bc, ub = factorize_basins(gdf)
    ep = build_ep_losses_matrix(gdf)
    cmp = compare_copulas(ep, bc, len(ub), n_sim=20_000, seed=42)
    assert set(cmp["copula"]) == {"t_copula_df5", "gaussian"}
    t_row, g_row = cmp.iloc[0], cmp.iloc[1]
    assert g_row["pml_var995_eur"] <= t_row["pml_var995_eur"]
    assert g_row["tvar995_eur"] <= t_row["tvar995_eur"]
    assert cmp.attrs["var995_underestimate_pct"] >= 0.0
    # stessa AAL (le code non cambiano la media)
    assert abs(g_row["aal_mc_eur"] / t_row["aal_mc_eur"] - 1.0) < 0.10
