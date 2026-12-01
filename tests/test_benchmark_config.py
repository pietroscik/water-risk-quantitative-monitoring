import numpy as np

from water_risk.benchmark import _BASINS, generate_benchmark_portfolio
from water_risk.settings import load_config


def test_config_yaml_loads_all_sections():
    cfg = load_config()
    for section in ["scoring", "ispra", "actuarial", "monte_carlo", "climate_scenarios", "benchmark_portfolio"]:
        assert section in cfg, f"manca la sezione {section}"
    mc = cfg["monte_carlo"]
    assert 0.0 <= mc["rho_macro"] <= mc["rho_basin"] <= 1.0
    assert mc["n_sim"] >= 50_000
    sc = cfg["climate_scenarios"]["scenarios"]
    assert len(sc) == 4
    assert sc["1_Baseline_Stazionario"]["lambda_freq"] == 1.0


def test_benchmark_portfolio_scope():
    df = generate_benchmark_portfolio(n_assets=800, seed=42)
    assert len(df) == 800
    assert df["pfaf_id"].nunique() == len(_BASINS)
    assert 10 <= df["pfaf_id"].nunique() <= 15
    assert set(df["classe_ispra"].unique()) <= {"P3", "P2", "P1", "FUORI_FASCIA"}
    assert set(df["asset_class"].unique()) <= {"industrial", "commercial", "residential", "agriculture"}
    # quote nette non superano il 100% (100.2 = tolleranza arrotondamento a 0.1)
    assert ((df["pct_p3"] + df["pct_p2"] + df["pct_p1"]) <= 100.2).all()
    # coordinate dentro l'Italia approssimativamente
    assert df["lat"].between(36.5, 47.2).all()
    assert df["lon"].between(6.5, 18.6).all()


def test_benchmark_reproducible():
    a = generate_benchmark_portfolio(n_assets=50, seed=1)
    b = generate_benchmark_portfolio(n_assets=50, seed=1)
    assert a.equals(b)


def test_benchmark_feeds_pipeline():
    from water_risk.aal import compute_portfolio_aal
    from water_risk.scoring import score_portfolio

    df = generate_benchmark_portfolio(n_assets=50, seed=3)
    scored = score_portfolio(df)
    assert (scored["water_risk_score"].between(0, 5)).all()
    aal = compute_portfolio_aal(df)
    assert (aal["aal_eur"] >= 0).all()
    assert np.isfinite(aal["aal_eur"]).all()
