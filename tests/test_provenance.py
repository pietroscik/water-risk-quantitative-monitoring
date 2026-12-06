from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from water_risk.model_risk_decomposition import (
    COLUMNS as DEC_COLUMNS,
    build_model_risk_decomposition,
)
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


def test_model_risk_decomposition_schema_and_math():
    df = build_model_risk_decomposition()
    assert list(df.columns) == DEC_COLUMNS
    assert len(df) == 6
    assert set(df["uncertainty_type"]) == {
        "specification", "scenario", "dependence", "exposure", "numerical",
    }
    assert np.allclose(df["delta_var995_eur"], df["max_var995_eur"] - df["min_var995_eur"], atol=0.02)
    expected = df["delta_var995_eur"] / df["baseline_var995_eur"] * 100
    assert np.allclose(df["relative_spread_pct"], expected, atol=0.02)
    assert (df["min_var995_eur"] <= df["max_var995_eur"]).all()
    # il rumore numerico deve essere (molto) piu' piccolo delle dimensioni strutturali
    num = df.loc[df["uncertainty_type"] == "numerical", "relative_spread_pct"].iloc[0]
    struct = df.loc[df["uncertainty_type"] != "numerical", "relative_spread_pct"]
    assert num < struct.min()


def test_fig5_png_present():
    from water_risk.figures import DEFAULT_FIGDIR

    p = DEFAULT_FIGDIR / "fig4_model_risk_decomposition.png"
    assert p.exists() and p.stat().st_size > 10 * 1024


def test_run_manifest_canonical():
    import json

    from water_risk.run_manifest import RUN_ID, build_run_manifest

    m = build_run_manifest()
    assert m["run_id"] == RUN_ID
    assert len(m["config_sha256"]) == 64
    assert "run_code_commit" in m and "git_commit" not in m
    assert m["monte_carlo"]["seed"] == 42
    assert m["results"]["VaR99.5_EUR"] > 3.7e10
    assert m["results"]["SSP585_compound"]["VaR99.5_EUR"] > m["results"]["VaR99.5_EUR"]
    p = Path("output_national/RUN_MANIFEST.json")
    assert p.exists() and json.loads(p.read_text())["run_id"] == RUN_ID


def test_run_reconciliation_and_integrity():
    from water_risk.run_manifest import build_run_reconciliation
    from water_risk.verify_integrity import verify

    rec = build_run_reconciliation()
    assert "canonical_national_empirical_v1" in set(rec["run_id"])
    assert len(rec) >= 6
    problems = verify()
    assert problems == [], problems


def test_reconciliation_from_json_records():
    import json

    from water_risk.run_manifest import build_run_reconciliation, write_run_records

    write_run_records()
    rec = build_run_reconciliation()
    row = rec[rec["run_id"] == "canonical_national_empirical_v1"].iloc[0]
    cc = str(row["code_commit"])
    assert len(cc) == 40  # hash valido (in clone completo = 6dd471e..., in shallow CI = HEAD)
    assert row["baseline_var995_eur"] > 3.7e10
    for rid in ("stress_30k", "sens_coda_ep_20k", "mc_convergence_nazionale"):
        assert rid in set(rec["run_id"])
        rec_path = Path("output_national/runs") / f"{rid}.json"
        assert rec_path.exists() and json.loads(rec_path.read_text())["code_commit"]


def test_verify_integrity_detects_tampering(tmp_path):
    import shutil

    from water_risk.verify_integrity import verify

    # copia isolata del minimo necessario
    out = tmp_path / "output_national"
    shutil.copytree("output_national", out, dirs_exist_ok=True)
    data = tmp_path / "data" / "national"
    data.mkdir(parents=True)
    shutil.copy("data/national/DATA_PROVENANCE.json", data / "DATA_PROVENANCE.json")
    shutil.copy("data/national/italy_municipal_water_risk.parquet", data / "italy_municipal_water_risk.parquet")
    shutil.copy("config.yaml", tmp_path / "config.yaml")
    # tampering: modifica un CSV di output
    target = out / "confronto_esposizione.csv"
    target.write_text(target.read_text().replace("2428976487.8", "9999999999.9"))
    import water_risk.verify_integrity as vi
    old_root = vi.REPO_ROOT
    try:
        vi.REPO_ROOT = tmp_path
        problems = vi.verify(out)
    finally:
        vi.REPO_ROOT = old_root
    assert problems, "la verifica deve fallire su file manomesso"


def test_capture_run_provenance_runtime(tmp_path):
    from water_risk.run_manifest import RUN_ID, capture_run_provenance

    rec = capture_run_provenance("test_run", {"metrics": pd.DataFrame({"VaR99.5_EUR": [1.0]})},
                                 tmp_path, n_sim=1000, seed=1)
    import json
    d = json.loads(rec.read_text())
    assert d["run_id"] == "test_run"
    assert len(d["git_commit"]) == 40 and isinstance(d["working_tree_clean"], bool)
    assert d["config_sha256"] and d["data_sha256"] and d["seed"] == 1 and d["n_sim"] == 1000
    assert d["started_at_utc"] and d["completed_at_utc"]
    assert "numpy" in d["dependency_versions"]


def test_capture_refuses_canonical_if_dirty(tmp_path):
    import water_risk.run_manifest as rm
    from water_risk.run_manifest import RUN_ID, capture_run_provenance

    old = rm._working_tree_clean
    rm._working_tree_clean = lambda: False  # simula tree sporco
    try:
        with pytest.raises(RuntimeError):
            capture_run_provenance(RUN_ID, {}, tmp_path, n_sim=10, seed=1)
    finally:
        rm._working_tree_clean = old
