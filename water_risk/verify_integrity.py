"""Verifica automatica di integrita': SHA-256 dei dati vs DATA_PROVENANCE.json,
hash config vs RUN_MANIFEST, e coerenza KPI (confronto_esposizione.csv vs manifest).

Uso: python -m water_risk.verify_integrity [--output-dir output_national]
Esce con codice 0 se tutto coerente, 1 altrimenti.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_output_hashes(output_dir: Path | str = REPO_ROOT / "output_national") -> Path:
    """Registra gli SHA-256 di tutti i CSV/output in output_national/OUTPUT_SHA256.json."""
    out = Path(output_dir)
    hashes = {}
    volatile = {"OUTPUT_SHA256.json", "RUN_MANIFEST.json", "run_reconciliation.csv"}
    for f in sorted(out.rglob("*.csv")) + sorted(out.rglob("*.json")):
        rel = str(f.relative_to(out))
        if f.name in volatile or rel.startswith("runs/"):
            continue  # file auto-referenziali (contengono commit hash): coperti dai check KPI
        hashes[rel] = _sha256(f)
    path = out / "OUTPUT_SHA256.json"
    path.write_text(json.dumps({"files": hashes}, indent=1), encoding="utf-8")
    return path



def _verify_exec_records(out: Path, problems: list[str]) -> None:
    """Controlli semantici completi su ogni record runtime .exec-*.json (schema v1, runtime_execution)."""
    import math
    import re as _re
    from datetime import datetime

    runs_dir = out / "runs"
    if not runs_dir.exists():
        return
    actual_config = _sha256(REPO_ROOT / "config.yaml")
    parquet = REPO_ROOT / "data" / "national" / "italy_municipal_water_risk.parquet"
    actual_data = _sha256(parquet) if parquet.exists() else None
    for f in sorted(runs_dir.glob("*.exec-*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            problems.append(f"record runtime non parsabile: {f.name}")
            continue
        tag = f.name
        if d.get("provenance_schema_version") != 1:
            problems.append(f"{tag}: schema version != 1")
        if d.get("record_type") != "runtime_execution":
            problems.append(f"{tag}: record_type != runtime_execution")
        if d.get("dataset_scope") not in ("national", "pilot", "synthetic"):
            problems.append(f"{tag}: dataset_scope non ammesso")
        cc = str(d.get("execution_commit", ""))
        if not _re.fullmatch(r"[0-9a-f]{40}", cc):
            problems.append(f"{tag}: execution_commit non esadecimale 40")
        else:
            r = subprocess.run(["git", "cat-file", "-e", f"{cc}^{{commit}}"],
                               capture_output=True, cwd=REPO_ROOT)
            if r.returncode != 0:
                problems.append(f"{tag}: execution_commit {cc[:8]} non esiste nel repo")
        rcc = str(d.get("run_code_commit") or "")
        if rcc:
            if not _re.fullmatch(r"[0-9a-f]{40}", rcc):
                problems.append(f"{tag}: run_code_commit non valido")
            else:
                r = subprocess.run(["git", "cat-file", "-e", f"{rcc}^{{commit}}"],
                                   capture_output=True, cwd=REPO_ROOT)
                if r.returncode != 0:
                    problems.append(f"{tag}: run_code_commit {rcc[:8]} non esiste nel repo")
        # doppio hash obbligatorio per scope national/pilot, entrambi SHA-256 validi
        if d.get("dataset_scope") in ("national", "pilot"):
            for hfield in ("data_sha256", "data_sha256_after_run"):
                h = str(d.get(hfield) or "")
                if not h:
                    problems.append(f"{tag}: {hfield} mancante per scope {d.get('dataset_scope')}")
                elif not _re.fullmatch(r"[0-9a-f]{64}", h):
                    problems.append(f"{tag}: {hfield} non SHA-256 valido")
        if d.get("data_sha256_after_run") and d.get("data_sha256") \
                and d["data_sha256_after_run"] != d["data_sha256"]:
            problems.append(f"{tag}: dataset cambiato durante la run (hash pre != post)")
        # booleano OBBLIGATORIO e di tipo bool (una stringa "false" non vale)
        ub = d.get("dataset_unchanged_during_run")
        if not isinstance(ub, bool):
            problems.append(f"{tag}: dataset_unchanged_during_run mancante o non booleano")
        else:
            expected = (d.get("data_sha256_after_run") is None) or \
                       (d.get("data_sha256_after_run") == d.get("data_sha256"))
            if ub != expected:
                problems.append(f"{tag}: dataset_unchanged_during_run incoerente con gli hash")
        if not isinstance(d.get("working_tree_clean"), bool):
            problems.append(f"{tag}: working_tree_clean non booleano")
        if d.get("status") not in ("success", "failed"):
            problems.append(f"{tag}: status non valido")
        # timestamp: parsing ISO 8601 e confronto su oggetti datetime
        try:
            t0 = datetime.fromisoformat(d.get("started_at_utc", ""))
            t1 = datetime.fromisoformat(d.get("completed_at_utc", ""))
            if t0 > t1:
                problems.append(f"{tag}: started_at_utc > completed_at_utc")
        except Exception:
            problems.append(f"{tag}: timestamp mancanti o non ISO 8601")
        # hash: validi (64 hex) E corrispondenti ai file reali
        csha, dsha = str(d.get("config_sha256") or ""), str(d.get("data_sha256") or "")
        if not _re.fullmatch(r"[0-9a-f]{64}", csha):
            problems.append(f"{tag}: config_sha256 non valido")
        elif csha != actual_config:
            problems.append(f"{tag}: config_sha256 != hash reale di config.yaml")
        # data_sha256 deve corrispondere al DATASET EFFETTIVO (dataset_path), non sempre al parquet nazionale
        dpath = d.get("dataset_path")
        if dpath:
            df_path = Path(dpath)
            if not df_path.is_absolute():
                df_path = REPO_ROOT / df_path
            if not df_path.exists():
                problems.append(f"{tag}: dataset_path inesistente: {dpath}")
            elif not _re.fullmatch(r"[0-9a-f]{64}", dsha):
                problems.append(f"{tag}: data_sha256 non valido")
            elif dsha != _sha256(df_path):
                problems.append(f"{tag}: data_sha256 != hash reale di {dpath}")
        elif d.get("dataset_scope") in ("national", "pilot"):
            problems.append(f"{tag}: dataset_path mancante per scope {d.get('dataset_scope')}")
        # synthetic: nessun data_sha256 attribuito al parquet nazionale
        if d.get("dataset_scope") == "synthetic" and dsha and actual_data and dsha == actual_data:
            problems.append(f"{tag}: run synthetic non deve portare l'hash del parquet nazionale")
        if not d.get("execution_id") or d.get("execution_id") not in f.name:
            problems.append(f"{tag}: execution_id mancante o non coerente col nome file")
        # KPI: presenti, numerici, finiti
        kpi = d.get("kpi", {})
        for key in ("baseline_var995_eur", "tvar995_eur"):
            v = kpi.get(key)
            if not isinstance(v, (int, float)) or not math.isfinite(v):
                problems.append(f"{tag}: KPI {key} mancante/NaN/inf")
        # coerenza canonical: solo national + clean + success + KPI
        if d.get("canonical"):
            if not (d.get("dataset_scope") == "national" and d.get("working_tree_clean")
                    and d.get("status") == "success" and kpi):
                problems.append(f"{tag}: canonical=True incoerente (scope/clean/status/KPI)")
        if d.get("promotion_blocked") and d.get("canonical"):
            problems.append(f"{tag}: promotion_blocked e canonical insieme incoerenti")



def _verify_historical_records(out: Path, problems: list[str]) -> None:
    """Validazione simmetrica dei record historical_artifact (schema v1)."""
    import re as _re

    runs_dir = out / "runs"
    if not runs_dir.exists():
        return
    for f in sorted(runs_dir.glob("*.json")):
        if ".exec-" in f.name:
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            problems.append(f"{f.name}: record storico non parsabile")
            continue
        tag = f.name
        if d.get("provenance_schema_version") != 1:
            problems.append(f"{tag}: schema version != 1")
        if d.get("record_type") != "historical_artifact":
            problems.append(f"{tag}: record_type != historical_artifact")
        for field in ("code_commit", "run_code_commit"):
            cc = str(d.get(field) or "")
            if not _re.fullmatch(r"[0-9a-f]{40}", cc):
                problems.append(f"{tag}: {field} non esadecimale 40")
            else:
                r = subprocess.run(["git", "cat-file", "-e", f"{cc}^{{commit}}"],
                                   capture_output=True, cwd=REPO_ROOT)
                if r.returncode != 0:
                    problems.append(f"{tag}: {field} {cc[:8]} non esiste nel repo")
        # kpi vuoto ammesso solo per run a griglia (fonte CSV presente)
        if not d.get("kpi") and not d.get("fonte"):
            problems.append(f"{tag}: kpi mancanti")
        dsha = str(d.get("data_sha256") or "")
        if not _re.fullmatch(r"[0-9a-f]{64}", dsha):
            problems.append(f"{tag}: data_sha256 non valido")
        else:
            parquet = REPO_ROOT / "data" / "national" / "italy_municipal_water_risk.parquet"
            if parquet.exists() and dsha != _sha256(parquet):
                problems.append(f"{tag}: data_sha256 != hash reale del dataset nazionale")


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

    _verify_exec_records(out, problems)
    _verify_historical_records(out, problems)

    # hash di tutti gli output committati
    out_hashes = out / "OUTPUT_SHA256.json"
    if out_hashes.exists():
        expected = json.loads(out_hashes.read_text(encoding="utf-8"))["files"]
        for rel, sha in expected.items():
            f = out / rel
            if not f.exists():
                problems.append(f"output mancante: {rel}")
            elif _sha256(f) != sha:
                problems.append(f"SHA-256 output mismatch: {rel}")
    else:
        problems.append("OUTPUT_SHA256.json mancante (eseguire --write-hashes)")

    # coerenza stress-test vs manifest e riconciliazione
    if manifest_path.exists():
        stress = pd.read_csv(out / "stress_test_compound.csv")
        ssp = float(stress[stress["scenario"].str.contains("SSP585")].iloc[0]["pml_var995_eur"])
        if abs(manifest["results"]["SSP585_compound"]["VaR99.5_EUR"] - ssp) > 1.0:
            problems.append("KPI SSP5-8.5: manifest vs stress_test_compound.csv incoerenti")
    # cross-check semantico: record run canonica vs manifest vs CSV
    runs_dir = out / "runs"
    if manifest_path.exists() and (runs_dir / "canonical_national_empirical_v1.json").exists():
        rec = json.loads((runs_dir / "canonical_national_empirical_v1.json").read_text(encoding="utf-8"))
        m = json.loads(manifest_path.read_text(encoding="utf-8"))
        if rec.get("seed") != m["monte_carlo"]["seed"]:
            problems.append("seed record run canonica != manifest")
        if abs(rec["kpi"]["baseline_var995_eur"] - m["results"]["VaR99.5_EUR"]) > 1.0:
            problems.append("VaR record run canonica != manifest")
        if rec.get("data_sha256") != _sha256(REPO_ROOT / "data" / "national" / "italy_municipal_water_risk.parquet"):
            problems.append("data_sha256 record run canonica != parquet")
        # campi completi: code_commit esadecimale 40 che ESISTE nel repo
        cc = str(rec.get("code_commit", ""))
        import re as _re
        if not _re.fullmatch(r"[0-9a-f]{40}", cc):
            problems.append("code_commit record run canonica non esadecimale 40")
        else:
            r = subprocess.run(["git", "cat-file", "-e", f"{cc}^{{commit}}"],
                               capture_output=True, cwd=REPO_ROOT)
            if r.returncode != 0:
                problems.append(f"code_commit {cc[:8]} non esiste nel repository")
        if rec.get("config_sha256") != m.get("config_sha256"):
            problems.append("config_sha256 record run canonica != manifest")
        if rec.get("n_sim") != m["monte_carlo"]["n_sim"]:
            problems.append("n_sim record run canonica != manifest")
        if abs(rec["kpi"].get("aal_eur", 0) - m["results"]["AAL_EUR"]) > 1.0:
            problems.append("AAL record run canonica != manifest")
        if abs(rec["kpi"].get("tvar995_eur", 0) - m["results"]["TVaR99.5_EUR"]) > 1.0:
            problems.append("TVaR record run canonica != manifest")
    rec = out / "run_reconciliation.csv"
    if rec.exists() and manifest_path.exists():
        df = pd.read_csv(rec)
        row = df[df["run_id"] == "canonical_national_empirical_v1"]
        if row.empty:
            problems.append("run_reconciliation.csv senza la run canonica")
        else:
            r0 = row.iloc[0]
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            if abs(float(r0["baseline_var995_eur"]) - m["results"]["VaR99.5_EUR"]) > 1.0:
                problems.append("run_reconciliation VaR canonica != manifest")
            if int(r0["n_sim"]) != m["monte_carlo"]["n_sim"]:
                problems.append("run_reconciliation n_sim canonica != manifest")
            if int(r0["seed"]) != m["monte_carlo"]["seed"]:
                problems.append("run_reconciliation seed canonica != manifest")
            rec_json = runs_dir / "canonical_national_empirical_v1.json"
            hist = json.loads(rec_json.read_text(encoding="utf-8")) if rec_json.exists() else {}
            if hist:
                if str(r0.get("code_commit", "")) != str(hist.get("code_commit", "")):
                    problems.append("run_reconciliation code_commit != record storico")
                for kpi_key in ("aal_eur", "tvar995_eur"):
                    a, b = float(r0.get(kpi_key, "nan")), hist.get("kpi", {}).get(kpi_key, float("nan"))
                    if not (pd.isna(a) and pd.isna(b)) and abs(a - b) > 1.0:
                        problems.append(f"run_reconciliation {kpi_key} != record storico")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verifica integrita' dati e KPI vs manifest")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT / "output_national")
    parser.add_argument("--write-hashes", action="store_true",
                        help="rigenera OUTPUT_SHA256.json invece di verificare")
    args = parser.parse_args(argv)
    if args.write_hashes:
        p = write_output_hashes(args.output_dir)
        print(f"hash output registrati: {p}")
        return 0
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
