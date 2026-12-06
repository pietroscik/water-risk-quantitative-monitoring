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


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description="Genera RUN_MANIFEST.json della run canonica")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    manifest = build_run_manifest(args.output_dir)
    path = args.output_dir / "RUN_MANIFEST.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"scritto: {path} (run_id={manifest['run_id']}, commit={manifest['run_code_commit'][:8]})")
    return path


if __name__ == "__main__":
    main()
