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
    assert d["provenance_schema_version"] == 1
    assert len(d["execution_commit"]) == 40 and isinstance(d["working_tree_clean"], bool)
    assert d["config_sha256"] and d["seed"] == 1 and d["n_sim"] == 1000
    assert d["started_at_utc"] and d["completed_at_utc"]
    assert "numpy" in d["dependency_versions"]


def test_capture_non_sovrascrive_record_canonico(tmp_path):
    """Anche con run_id canonico, il runtime scrive un file .exec-* distinto."""
    import json

    from water_risk.run_manifest import RUN_ID, capture_run_provenance

    rec = capture_run_provenance(RUN_ID, {}, tmp_path, n_sim=10, seed=1)
    assert ".exec-" in rec.name and rec.name != f"{RUN_ID}.json"


def test_schema_unico_e_kpi_numerici(tmp_path):
    import json

    from water_risk.run_manifest import PROVENANCE_SCHEMA_VERSION, capture_run_provenance

    metrics = pd.DataFrame({"AAL_EUR": [2.4e9], "VaR99.5_EUR": [3.75e10], "TVaR99.5_EUR": [5.0e10]})
    rec = capture_run_provenance("test_schema", {"metrics": metrics}, tmp_path, n_sim=100, seed=7)
    d = json.loads(rec.read_text())
    assert d["provenance_schema_version"] == PROVENANCE_SCHEMA_VERSION
    assert d["kpi"]["aal_eur"] == 2.4e9 and d["kpi"]["baseline_var995_eur"] == 3.75e10
    assert d["kpi"]["tvar995_eur"] == 5.0e10
    assert d["code_commit"] == d["execution_commit"]
    assert "exec-" in rec.name  # mai sovrascrive il record canonico


