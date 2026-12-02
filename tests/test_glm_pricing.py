import numpy as np
import pandas as pd
import pytest

from water_risk.glm_pricing import _gini_index, fit_actuarial_glm


def test_gini_perfect_equality_and_max():
    assert _gini_index(np.ones(100)) == pytest.approx(0.0, abs=1e-3)
    y = np.zeros(100); y[-1] = 100.0
    assert _gini_index(y) == pytest.approx(0.99, abs=0.02)


@pytest.fixture(scope="module")
def glm_df():
    rng = np.random.default_rng(0)
    n = 500
    df = pd.DataFrame({
        "asset_value_eur": rng.uniform(1e6, 5e7, n),
        "pct_p3": rng.uniform(0, 100, n),
        "pct_p2": rng.uniform(0, 50, n),
        "pct_p1": rng.uniform(0, 30, n),
        "bws_score": rng.uniform(0, 5, n),
        "drr_score": rng.uniform(0, 5, n),
        "gtd_score": rng.uniform(0, 5, n),
        "costante": np.ones(n),  # deve essere esclusa automaticamente
    })
    # AAL sintetica: effetto positivo di pct_p3, negativo di drr
    rate = 0.001 * np.exp(0.03 * df["pct_p3"] / 10 - 0.05 * df["drr_score"])
    df["aal_eur"] = df["asset_value_eur"] * rate * rng.gamma(2.0, 1.0, n)
    return df


def test_glm_tweedie_fit(glm_df):
    pytest.importorskip("statsmodels")
    res = fit_actuarial_glm(glm_df)
    assert res["n_obs"] == len(glm_df)
    assert "costante" not in res["covariates"]  # covariata costante esclusa
    tbl = res["relativity_table"]
    assert "relativity" in tbl.columns and (tbl["relativity"] > 0).all()
    # segno atteso: pct_p3 aumenta il premio, drr lo riduce
    assert tbl.loc["pct_p3", "relativity"] > 1.0
    assert tbl.loc["drr_score", "relativity"] < 1.0
    assert 0.0 <= res["deviance_explained"] <= 1.0
    assert res["dispersion_phi"] > 0
    assert 0.0 <= res["gini_index"] <= 1.0


def test_glm_hurdle_two_part(glm_df):
    pytest.importorskip("statsmodels")
    res = fit_actuarial_glm(glm_df)
    assert res["hurdle_logit"] is not None and res["hurdle_gamma"] is not None
    assert res["n_active"] <= res["n_obs"]
