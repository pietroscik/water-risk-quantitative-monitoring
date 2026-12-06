import numpy as np
import pandas as pd

from water_risk.benchmark import generate_benchmark_portfolio
from water_risk.aal import compute_portfolio_aal
from water_risk.montecarlo import build_ep_losses_matrix, factorize_basins
from water_risk.validation_mc import quantile_ci_exceedance, summarize


def test_quantile_ci_exceedance_monotone_in_n():
    lo20, hi20 = quantile_ci_exceedance(20_000)
    lo100, hi100 = quantile_ci_exceedance(100_000)
    # all'aumentare di n l'IC sulla coda si stringe
    assert (hi20 - lo20) > (hi100 - lo100)
    assert 0.004 < lo100 < 0.005 < hi100 < 0.006


def test_mc_stability_small_benchmark(tmp_path):
    from water_risk.validation_mc import run_mc_stability

    bench = tmp_path / "bench.parquet"
    generate_benchmark_portfolio(n_assets=60, seed=1).to_parquet(bench)
    df = run_mc_stability(bench, seeds=[1, 2], n_sims_list=[1_000, 2_000], batch_size=500)
    assert len(df) == 4
    assert (df["pml_var995_eur"] > 0).all()
    summ = summarize(df)
    assert len(summ) == 2 and (summ["n_seed"] == 2).all()