def test_e2e_national_real_provenance(tmp_path):
    """E2E: run --national-real (pochi asset/sim) genera provenance runtime e
    verify_integrity sul repo resta verde (record canonico non toccato)."""
    import json
    import subprocess
    import sys

    from water_risk.verify_integrity import verify

    out = tmp_path / "wr-e2e"
    r = subprocess.run(
        [sys.executable, "-m", "water_risk.cli", "--national-real",
         "data/national/italy_municipal_water_risk.parquet",
         "--n-sim", "300", "--seed", "42", "--output-dir", str(out)],
        capture_output=True, text=True, cwd=Path(__file__).resolve().parent.parent,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    recs = list((out / "runs").glob("*.exec-*.json"))
    assert recs, "record runtime mancante"
    d = json.loads(recs[0].read_text())
    assert d["status"] == "success" and d["kpi"], "KPI non numerici nel record runtime"
    assert d["started_at_utc"] <= d["completed_at_utc"]
    # il record canonico del repo non e' stato sovrascritto
    canon = Path("output_national/runs/canonical_national_empirical_v1.json")
    assert canon.exists() and "exec-" not in canon.name
    assert verify() == []


def test_dirty_tree_national_run_not_canonical(tmp_path):
    """Run nazionale con working tree sporco: mai canonical, promozione bloccata."""
    import json

    import water_risk.run_manifest as rm
    from water_risk.run_manifest import RUN_ID, capture_run_provenance

    old = rm._working_tree_clean
    rm._working_tree_clean = lambda: False
    try:
        rec = capture_run_provenance(RUN_ID, {}, tmp_path, n_sim=10, seed=1, dataset_scope="national")
        d = json.loads(rec.read_text())
        assert d["dataset_scope"] == "national"
        assert d["canonical"] is False
        assert d["promotion_blocked"] is True
        assert d["run_code_commit"]  # riferimento all'artefatto canonico presente
    finally:
        rm._working_tree_clean = old


def test_exec_records_semantics(tmp_path):
    """verify_integrity valida i record runtime: schema, commit, KPI, canonical."""
    import json

    import water_risk.verify_integrity as vi
    from water_risk.run_manifest import capture_run_provenance

    import shutil as shutil_copy

    out = tmp_path / "output_national"
    shutil_copy.copytree("output_national", out, dirs_exist_ok=True)
    metrics = pd.DataFrame({"AAL_ANALYTICAL_EUR": [2.4e9], "AAL_SIMULATED_MC_EUR": [2.42e9],
                            "VaR99.5_EUR": [3.75e10], "TVaR99.5_EUR": [5.0e10]})
    capture_run_provenance("cli_run_1_100", {"metrics": metrics}, out, n_sim=100, seed=1)
    old_root = vi.REPO_ROOT
    try:
        vi.REPO_ROOT = Path(__file__).resolve().parent.parent
        problems = vi.verify(out)
    finally:
        vi.REPO_ROOT = old_root
    exec_problems = [p for p in problems if ".exec-" in p]
    assert exec_problems == [], exec_problems


def _make_exec_record(tmp_path, **overrides):
    import json

    from water_risk.run_manifest import capture_run_provenance

    metrics = pd.DataFrame({"AAL_ANALYTICAL_EUR": [2.4e9], "AAL_SIMULATED_MC_EUR": [2.42e9],
                            "VaR99.5_EUR": [3.75e10], "TVaR99.5_EUR": [5.0e10]})
    rec = capture_run_provenance("cli_run_neg", {"metrics": metrics}, tmp_path, n_sim=100, seed=1)
    d = json.loads(rec.read_text())
    d.update(overrides)
    rec.write_text(json.dumps(d))
    return rec


def _exec_problems_for(tmp_path, record):
    import water_risk.verify_integrity as vi

    old = vi.REPO_ROOT
    vi.REPO_ROOT = Path(__file__).resolve().parent.parent
    try:
        problems = []
        vi._verify_exec_records(record.parent.parent, problems)
    finally:
        vi.REPO_ROOT = old
    return [p for p in problems if record.name in p]


def test_negative_exec_commit_inesistente(tmp_path):
    rec = _make_exec_record(tmp_path, execution_commit="0" * 40)
    assert any("non esiste nel repo" in p for p in _exec_problems_for(tmp_path, rec))


def test_negative_hash_alterati(tmp_path):
    rec = _make_exec_record(tmp_path, config_sha256="a" * 64,
                            dataset_path="data/national/italy_municipal_water_risk.parquet",
                            data_sha256="b" * 64, dataset_scope="national")
    probs = _exec_problems_for(tmp_path, rec)
    assert any("config.yaml" in p for p in probs) and any("hash reale" in p for p in probs)


def test_negative_scope_non_ammesso(tmp_path):
    rec = _make_exec_record(tmp_path, dataset_scope="alien")
    assert any("dataset_scope" in p for p in _exec_problems_for(tmp_path, rec))


def test_negative_canonical_incoerente(tmp_path):
    rec = _make_exec_record(tmp_path, canonical=True, dataset_scope="synthetic")
    assert any("canonical=True incoerente" in p for p in _exec_problems_for(tmp_path, rec))
    rec2 = _make_exec_record(tmp_path, canonical=True, status="failed")
    assert any("canonical=True incoerente" in p for p in _exec_problems_for(tmp_path, rec2))


def test_negative_kpi_nan_e_timestamp(tmp_path):
    rec = _make_exec_record(tmp_path, kpi={"baseline_var995_eur": float("nan"), "tvar995_eur": 1.0})
    assert any("NaN" in p for p in _exec_problems_for(tmp_path, rec))
    rec2 = _make_exec_record(tmp_path, started_at_utc="non-una-data")
    assert any("ISO 8601" in p for p in _exec_problems_for(tmp_path, rec2))


def test_canonical_richiede_scope_national_e_success(tmp_path):
    import json

    from water_risk.run_manifest import RUN_ID, capture_run_provenance

    metrics = pd.DataFrame({"VaR99.5_EUR": [3.75e10], "TVaR99.5_EUR": [5.0e10]})
    # scope synthetic anche con run_id canonico: mai canonical
    d = json.loads(capture_run_provenance(RUN_ID, {"metrics": metrics}, tmp_path,
                                           n_sim=10, seed=1, dataset_scope="synthetic").read_text())
    assert d["canonical"] is False
    # scope national + tree pulito (simulato) + success + KPI: canonical True
    import water_risk.run_manifest as rm
    old_clean = rm._working_tree_clean
    rm._working_tree_clean = lambda: True
    try:
        d2 = json.loads(capture_run_provenance(RUN_ID, {"metrics": metrics}, tmp_path,
                                                n_sim=10, seed=1, dataset_scope="national").read_text())
    finally:
        rm._working_tree_clean = old_clean
    assert d2["canonical"] is True


def test_dataset_effettivo_e_execution_id(tmp_path):
    import json

    from water_risk.run_manifest import capture_run_provenance

    # run "nazionale" sul parquet reale: data_sha256 = hash del file passato
    rec = capture_run_provenance("t", {}, tmp_path, n_sim=10, seed=1, dataset_scope="national",
                                 dataset_path="data/national/italy_municipal_water_risk.parquet")
    d = json.loads(rec.read_text())
    import hashlib
    real = hashlib.sha256(Path("data/national/italy_municipal_water_risk.parquet").read_bytes()).hexdigest()
    assert d["data_sha256"] == real and d["dataset_path"].endswith(".parquet")
    assert d["execution_id"] in rec.name
    # run synthetic: nessun hash del parquet nazionale
    rec2 = capture_run_provenance("t2", {}, tmp_path, n_sim=10, seed=1, dataset_scope="synthetic")
    d2 = json.loads(rec2.read_text())
    assert d2["data_sha256"] is None and d2["dataset_path"] is None
    # due esecuzioni stesso run_id: file distinti (mai sovrascrittura)
    r1 = capture_run_provenance("same", {}, tmp_path, n_sim=10, seed=1)
    r2 = capture_run_provenance("same", {}, tmp_path, n_sim=10, seed=1)
    assert r1.name != r2.name and r1.exists() and r2.exists()


def test_negative_dataset_cambiato_durante_run(tmp_path):
    import json

    from water_risk.run_manifest import capture_run_provenance

    rec = capture_run_provenance("t", {}, tmp_path, n_sim=10, seed=1,
                                 dataset_scope="national",
                                 dataset_path="data/national/italy_municipal_water_risk.parquet",
                                 data_sha256_after_run="0" * 64)
    d = json.loads(rec.read_text())
    assert d["dataset_unchanged_during_run"] is False
    import water_risk.verify_integrity as vi
    old = vi.REPO_ROOT
    vi.REPO_ROOT = Path(__file__).resolve().parent.parent
    try:
        problems = []
        vi._verify_exec_records(rec.parent.parent, problems)
    finally:
        vi.REPO_ROOT = old
    assert any("cambiato durante la run" in p for p in problems if rec.name in p)


def test_negative_record_malformato_e_commit_inesistente(tmp_path):
    import water_risk.verify_integrity as vi

    runs = tmp_path / "output_national" / "runs"
    runs.mkdir(parents=True)
    (runs / "bad.exec-x.json").write_text("{non json")
    import json
    good = json.loads((Path("output_national/runs/canonical_national_empirical_v1.json")).read_text())
    good["record_type"] = "runtime_execution"
    good["execution_commit"] = "f" * 40  # commit inesistente
    (runs / "bad2.exec-y.json").write_text(json.dumps(good))
    old = vi.REPO_ROOT
    vi.REPO_ROOT = Path(__file__).resolve().parent.parent
    try:
        problems = []
        vi._verify_exec_records(runs.parent, problems)
    finally:
        vi.REPO_ROOT = old
    assert any("non parsabile" in p for p in problems)
    assert any("non esiste nel repo" in p for p in problems)


def test_negative_doppio_hash_obbligatorio_national(tmp_path):
    import json

    import water_risk.verify_integrity as vi
    from water_risk.run_manifest import capture_run_provenance

    # national senza hash post-run -> errore
    rec = capture_run_provenance("t", {}, tmp_path, n_sim=10, seed=1, dataset_scope="national",
                                 dataset_path="data/national/italy_municipal_water_risk.parquet")
    d = json.loads(rec.read_text())
    d.pop("data_sha256_after_run", None)
    d["dataset_unchanged_during_run"] = False  # incoerente: manca il post hash (expected True)
    rec.write_text(json.dumps(d))
    old = vi.REPO_ROOT
    vi.REPO_ROOT = Path(__file__).resolve().parent.parent
    try:
        problems = []
        vi._verify_exec_records(rec.parent.parent, problems)
    finally:
        vi.REPO_ROOT = old
    mine = [p for p in problems if rec.name in p]
    assert any("data_sha256_after_run mancante" in p for p in mine)
    assert any("incoerente" in p for p in mine)


def test_cli_percorso_relativo_da_altra_cwd(tmp_path):
    """La CLI risolve il dataset in percorso assoluto: stessa hash da qualsiasi cwd."""
    import json
    import subprocess
    import sys

    repo = Path(__file__).resolve().parent.parent
    out = tmp_path / "wr-cwd"
    r = subprocess.run(
        [sys.executable, "-m", "water_risk.cli", "--national-real",
         str(repo / "data/national/italy_municipal_water_risk.parquet"),
         "--n-sim", "200", "--seed", "1", "--output-dir", str(out)],
        capture_output=True, text=True, cwd="/tmp",  # cwd diversa dalla repo root
    )
    assert r.returncode == 0, r.stderr[-1500:]
    recs = list((out / "runs").glob("*.exec-*.json"))
    assert recs
    d = json.loads(recs[0].read_text())
    assert Path(d["dataset_path"]).is_absolute()
    import hashlib
    real = hashlib.sha256((repo / "data/national/italy_municipal_water_risk.parquet").read_bytes()).hexdigest()
    assert d["data_sha256"] == real and d["data_sha256_after_run"] == real


def test_negative_booleano_non_bool_o_incoerente(tmp_path):
    import json

    import water_risk.verify_integrity as vi
    from water_risk.run_manifest import capture_run_provenance

    rec = capture_run_provenance("t", {}, tmp_path, n_sim=10, seed=1, dataset_scope="national",
                                 dataset_path="data/national/italy_municipal_water_risk.parquet")
    d = json.loads(rec.read_text())
    d["dataset_unchanged_during_run"] = "false"  # stringa: deve essere rifiutata
    rec.write_text(json.dumps(d))
    old = vi.REPO_ROOT
    vi.REPO_ROOT = Path(__file__).resolve().parent.parent
    try:
        problems = []
        vi._verify_exec_records(rec.parent.parent, problems)
    finally:
        vi.REPO_ROOT = old
    assert any("non booleano" in p for p in problems if rec.name in p)


def test_cli_percorso_relativo_reale_da_cwd_esterna(tmp_path):
    """File in tmp passato con percorso RELATIVO da cwd esterna: la CLI deve
    risolverlo rispetto alla cwd e registrare hash del file reale."""
    import hashlib
    import json
    import subprocess
    import sys

    repo = Path(__file__).resolve().parent.parent
    ds = tmp_path / "mini.parquet"
    pd.read_parquet(repo / "data/national/italy_municipal_water_risk.parquet").head(50).to_parquet(ds)
    out = tmp_path / "wr-rel"
    r = subprocess.run(
        [sys.executable, "-m", "water_risk.cli", "--national-real", "mini.parquet",
         "--n-sim", "200", "--seed", "1", "--output-dir", str(out)],
        capture_output=True, text=True, cwd=tmp_path,  # percorso relativo rispetto a tmp_path
    )
    assert r.returncode == 0, r.stderr[-1500:]
    recs = list((out / "runs").glob("*.exec-*.json"))
    d = json.loads(recs[0].read_text())
    assert Path(d["dataset_path"]).is_absolute() and d["dataset_path"].endswith("mini.parquet")
    assert d["data_sha256"] == hashlib.sha256(ds.read_bytes()).hexdigest()
