"""Manifest della run nazionale canonica: canonical_national_empirical_v1.

Collega in un unico JSON: run_id, commit git, hash config e dati (SHA-256),
esposizione, seed, n_sim, parametri copula/clima e risultati AAL/VaR/TVaR.
Tutti i KPI pubblicati (README, working paper, executive summary) devono
ricavarsi da questa run; le altre esecuzioni sono benchmark/sensitivity.

Uso: python -m water_risk.run_manifest -> output_national/RUN_MANIFEST.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "output_national"
RUN_ID = "canonical_national_empirical_v1"
# Commit del CODICE che ha generato gli output canonici (output_national/*.csv),
# determinato da `git log --follow` su confronto_esposizione.csv: NON usare HEAD
# (la documentazione successiva non rigenera la run).
CANONICAL_RUN_CODE_COMMIT = "6dd471efd5a0bb7710e80f00ffcfb3b101c75d30"
PROVENANCE_SCHEMA_VERSION = 1


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT
        ).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def build_run_manifest(output_dir: Path | str = DEFAULT_OUT) -> dict:
    out = Path(output_dir)
    cfg = yaml.safe_load((REPO_ROOT / "config.yaml").read_text(encoding="utf-8"))
    confronto = pd.read_csv(out / "confronto_esposizione.csv", index_col=0)
    stress = pd.read_csv(out / "stress_test_compound.csv")
    mc = cfg["monte_carlo"]
    clim = cfg["climate_scenarios"]
    prov_path = REPO_ROOT / "data" / "national" / "DATA_PROVENANCE.json"
    data_hashes = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.exists() else {}

    ssp585 = stress[stress["scenario"].str.contains("SSP585")].iloc[0]
    manifest = {
        "run_id": RUN_ID,
        "run_code_commit": CANONICAL_RUN_CODE_COMMIT,  # versione del CODICE che ha prodotto la run
        "manifest_note": "run_code_commit = commit del codice usato per generare i risultati; la release documentale e' taggata separatamente (es. v1.0.0).",
        "config_sha256": _sha256(REPO_ROOT / "config.yaml"),
        "data_provenance_sha256": data_hashes,
        "exposure": {
            "type": "empirica_ISTAT_OMI_CATASTO",
            # SOMMA REALE della colonna asset_value_empirical_eur del parquet nazionale
            # (verificata: 2.248.288.162.260 EUR = 2.248,3 Mld EUR; un valore hardcoded
            #  di 2.248.300.000 era errato di un fattore 1000)
            "total_eur": float(
                pd.read_parquet(REPO_ROOT / "data" / "national" / "italy_municipal_water_risk.parquet")
                ["asset_value_empirical_eur"].astype(float).sum()
            ),
            "source_parquet": "data/national/italy_municipal_water_risk.parquet",
            "source_csv": "confronto_esposizione.csv (colonna empirica_ISTAT_OMI_CATASTO)",
        },
        "monte_carlo": {
            "n_sim": mc["n_sim"], "seed": mc["seed"], "batch_size": mc["batch_size"],
            "copula": "Student-t gerarchica",
            "rho_macro": mc["rho_macro"], "rho_basin": mc["rho_basin"], "df_t": mc["df_t"],
        },
        "climate_scenarios": clim["scenarios"],
        "results": {
            "AAL_EUR": float(confronto.loc["AAL_EUR", "empirica_ISTAT_OMI_CATASTO"]),
            "VaR99.5_EUR": float(confronto.loc["VaR99.5_EUR", "empirica_ISTAT_OMI_CATASTO"]),
            "TVaR99.5_EUR": float(confronto.loc["TVaR99.5_EUR", "empirica_ISTAT_OMI_CATASTO"]),
            "SSP585_compound": {
                "AAL_EUR": float(ssp585["aal_eur"]),
                "VaR99.5_EUR": float(ssp585["pml_var995_eur"]),
                "delta_VaR99.5_pct": float(ssp585["delta_var995_pct"]),
                "TVaR99.5_EUR": float(ssp585["tvar995_eur"]),
            },
        },
        "note": "KPI canonici del paper. Altre esecuzioni (es. run illustrativa 100k in sez. 3.1, "
                "stress a 30k sims, benchmark sintetico 800 asset) sono dichiarate come run/sensitivity "
                "alternative, non come KPI canonici.",
    }
    return manifest


def _git_commit_of(path: str) -> str:
    """Commit che ha touchato per ultimo un file (provenienza reale della run)."""
    try:
        return subprocess.run(
            ["git", "log", "-1", "--format=%H", "--", path],
            capture_output=True, text=True, cwd=REPO_ROOT,
        ).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _dep_versions() -> dict:
    import importlib.metadata as md
    out = {}
    for pkg in ("numpy", "pandas", "scipy", "statsmodels", "pyyaml"):
        try:
            out[pkg] = md.version(pkg)
        except Exception:
            out[pkg] = "n/a"
    return out


# Specifiche delle run: i KPI vengono letti dai CSV (mai inserted a mano).
RUN_SPECS = [
    {"run_id": "canonical_national_empirical_v1", "uso": "KPI canonici del paper",
     "n_sim": 100000, "seed": 42, "fonte": "output_national/confronto_esposizione.csv",
     "kpi": {"baseline_var995_eur": ("confronto_esposizione.csv", "VaR99.5_EUR", "empirica_ISTAT_OMI_CATASTO"),
             "aal_eur": ("confronto_esposizione.csv", "AAL_EUR", "empirica_ISTAT_OMI_CATASTO"),
             "tvar995_eur": ("confronto_esposizione.csv", "TVaR99.5_EUR", "empirica_ISTAT_OMI_CATASTO")}},
    {"run_id": "stress_30k", "uso": "Tabella scenari climatici sez. 5",
     "n_sim": 30000, "seed": 42, "fonte": "output_national/stress_test_compound.csv",
     "kpi": {"baseline_var995_eur": ("stress_test_compound.csv", 0, "pml_var995_eur"),
             "aal_eur": ("stress_test_compound.csv", 0, "aal_eur"),
             "tvar995_eur": ("stress_test_compound.csv", 0, "tvar995_eur")}},
    {"run_id": "sens_coda_ep_20k", "uso": "Sensitivity coda EP (rif. fattore 1,0)",
     "n_sim": 20000, "seed": 42, "fonte": "output_national/sensitivity_coda_ep.csv",
     "kpi": {"baseline_var995_eur": ("sensitivity_coda_ep.csv", "fattore_coda==1.0", "pml_var995_eur")}},
    {"run_id": "sens_copula_crn_20k", "uso": "Confronto t_5 vs Gaussiana CRN (rif. t_5)",
     "n_sim": 20000, "seed": 42, "fonte": "output_national/sensitivity_copula_t_vs_gaussiana.csv",
     "kpi": {"baseline_var995_eur": ("sensitivity_copula_t_vs_gaussiana.csv", "copula==t_copula_df5", "pml_var995_eur")}},
    {"run_id": "sens_cv_10k", "uso": "Eterogeneita' intra-comunale CV 0-2 (rif. CV=0)",
     "n_sim": 10000, "seed": 42, "fonte": "output_national/sensitivity_eterogeneita_cv.csv",
     "kpi": {"baseline_var995_eur": ("sensitivity_eterogeneita_cv.csv", "cv==min", "pml_var995_eur")}},
    {"run_id": "mc_convergence_nazionale", "uso": "Prima convergenza MC nazionale 10k-30k",
     "n_sim": "10k-30k", "seed": 42, "fonte": "output_national/sensitivity_mc_convergence_nazionale.csv",
     "kpi": {}},
    {"run_id": "benchmark_mc_800asset", "uso": "Convergenza MC benchmark sintetico (NON nazionale)",
     "n_sim": "20k-200k", "seed": 42, "fonte": "output_national/sensitivity_mc_convergence.csv",
     "kpi": {}},
]


def _read_kpi(out: Path, spec: dict) -> dict:
    kpis = {}
    for key, (fname, rowsel, col) in spec.get("kpi", {}).items():
        df = pd.read_csv(out / fname)
        rowsel = str(rowsel)
        if rowsel.startswith("fattore_coda=="):
            v = float(df.loc[df["fattore_coda"] == 1.0, col].iloc[0])
        elif rowsel.startswith("copula=="):
            v = float(df.loc[df["copula"] == rowsel.split("==")[1], col].iloc[0])
        elif rowsel == "cv==min":
            v = float(df.loc[df["cv"] == df["cv"].min(), col].iloc[0])
        elif rowsel.isdigit():
            v = float(df.iloc[int(rowsel)][col])
        else:  # etichetta di indice (es. VaR99.5_EUR in confronto_esposizione.csv)
            df = df.set_index(df.columns[0])
            v = float(df.loc[rowsel, col])
        kpis[key] = v
    return kpis


def write_run_records(output_dir: Path | str = DEFAULT_OUT) -> Path:
    """Scrive un record JSON immutabile per ogni run in output_national/runs/."""
    out = Path(output_dir)
    runs_dir = out / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    data_sha = _sha256(REPO_ROOT / "data" / "national" / "italy_municipal_water_risk.parquet")
    for spec in RUN_SPECS:
        rec = {
            "provenance_schema_version": PROVENANCE_SCHEMA_VERSION,
            "record_type": "historical_artifact",
            "run_id": spec["run_id"],
            "uso": spec["uso"],
            "code_commit": _git_commit_of(spec["fonte"]),
            "run_code_commit": CANONICAL_RUN_CODE_COMMIT if spec["run_id"] == RUN_ID else _git_commit_of(spec["fonte"]),
            "config_sha256": _sha256(REPO_ROOT / "config.yaml"),
            "data_sha256": data_sha,
            "seed": spec["seed"],
            "n_sim": spec["n_sim"],
            "kpi": _read_kpi(out, spec),
            "fonte": spec["fonte"],
            "dependency_versions": _dep_versions(),
        }
        (runs_dir / f"{spec['run_id']}.json").write_text(
            json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    return runs_dir


def build_run_reconciliation(output_dir: Path | str = DEFAULT_OUT) -> pd.DataFrame:
    """Tabella di riconciliazione generata dai record JSON in runs/ (non da metadati manuali)."""
    out = Path(output_dir)
    runs_dir = out / "runs"
    rows = []
    for rec_path in sorted(runs_dir.glob("*.json")):
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        kpi = rec.get("kpi", {})
        rows.append({
            "run_id": rec["run_id"],
            "uso": rec.get("uso", ""),
            "code_commit": rec.get("code_commit", ""),
            "n_sim": rec.get("n_sim"),
            "seed": rec.get("seed"),
            "baseline_var995_eur": kpi.get("baseline_var995_eur", float("nan")),
            "aal_eur": kpi.get("aal_eur", float("nan")),
            "tvar995_eur": kpi.get("tvar995_eur", float("nan")),
            "fonte": rec.get("fonte", ""),
        })
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description="Genera RUN_MANIFEST.json della run canonica")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    manifest = build_run_manifest(args.output_dir)
    path = args.output_dir / "RUN_MANIFEST.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    write_run_records(args.output_dir)
    rec = build_run_reconciliation(args.output_dir)
    rec_path = args.output_dir / "run_reconciliation.csv"
    rec.to_csv(rec_path, index=False)
    print(f"scritto: {path} (run_id={manifest['run_id']}, commit={manifest['run_code_commit'][:8]})")
    print(f"scritto: {rec_path} ({len(rec)} run)")
    return path


if __name__ == "__main__":
    main()


def _working_tree_clean() -> bool:
    r = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=REPO_ROOT)
    return not r.stdout.strip()


def _extract_kpis(results: dict) -> dict:
    """KPI numerici espliciti e verificabili (mai strutture annidate)."""
    kpis: dict[str, float] = {}
    metrics = results.get("metrics")
    if metrics is None:
        return kpis
    import pandas as _pd

    if isinstance(metrics, _pd.Series):
        items = metrics.to_dict().items()
    elif isinstance(metrics, _pd.DataFrame):
        items = metrics.iloc[0].to_dict().items()
    elif isinstance(metrics, dict):
        items = metrics.items()
    else:
        return kpis
    for k, v in items:
        if not isinstance(v, (int, float)):
            continue
        kl = str(k).lower()
        if "tvar" in kl:
            kpis["tvar995_eur"] = float(v)
        elif "var" in kl:
            kpis["baseline_var995_eur"] = float(v)
        elif "aal" in kl and "analytical" in kl:
            kpis["aal_analytical_eur"] = float(v)
        elif "aal" in kl and ("simulated" in kl or "mc" in kl):
            kpis["aal_simulated_mc_eur"] = float(v)
        elif "aal" in kl:
            kpis["aal_eur"] = float(v)
    return kpis


def capture_run_provenance(
    run_id: str,
    results: dict,
    output_dir: Path | str,
    n_sim: int,
    seed: int,
    started_at_utc: str | None = None,
    params: dict | None = None,
    status: str = "success",
    dataset_scope: str = "synthetic",
    dataset_path: str | None = None,
    data_sha256_at_load: str | None = None,
    data_sha256_after_run: str | None = None,
) -> Path:
    """Provenance runtime, schema v1 (unico con i record storici).

    - execution_commit: commit presente nel repo AL MOMENTO dell'esecuzione
      (distinto da run_code_commit, che e' il codice che ha PRODOTTO gli output
      canonici: i due non coincidono necessariamente).
    - kpi: sempre numerici e espliciti (aal_eur, baseline_var995_eur, tvar995_eur).
    - il record canonico storico NON viene mai sovrascritto: le esecuzioni
      runtime scrivono '<run_id>.exec-<commit8>.json'.
    """
    from datetime import datetime, timezone

    ALLOWED_SCOPES = {"national", "pilot", "synthetic"}
    if dataset_scope not in ALLOWED_SCOPES:
        raise ValueError(f"dataset_scope non ammesso: {dataset_scope!r} (ammessi: {sorted(ALLOWED_SCOPES)})")
    commit = _git_commit()
    clean = _working_tree_clean()
    now = datetime.now(timezone.utc).isoformat()
    # dataset EFFETTIVO: percorso passato dal chiamante; per il sintetico nessun file
    if dataset_path:
        data_file = Path(dataset_path)
        if not data_file.is_absolute():
            data_file = REPO_ROOT / data_file
        data_sha = data_sha256_at_load or (_sha256(data_file) if data_file.exists() else None)
        data_ref = str(Path(dataset_path))
    else:
        data_file = None
        data_sha = None
        data_ref = None  # portafoglio sintetico: provenance = generatore + config + seed
    import uuid
    execution_id = f"{now.replace(':', '').replace('-', '')[:14]}-{uuid.uuid4().hex[:8]}"
    # una run nazionale NON e' automaticamente la run canonica del paper:
    # canonical solo se: run_id canonico + scope national + tree pulito +
    # status success + KPI richiesti presenti e finiti
    kpi = _extract_kpis(results)
    required_kpis = ("baseline_var995_eur", "tvar995_eur")
    kpis_ok = all(k in kpi and isinstance(kpi[k], (int, float)) and np.isfinite(kpi[k]) for k in required_kpis)
    canonical = (run_id == RUN_ID) and dataset_scope == "national" and clean \
        and status == "success" and kpis_ok
    record = {
        "provenance_schema_version": PROVENANCE_SCHEMA_VERSION,
        "record_type": "runtime_execution",
        "run_id": run_id,
        "execution_id": execution_id,
        "dataset_scope": dataset_scope,
        "canonical": canonical,
        "execution_commit": commit,
        "code_commit": commit,  # stesso campo dello schema storico
        "run_code_commit": CANONICAL_RUN_CODE_COMMIT if run_id == RUN_ID else None,
        "working_tree_clean": clean,
        "promotion_blocked": (run_id == RUN_ID) and not clean,
        "config_sha256": _sha256(REPO_ROOT / "config.yaml"),
        "dataset_path": data_ref,
        "data_sha256": data_sha,  # hash acquisito al caricamento del dataset
        "data_sha256_after_run": data_sha256_after_run,
        "dataset_unchanged_during_run": (data_sha256_after_run is None) or (data_sha256_after_run == data_sha),
        "seed": seed,
        "n_sim": n_sim,
        "params": params or {},
        "dependency_versions": _dep_versions(),
        "started_at_utc": started_at_utc or now,
        "completed_at_utc": now,
        "status": status,
        "kpi": kpi,
    }
    out = Path(output_dir)
    runs_dir = out / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    # execution_id univoco: mai sovrascrivere esecuzioni precedenti
    path = runs_dir / f"{run_id}.exec-{execution_id}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
