"""Model Risk Decomposition unificata del VaR 99,5% nazionale.

Ogni riga mappa una singola dimensione di incertezza (strutturale o numerica)
al suo intervallo [min(VaR99,5%), max(VaR99,5%)] e al file sorgente in
output_national/. La metrica relativa e' SEMPRE uno spread relativo rispetto
al baseline:

    delta_var995_eur    = max_var995_eur - min_var995_eur
    relative_spread_pct = delta_var995_eur / baseline_var995_eur * 100

(mai "incidenza" o "quota spiegata" di model risk: le dimensioni non sono
ortogonali e possono interagire.)

Uso: python -m water_risk.model_risk_decomposition
  -> output_national/model_risk_decomposition.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "output_national"

COLUMNS = [
    "dimension",
    "baseline_spec",
    "alternative_spec",
    "baseline_var995_eur",
    "min_var995_eur",
    "max_var995_eur",
    "delta_var995_eur",
    "relative_spread_pct",
    "uncertainty_type",
    "reference_csv",
]

BASELINE_VAR995_EUR = 37.50e9  # VaR 99,5% model-implied, portafoglio empirico (confronto_esposizione.csv)


def _row(dimension, baseline_spec, alternative_spec, lo, hi, utype, ref,
         baseline: float | None = None) -> dict:
    """baseline: VaR di RIFERIMENTO della singola dimensione (configurazione centrale
    della sua sensitivity). Se None si usa la baseline canonica nazionale (37,50 Mld EUR).
    relative_spread_pct e' sempre delta / baseline_di_riga * 100."""
    lo, hi = float(lo), float(hi)
    if baseline is None:
        baseline = BASELINE_VAR995_EUR
    min_v, max_v = round(min(lo, hi), 2), round(max(lo, hi), 2)
    delta = max_v - min_v  # esatto sui valori arrotondati: schema auto-consistente
    return {
        "dimension": dimension,
        "baseline_spec": baseline_spec,
        "alternative_spec": alternative_spec,
        "baseline_var995_eur": round(float(baseline), 2),
        "min_var995_eur": min_v,
        "max_var995_eur": max_v,
        "delta_var995_eur": round(delta, 2),
        "relative_spread_pct": round(delta / float(baseline) * 100.0, 2),
        "uncertainty_type": utype,
        "reference_csv": ref,
    }


def build_model_risk_decomposition(output_dir: Path | str = DEFAULT_OUT) -> pd.DataFrame:
    """Legge i CSV di sensitivity in output_national/ e compone la decomposizione."""
    out = Path(output_dir)
    coda = pd.read_csv(out / "sensitivity_coda_ep.csv")
    stress = pd.read_csv(out / "stress_test_compound.csv")
    copula = pd.read_csv(out / "sensitivity_copula_t_vs_gaussiana.csv")
    cv = pd.read_csv(out / "sensitivity_eterogeneita_cv.csv")
    confronto = pd.read_csv(out / "confronto_esposizione.csv", index_col=0)
    mc = pd.read_csv(out / "sensitivity_mc_convergence.csv")

    coda_lo = float(coda["pml_var995_eur"].min())
    coda_hi = float(coda["pml_var995_eur"].max())
    ssp585 = float(stress.loc[stress["scenario"].str.contains("SSP585"), "pml_var995_eur"].iloc[0])
    t_var = float(copula.loc[copula["copula"] == "t_copula_df5", "pml_var995_eur"].iloc[0])
    g_var = float(copula.loc[copula["copula"] == "gaussian", "pml_var995_eur"].iloc[0])
    cv_lo = float(cv["pml_var995_eur"].min())
    cv_hi = float(cv["pml_var995_eur"].max())
    proxy_var = float(confronto.loc["VaR99.5_EUR", "baseline_450k"])
    emp_var = float(confronto.loc["VaR99.5_EUR", "empirica_ISTAT_OMI_CATASTO"])
    # Banda numerica: valori REALI del benchmark 800 asset (20k-200k sims).
    # Non viene riproporzionata al nazionale: la convergenza del sintetico e'
    # evidenza di stabilita' del generatore, NON misura diretta dell'errore
    # campionario del portafoglio nazionale (7.516 comuni).
    mc_lo = float(mc["pml_var995_eur"].min())
    mc_hi = float(mc["pml_var995_eur"].max())
    mc_mean = float(mc["pml_var995_eur"].mean())

    rows = [
        _row("EP-tail extrapolation (T_r > 400)",
             "Fattore coda T_r > 400 = 1,0x L(Tr=400)",
             "Scala coda 0,5x -> 2,0x",
             coda_lo, coda_hi, "specification", "sensitivity_coda_ep.csv",
             baseline=float(coda.loc[coda["fattore_coda"] == 1.0, "pml_var995_eur"].iloc[0])),
        _row("Climate & compound",
             "Clima stazionario baseline (VaR 99,5% = 37,50 Mld EUR)",
             "SSP5-8.5 + compound (lambda=2,4, dSPI=-0,70)",
             BASELINE_VAR995_EUR, ssp585, "scenario", "stress_test_compound.csv"),
        _row("Copula tail dependence",
             "Copula Student-t_5 gerarchica (rho_macro=0,15, rho_bacino=0,75)",
             "Copula Gaussiana (lambda_U=0, CRN, 20k sims)",
             g_var, t_var, "dependence", "sensitivity_copula_t_vs_gaussiana.csv",
             baseline=t_var),
        _row("Intra-municipal heterogeneity CV",
             "Eterogeneita' intra-comunale CV = 0",
             "Log-normale CV in [0, 2] a esposizione totale costante (10k sims)",
             cv_lo, cv_hi, "exposure", "sensitivity_eterogeneita_cv.csv",
             baseline=float(cv.loc[cv["cv"] == cv["cv"].min(), "pml_var995_eur"].iloc[0])),
        _row("Macro exposure calibration",
             "Proxy uniforme 450k EUR/UL (2.247,4 Mld EUR)",
             "Empirico ISTAT ASIA + OMI + Catasto (2.248,3 Mld EUR)",
             proxy_var, emp_var, "exposure", "confronto_esposizione.csv"),
        _row("MC sampling variance (benchmark 800 asset, non nazionale)",
             "N = 100.000 simulazioni (benchmark)",
             "N in [20.000, 200.000] simulazioni, stesso seed (CRN)",
             mc_lo, mc_hi, "numerical", "sensitivity_mc_convergence.csv",
             baseline=mc_mean),
    ]
    return pd.DataFrame(rows, columns=COLUMNS)


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description="Genera model_risk_decomposition.csv")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    df = build_model_risk_decomposition(args.output_dir)
    path = args.output_dir / "model_risk_decomposition.csv"
    df.to_csv(path, index=False)
    print(f"scritto: {path} ({len(df)} dimensioni)")
    print(df[["dimension", "relative_spread_pct", "uncertainty_type"]].to_string(index=False))
    return path


if __name__ == "__main__":
    main()
