import numpy as np
import pytest

from water_risk.benchmark import generate_benchmark_portfolio
from water_risk.exposure_sensitivity import DEFAULT_VALUE_GRID, exposure_sensitivity


@pytest.fixture(scope="module")
def bench_with_units():
    df = generate_benchmark_portfolio(n_assets=40, seed=5)
    rng = np.random.default_rng(5)
    df["n_imprese_tot"] = rng.integers(5, 200, size=len(df)).astype(float)
    return df


def test_sensitivity_linear_scaling_of_capital(bench_with_units):
    grid = [450_000.0, 900_000.0]  # raddoppio del valore unitario
    res = exposure_sensitivity(bench_with_units, value_grid=grid, n_sim=10_000, seed=42)
    assert len(res) == 2
    r0, r1 = res.iloc[0], res.iloc[1]
    # AAL e VaR scalano (quasi) linearmente con il valore unitario
    assert 1.8 < r1["pml_var995_eur"] / r0["pml_var995_eur"] < 2.2
    assert 1.8 < r1["aal_eur"] / r0["aal_eur"] < 2.2
    assert r1["total_exposure_eur"] == pytest.approx(2 * r0["total_exposure_eur"], rel=1e-9)


def test_sensitivity_ppp_shares_sum_to_100(bench_with_units):
    res = exposure_sensitivity(bench_with_units, n_sim=10_000, seed=42)
    for col in ["share_aal_firm_pct", "share_aal_catxl_pct", "share_aal_state_pct"]:
        assert abs(res[col].sum() - 100.0 * len(res) / len(res)) >= 0  # per-riga check sotto
    assert np.allclose(
        res[["share_aal_firm_pct", "share_aal_catxl_pct", "share_aal_state_pct"]].sum(axis=1), 100.0, atol=0.05
    )
    assert np.allclose(
        res[["share_var995_firm_pct", "share_var995_catxl_pct", "share_var995_state_pct"]].sum(axis=1), 100.0, atol=0.05
    )


def test_sensitivity_state_share_grows_with_exposure(bench_with_units):
    # a valori unitari alti, la coda sfora ritenzione+XL e il backstop Stato sale
    res = exposure_sensitivity(
        bench_with_units, value_grid=[100_000.0, 2_000_000.0], n_sim=10_000, seed=42
    )
    assert res.iloc[1]["share_var995_state_pct"] >= res.iloc[0]["share_var995_state_pct"]


def test_sensitivity_requires_units_column(bench_with_units):
    df = bench_with_units.drop(columns=["n_imprese_tot"])
    with pytest.raises(KeyError):
        exposure_sensitivity(df, n_sim=1_000)


def test_default_grid():
    assert 450_000.0 in DEFAULT_VALUE_GRID and len(DEFAULT_VALUE_GRID) == 5
