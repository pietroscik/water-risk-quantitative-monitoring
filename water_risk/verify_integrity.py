"""Verifica automatica di integrita': SHA-256 dei dati vs DATA_PROVENANCE.json,
hash config vs RUN_MANIFEST, e coerenza KPI (confronto_esposizione.csv vs manifest).

Uso: python -m water_risk.verify_integrity [--output-dir output_national]
Esce con codice 0 se tutto coerente, 1 altrimenti.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify(output_dir: Path | str = REPO_ROOT / "output_national") -> list[str]:
    """Ritorna la lista dei problemi (vuota = tutto integro)."""
    out = Path(output_dir)
    problems: list[str] = []

    prov_path = REPO_ROOT / "data" / "national" / "DATA_PROVENANCE.json"
    if not prov_path.exists():
        problems.append("DATA_PROVENANCE.json mancante")
    else:
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        files = prov.get("files", prov)
        for name, meta in files.items():
            if isinstance(meta, dict) and meta.get("in_repo") is False:
                continue  # file raw non committato (es. OMI full 18 MB): solo la slim e' nel repo
            if isinstance(meta, dict) and "sha256" in meta:
                fname = meta.get("filename", name)
                p = None
                for cand in (REPO_ROOT / "data" / "national" / fname, REPO_ROOT / "data" / "external" / fname):
                    if cand.exists():
                        p = cand
                        break
                if p is None:
                    problems.append(f"file mancante: {fname}")
                elif _sha256(p) != meta["sha256"]:
                    problems.append(f"SHA-256 mismatch: {fname}")

    manifest_path = out / "RUN_MANIFEST.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        cfg_hash = _sha256(REPO_ROOT / "config.yaml")
        if manifest.get("config_sha256") != cfg_hash:
            problems.append("config.yaml non corrisponde al manifest (hash diverso)")
        conf = pd.read_csv(out / "confronto_esposizione.csv", index_col=0)
        for key in ("AAL_EUR", "VaR99.5_EUR", "TVaR99.5_EUR"):
            if key in conf.index:
                manifest_val = manifest["results"][key]
                csv_val = float(conf.loc[key, "empirica_ISTAT_OMI_CATASTO"])
                if abs(manifest_val - csv_val) > 1.0:  # tolleranza 1 EUR
                    problems.append(f"KPI {key}: manifest {manifest_val:.0f} vs CSV {csv_val:.0f}")
    else:
        problems.append("RUN_MANIFEST.json mancante")

    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verifica integrita' dati e KPI vs manifest")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT / "output_national")
    args = parser.parse_args(argv)
    problems = verify(args.output_dir)
    if problems:
        print("INTEGRITA' FALLITA:")
        for p in problems:
            print(" -", p)
        return 1
    print("OK: hash dati, config e KPI coerenti con DATA_PROVENANCE.json e RUN_MANIFEST.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
