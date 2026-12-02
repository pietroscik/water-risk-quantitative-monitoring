import numpy as np
import pandas as pd
import pytest

from water_risk.montecarlo import mc_convergence, tail_sensitivity
from water_risk.provenance import COLUMNS, build_provenance_matrix, render_markdown


def test_provenance_matrix_structure():
    df = build_provenance_matrix()
    assert list(df.columns) == COLUMNS
    assert len(df) >= 15
    nature = set(df["natura_epistemica"])
    assert any("assunto" in n for n in nature)
    assert any("osservato" in n for n in nature)
    assert any("scenario" in n for n in nature)
    # ogni riga deve avere fonte e sensitivity di riferimento
    assert df["fonte"].notna().all() and (df["fonte"] != "").all()
    assert df["sensitivity_di_riferimento"].notna().all()


def test_provenance_markdown_render():
    md = render_markdown(build_provenance_matrix())
    assert md.startswith("# Model Risk & Parameter Provenance Matrix")
    assert "| Parametro |" in md


def _toy_ep(n_assets: int = 40, n_basins: int = 4) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(0)
    ep = np.zeros((n_assets, 5))
    ep[:, 0] = rng.uniform(1e6, 1e8, n_assets)
    ep[:, 1] = ep[:, 0]
    ep[:, 2] = ep[:, 0] * 0.6
    ep[:, 3] = ep[:, 0] * 0.3
    basin_codes = rng.integers(0, n_basins, n_assets)
    return ep, basin_codes


def test_tail_sensitivity_monotone_in_var995():
    ep, bc = _toy_ep()
    df = tail_sensitivity(ep, bc, 4, factors=[0.5, 1.0, 2.0], n_sim=2_000, batch_size=500, seed=1)
    assert len(df) == 3
    v = df.sort_values("fattore_coda")["pml_var995_eur"].to_numpy()
    assert np.all(np.diff(v) > 0), "VaR 99,5% deve crescere con il fattore di coda"


def test_mc_convergence_columns():
    ep, bc = _toy_ep()
    df = mc_convergence(ep, bc, 4, n_sims_list=[2_000, 5_000], batch_size=500, seed=1)
    assert list(df["n_sim"]) == [2_000, 5_000]
    assert (df["n_oss_in_coda"] == [10, 25]).all()
    assert (df["pml_var995_eur"] > 0).all()
