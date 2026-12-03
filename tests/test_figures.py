from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("matplotlib")

from water_risk.figures import (
    DEFAULT_FIGDIR,
    OUT_NATIONAL,
    lorenz_curve,
    ppp_var_layers,
)

FIG_FILES = [
    "fig1_glm_relativities_lorenz.png",
    "fig2_tail_ep_and_ppp_layering.png",
    "fig3_basin_euler_concentration.png",
    "fig4_tornado_sensitivity.png",
    "fig5_model_risk_decomposition.png",
]


def test_figures_exist_and_non_trivial():
    for name in FIG_FILES:
        p = DEFAULT_FIGDIR / name
        assert p.exists(), f"figura mancante: {p}"
        assert p.stat().st_size > 10 * 1024, f"figura troppo piccola: {p}"


def test_figures_inputs_present():
    for name in [
        "confronto_esposizione.csv",
        "curva_ep_aggregata_empirica.csv",
        "euler_allocation_bacini_empirica.csv",
        "glm_tweedie_relativita.csv",
        "glm_diagnostiche.csv",
        "risk_layering_ppp.csv",
        "stress_test_compound.csv",
        "sensitivity_copula_t_vs_gaussiana.csv",
        "sensitivity_eterogeneita_cv.csv",
    ]:
        assert (OUT_NATIONAL / name).exists(), f"input mancante: {name}"


def test_lorenz_curve_gini():
    x, lor, gini = lorenz_curve(np.ones(100))
    assert gini == pytest.approx(0.0, abs=1e-3)
    assert x[-1] == pytest.approx(1.0)
    y = np.zeros(100)
    y[-1] = 100.0
    _, _, gini_max = lorenz_curve(y)
    assert gini_max == pytest.approx(0.99, abs=0.02)


def test_lorenz_curve_weighted_monotone():
    rng = np.random.default_rng(0)
    y = rng.gamma(2.0, 1.0, 500)
    w = rng.uniform(0.5, 2.0, 500)
    x, lor, gini = lorenz_curve(y, w)
    assert np.all(np.diff(lor) >= -1e-12)
    assert 0.0 < gini < 1.0


def test_ppp_var_layers_soglie_fisse():
    r, c, b = ppp_var_layers(37.5e9, retention=2.0e9, cat_xl_limit=15.0e9)
    assert r == pytest.approx(2.0e9)
    assert c == pytest.approx(15.0e9)
    assert b == pytest.approx(20.5e9)
    assert r + c + b == pytest.approx(37.5e9)
    r, c, b = ppp_var_layers(1.0e9, retention=2.0e9, cat_xl_limit=15.0e9)
    assert (r, c, b) == (pytest.approx(1.0e9), pytest.approx(0.0), pytest.approx(0.0))
