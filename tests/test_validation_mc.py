import numpy as np
import pandas as pd

from water_risk.benchmark import generate_benchmark_portfolio
from water_risk.aal import compute_portfolio_aal
from water_risk.montecarlo import build_ep_losses_matrix, factorize_basins
from water_risk.validation_mc import (
    es_tail,
    summarize,
    tail_freq_binomial_interval,
    var995_order_statistic_ci,
)


def test_tail_freq_interval_monotone_in_n():
    lo20, hi20 = tail_freq_binomial_interval(20_000)
    lo100, hi100 = tail_freq_binomial_interval(100_000)
    # intervallo sulla FREQUENZA di coda: si stringe con n, MA non e' un IC del VaR
    assert (hi20 - lo20) > (hi100 - lo100)
    assert 0.004 < lo100 < 0.005 < hi100 < 0.006


def test_var_ci_order_statistics_in_eur():
    rng = np.random.default_rng(0)
    x = rng.lognormal(20, 1, 50_000)
    lo, hi = var995_order_statistic_ci(x)
    q = np.percentile(x, 99.5)
    assert lo < q < hi and lo > 0  # in EURO, contiene il punto stimato


def test_es_tail_exact_mass():
    rng = np.random.default_rng(1)
    x = rng.lognormal(20, 1, 10_000)
    es, n_tail = es_tail(x)
    assert n_tail == 50  # massa esatta 0,5% di 10.000
    naive = float(x[x >= np.percentile(x, 99.5)].mean())
    assert abs(es - naive) / naive < 0.05  # stesso ordine della media naive


def test_mc_stability_small_benchmark(tmp_path):
    from water_risk.validation_mc import run_mc_stability

    bench = tmp_path / "bench.parquet"
    generate_benchmark_portfolio(n_assets=60, seed=1).to_parquet(bench)
    df = run_mc_stability(bench, seeds=[1, 2], n_sims_list=[1_000, 2_000], batch_size=500)
    assert len(df) == 4
    assert (df["pml_var995_eur"] > 0).all()
    summ = summarize(df)
    assert len(summ) == 2 and (summ["n_seed"] == 2).all()
