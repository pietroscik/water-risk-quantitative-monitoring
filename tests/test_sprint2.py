import numpy as np
import pandas as pd
import pytest

from water_risk.bayesian import (
    PRIOR_AEP,
    bayesian_hazard_update,
    posterior_aep_beta_binomial,
)
from water_risk.benchmark import generate_benchmark_portfolio
from water_risk.loss_engine import (
    business_interruption_loss,
    total_loss_engine,
    water_deficit_score,
)
from water_risk.ppp import apply_cat_xl, parametric_trigger_sizing, risk_layering


@pytest.fixture(scope="module")
def bench():
    return generate_benchmark_portfolio(n_assets=100, seed=11)


def test_posterior_beta_binomial_no_events_keeps_prior():
    assert posterior_aep_beta_binomial(0, 10, PRIOR_AEP["P3"]) < PRIOR_AEP["P3"]
    assert posterior_aep_beta_binomial(0, 10, 0.0) < 0.01


def test_posterior_events_raise_aep_for_fuori_fascia():
    post = posterior_aep_beta_binomial(3, 10, prior_aep=0.0, prior_strength=10.0)
    assert post > 0.05  # 3 allagamenti in 10 anni -> frequenza empirica rilevante


def test_bayesian_override_only_upgrades(bench):
    df = bench.copy()
    df["sar_flood_events_10y"] = np.where(df["classe_ispra"] == "FUORI_FASCIA", 3, 0)
    df["sar_observation_years"] = 10
    out = bayesian_hazard_update(df)
    assert "classe_effettiva" in out.columns
    assert out["sar_override"].any()
    # nessun downgrade: h_posterior >= h_prior
    assert (out["h_posterior"] >= out["h_prior"] - 1e-9).all()


def test_water_deficit_score_bounds():
    assert water_deficit_score(0, 0) == 0.0
    assert water_deficit_score(5, 5) == 5.0


def test_business_interruption_zero_without_stress(bench):
    row = bench.iloc[0].copy()
    row["bws_score"], row["drr_score"] = 1.0, 1.0
    assert business_interruption_loss(row) == 0.0


def test_loss_engine_adds_stock_and_flow(bench):
    out = total_loss_engine(bench)
    for col in ["loss_stock_p3_eur", "loss_stock_p2_eur", "loss_stock_p1_eur", "loss_flow_eur", "loss_total_eur"]:
        assert col in out.columns
    assert (out["loss_stock_p1_eur"] >= out["loss_stock_p2_eur"]).all()
    assert (out["loss_stock_p2_eur"] >= out["loss_stock_p3_eur"]).all()
    assert np.isclose(out["loss_total_eur"], out["loss_stock_p1_eur"] + out["loss_flow_eur"]).all()


def test_cat_xl_reduces_net_var():
    rng = np.random.default_rng(0)
    losses = rng.lognormal(mean=15, sigma=1.5, size=50_000)
    res = apply_cat_xl(losses, retention=5e7, limit=2e8)
    assert res["net_var995_eur"] < res["gross_var995_eur"]
    assert res["ceded_var995_eur"] >= 0.0


def test_risk_layering_full_allocation():
    rng = np.random.default_rng(1)
    losses = rng.lognormal(mean=14, sigma=1.2, size=50_000)
    df = risk_layering(losses, retention=2e7, cat_xl_limit=1e8)
    assert len(df) == 3
    assert abs(df["share_aal_pct"].sum() - 100.0) < 0.01
    # la somma dei layer ricostruisce la perdita lorda
    assert abs(df["aal_eur"].sum() - float(np.mean(losses))) < 1.0


def test_parametric_trigger_consistency():
    rng = np.random.default_rng(2)
    losses = rng.lognormal(mean=14, sigma=1.0, size=50_000)
    tr = parametric_trigger_sizing(losses, trigger_aep=1.0 / 50.0, payout_per_event=1e6)
    assert tr["trigger_return_period_years"] == 50.0
    assert 0.0 < tr["trigger_probability"] <= 0.02
    assert tr["expected_annual_payout_eur"] > 0.0
