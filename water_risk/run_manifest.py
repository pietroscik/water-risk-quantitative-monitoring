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

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "output_national"
RUN_ID = "canonical_national_empirical_v1"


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
        "run_code_commit": _git_commit(),  # versione del CODICE che ha prodotto la run
        "manifest_note": "run_code_commit = commit del codice usato per generare i risultati; la release documentale e' taggata separatamente (es. v1.0.0).",
        "config_sha256": _sha256(REPO_ROOT / "config.yaml"),
        "data_provenance_sha256": data_hashes,
        "exposure": {
            "type": "empirica_ISTAT_OMI_CATASTO",
            "total_eur": 2248300000.0,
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


def build_run_reconciliation(output_dir: Path | str = DEFAULT_OUT) -> pd.DataFrame:
    """Tabella di riconciliazione di tutte le run/sensitivity citate nel paper.

    Ogni tabella/figura del working paper e' riconducibile a una riga qui:
    run_id, commit del codice, n_sim, seed, baseline e KPI di riferimento.
    """
    out = Path(output_dir)
    conf = pd.read_csv(out / "confronto_esposizione.csv", index_col=0)
    stress = pd.read_csv(out / "stress_test_compound.csv")
    coda = pd.read_csv(out / "sensitivity_coda_ep.csv")
    copula = pd.read_csv(out / "sensitivity_copula_t_vs_gaussiana.csv")
    rows = [
        {"run_id": "canonical_national_empirical_v1", "uso": "KPI canonici del paper (README, abstract, RUN_MANIFEST)",
         "n_sim": 100000, "seed": 42, "baseline_var995_eur": float(conf.loc["VaR99.5_EUR", "empirica_ISTAT_OMI_CATASTO"]),
         "aal_eur": float(conf.loc["AAL_EUR", "empirica_ISTAT_OMI_CATASTO"]),
         "tvar995_eur": float(conf.loc["TVaR99.5_EUR", "empirica_ISTAT_OMI_CATASTO"]),
         "fonte": "confronto_esposizione.csv / RUN_MANIFEST.json"},
        {"run_id": "run_illustrativa_sez3.1", "uso": "Tabella sez. 3.1 (convergenza AAL analitica vs MC)",
         "n_sim": 100000, "seed": 42, "baseline_var995_eur": 37.52e9, "aal_eur": 2.416e9, "tvar995_eur": 51.26e9,
         "fonte": "working_paper.md sez. 3.1 (nota run)"},
        {"run_id": "stress_30k", "uso": "Tabella scenari climatici sez. 5 e stress_test_compound.csv",
         "n_sim": 30000, "seed": 42, "baseline_var995_eur": float(stress.iloc[0]["pml_var995_eur"]),
         "aal_eur": float(stress.iloc[0]["aal_eur"]), "tvar995_eur": float(stress.iloc[0]["tvar995_eur"]),
         "fonte": "stress_test_compound.csv"},
        {"run_id": "sens_coda_ep_20k", "uso": "Sensitivity coda EP (fattore 0,5-2,0), rif. fattore 1,0",
         "n_sim": 20000, "seed": 42, "baseline_var995_eur": float(coda.loc[coda["fattore_coda"] == 1.0, "pml_var995_eur"].iloc[0]),
         "aal_eur": float("nan"), "tvar995_eur": float("nan"), "fonte": "sensitivity_coda_ep.csv"},
        {"run_id": "sens_copula_crn_20k", "uso": "Confronto t_5 vs Gaussiana (CRN), rif. t_5",
         "n_sim": 20000, "seed": 42, "baseline_var995_eur": float(copula.loc[copula["copula"] == "t_copula_df5", "pml_var995_eur"].iloc[0]),
         "aal_eur": float("nan"), "tvar995_eur": float("nan"), "fonte": "sensitivity_copula_t_vs_gaussiana.csv"},
        {"run_id": "sens_cv_10k", "uso": "Eterogeneita' intra-comunale CV 0-2, rif. CV=0",
         "n_sim": 10000, "seed": 42, "baseline_var995_eur": float("nan"), "aal_eur": float("nan"), "tvar995_eur": float("nan"),
         "fonte": "sensitivity_eterogeneita_cv.csv"},
        {"run_id": "benchmark_mc_800asset", "uso": "Convergenza MC su benchmark sintetico (NON scala nazionale)",
         "n_sim": "20k-200k", "seed": 42, "baseline_var995_eur": float("nan"), "aal_eur": float("nan"), "tvar995_eur": float("nan"),
         "fonte": "sensitivity_mc_convergence.csv"},
    ]
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description="Genera RUN_MANIFEST.json della run canonica")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    manifest = build_run_manifest(args.output_dir)
    path = args.output_dir / "RUN_MANIFEST.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    rec = build_run_reconciliation(args.output_dir)
    rec_path = args.output_dir / "run_reconciliation.csv"
    rec.to_csv(rec_path, index=False)
    print(f"scritto: {path} (run_id={manifest['run_id']}, commit={manifest['run_code_commit'][:8]})")
    print(f"scritto: {rec_path} ({len(rec)} run)")
    return path


if __name__ == "__main__":
    main()
