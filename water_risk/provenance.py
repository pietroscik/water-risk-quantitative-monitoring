"""Model Risk & Parameter Provenance Matrix.

Collega ogni parametro del modello a: fonte -> natura epistemica
(osservato / stimato / calibrato / assunto / scenario imposto) ->
metodo di stima -> sensitivity di riferimento -> impatto su AAL/VaR/TVaR.

Uso: python -m water_risk.provenance
  -> output_national/parameter_provenance_matrix.csv
  -> docs/model-risk-provenance.md
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = REPO_ROOT / "config.yaml"
DEFAULT_CSV = REPO_ROOT / "output_national" / "parameter_provenance_matrix.csv"
DEFAULT_MD = REPO_ROOT / "docs" / "model-risk-provenance.md"

COLUMNS = [
    "parametro",
    "valore",
    "modulo",
    "fonte",
    "natura_epistemica",
    "metodo_di_stima",
    "sensitivity_di_riferimento",
    "impatto_principale",
]


def build_provenance_matrix(config_path: Path = DEFAULT_CONFIG) -> pd.DataFrame:
    """Costruisce la matrice di provenance leggendo i valori efectivos da config.yaml."""
    cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    sc = cfg["scoring"]
    isp = cfg["ispra"]
    mc = cfg["monte_carlo"]
    clim = cfg["climate_scenarios"]
    expo = cfg["exposure_calibration"]

    rows = [
        ("w_acuto / w_cronico", f"{sc['w_acuto']} / {sc['w_cronico']}", "scoring.py",
         "assunto di modello (guida)", "assunto",
         "non stimato; peso di giudizio esperto",
         "griglia sensitivity in config (monte_carlo.sensitivity)",
         "score composito -> AAL/VaR proporzionali"),
        ("floor_alpha", sc["floor_alpha"], "scoring.py",
         "assunto di modello (non-compensativita')", "assunto",
         "vincolo di progetto, non stima",
         "variato in sensitivity dello scoring",
         "limite inferiore del termine acuto nello score"),
        ("ISPRA h_scores P3/P2/P1", str(isp["h_scores"]), "config.py / scoring.py",
         "ISPRA IdroGEO (D.Lgs. 49/2010), dato pubblico ufficiale", "derived / assumed mapping su dato ufficiale",
         "mapping classe->score definito dall'autore sul dato ufficiale ISPRA",
         "mapping P1/P2/P3 fisso per normativa",
         "hazard acuto -> perte per scenario -> AAL/VaR"),
        ("return_periods P3/P2/P1", str(isp["return_periods"]), "config.py",
         "ISPRA (Tr caratteristici delle fasce)", "osservato (pubblico) come fonte; proxy di rappresentazione nella nostra EP",
         "Tr ufficiali di fascia usati come proxy (non misure puntuali per comune)",
         "tr_innesco/tr_coda in sensitivity coda EP",
         "forma della curva EP -> coda VaR 99,5%"),
        ("tr_coda (coda EP T>400)", isp["tr_coda"], "config.py / aal.py",
         "assunto di modello", "assunto",
         "L(Tr=1000) = L(Tr=400): discretizzazione di coda",
         "output_national/sensitivity_coda_ep.csv (fattore 0,5-2,0)",
         "VaR/TVaR 99,5% (la coda vive in T>400)"),
        ("curve depth-damage JRC", "Huizinga et al. 2017", "damage.py / config.py",
         "JRC Technical Report (pubblico)", "calibrato (letteratura)",
         "curve pubblicate, non ristimate su dati italiani",
         "moltiplicatori di vulnerabilita' settoriale (ATECO)",
         "severita' per tirante -> AAL/VaR"),
        ("depth_matrix_m", str(cfg["actuarial"]["depth_matrix_m"]), "config.py / damage.py",
         "assunto di scenario (tiranti proxy per classe ISPRA)", "assunto",
         "matrice proxy, non output di modello idraulico",
         "moltiplicatore compound beta in scenari climatici",
         "perdita per scenario -> EP -> AAL/VaR"),
        ("n_sim / seed", f"{mc['n_sim']} / {mc['seed']}", "montecarlo.py",
         "scelta computazionale del modello", "assunto",
         "CRN con seed fisso per confrontabilita'",
         "output_national/sensitivity_mc_convergence.csv (20k-200k)",
         "precisione di VaR/TVaR (500 oss. in coda a 100k)"),
        ("rho_macro / rho_basin", f"{mc['rho_macro']} / {mc['rho_basin']}", "montecarlo.py",
         "assunto di modello (dipendenza spaziale)", "assunto (NON stimato empiricamente)",
         "coefficienti specificati a priori, non stimati da dati osservati",
         "griglie rho_basin [0.40..0.85], df_t [3..30] in config",
         "correlazione -> beneficio di diversificazione -> VaR/TVaR"),
        ("df_t (Student-t)", mc["df_t"], "montecarlo.py",
         "assunto di modello (code pesanti)", "assunto",
         "nu=5 scelto a priori; confronto CRN vs Gaussiana (nu->inf)",
         "output_national/sensitivity_copula_t_vs_gaussiana.csv",
         "spessore coda -> VaR/TVaR 99,5% (model risk)"),
        ("lambda_freq scenari", "1.60 (SSP2-4.5) / 2.40 (SSP5-8.5)", "scenarios.py",
         "IPCC/Aqueduct-informed scenario parameterization (Livello 1: scenario parametrico stilizzato informato da IPCC AR6 e WRI Aqueduct 4.0, NON estratto da output GCM/RCM; Livello 2 futuro: ingestione diretta CMIP6/EURO-CORDEX con downscaling e bias correction)",
         "scenario imposto (parametrizzazione stilizzata)",
         "fattore di compressione dei Tr, non osservato",
         "output_national/stress_test_compound.csv",
         "frequenza eventi estremi -> VaR/TVaR"),
        ("spi_shift scenari", "-0.35 / -0.70", "scenarios.py",
         "IPCC/Aqueduct-informed scenario parameterization (Livello 1, come sopra; non da GCM/RCM)",
         "scenario imposto (parametrizzazione stilizzata)",
         "shift dell'indice SPI, non osservato",
         "soglie tau_spi in sensitivity compound",
         "severita' compound -> AAL/VaR"),
        ("tau_spi / beta_suolo", f"{clim['tau_spi']} / {clim['default_soil_beta']}", "scenarios.py",
         "assunto di modello (default 0.25; letteratura idrologica come guida, non stima)", "assunto",

         "beta=0.25 default (0.15 sabbie, 0.35 argille/urbano); tau=1.50 soglia",
         "griglia beta/tau in sensitivity compound",
         "moltiplicatore d_eff -> severita' -> VaR"),
        ("soglie PPP 2/15 Mld EUR", "2.0 / 15.0", "ppp.py",
         "assunto di policy (schema CatNat macroeconomico)", "assunto",
         "fissate in EUR assoluti, non stimate",
         "auto_ppp_thresholds su benchmark; fig2 pannello (b)",
         "ripartizione VaR tra imprese/mercato/Stato"),
        ("valore 450k EUR/UL (fallback)", expo["fallback_value_per_unit_eur"], "exposure_calibration.py",
         "assunto di proxy economica", "assunto",
         "valore medio uniforme per unita' locale, non distribuzione",
         "griglia 250k-650k in exposure_sensitivity; CV 0-2 in eterogeneita'",
         "esposizione totale -> AAL/VaR (dominante, quasi lineare)"),
        ("ATECO capital stock / vulnerability", "config.yaml exposure_calibration", "exposure_calibration.py",
         "ISTAT Conti Nazionali + ASIA 2024 (pubblici), rielaborati", "stimato da dato pubblico",
         "stock di capitale per UL per macro-branca; moltiplicatori JRC",
         "confronto proxy vs empirica in confronto_esposizione.csv",
         "eterogeneita' esposizione -> coda VaR (+2,5%)"),
        ("OMI EUR/m2", "QI 2026/1 Agenzia delle Entrate", "exposure_calibration.py",
         "dato pubblico ufficiale (OMI)", "osservato (pubblico)",
         "variabile estratta: EUR/m2 medio per comune e tipologia (QI 2026/1); fallback provinciale poi nazionale",
         "rapporto OMI_comune / OMI_Italia modula componente fabbricati",
         "componente fabbricati dell'esposizione"),
        ("GLM var_power", 1.55, "glm_pricing.py",
         "scelta parametrica del modello", "assunto",
         "var_power in (1,2) famiglia Tweedie compound Poisson-Gamma; 1.55 valore scelto, non standard automatico",
         "confronto Hurdle Logit/Gamma in glm_diagnostiche.csv",
         "premio puro -> relativita' tariffarie"),
    ]
    df = pd.DataFrame(rows, columns=COLUMNS)
    return df


def render_markdown(df: pd.DataFrame) -> str:
    lines = [
        "# Model Risk & Parameter Provenance Matrix",
        "",
        "Ogni parametro del modello collegato a **fonte → natura epistemica → metodo di stima → sensitivity → impatto**.",
        "Natura epistemica: `osservato (pubblico)` = dato ufficiale terzo; `stimato da dato pubblico` = rielaborazione di dati ufficiali;",
        "`calibrato (letteratura)` = parametri pubblicati da enti terzi; `assunto` = scelta di modellazione non stimata;",
        "`scenario imposto` = input esogeno CMIP6/IPCC usato come stress, non come dato osservato.",
        "",
        "| Parametro | Valore | Modulo | Fonte | Natura epistemica | Metodo di stima | Sensitivity | Impatto |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for _, r in df.iterrows():
        cells = [str(r[c]).replace("|", "\\|").replace("\n", " ") for c in COLUMNS]
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        "Sensitivity quantitative committate: `output_national/sensitivity_coda_ep.csv` (coda EP),",
        "`output_national/sensitivity_mc_convergence.csv` (convergenza MC),",
        "`output_national/sensitivity_copula_t_vs_gaussiana.csv` (model risk copula),",
        "`output_national/sensitivity_eterogeneita_cv.csv` (eterogeneita' esposizione),",
        "`output_national/stress_test_compound.csv` (scenari climatici), tornado in `docs/figures/fig3_tornado_sensitivity.png`.",
        "",
        "Rigenerazione: `python -m water_risk.provenance`.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> tuple[Path, Path]:
    parser = argparse.ArgumentParser(description="Genera la matrice di provenance dei parametri")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--md", type=Path, default=DEFAULT_MD)
    args = parser.parse_args(argv)

    df = build_provenance_matrix(args.config)
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    args.md.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.csv, index=False)
    args.md.write_text(render_markdown(df), encoding="utf-8")
    print(f"scritto: {args.csv} ({len(df)} parametri)")
    print(f"scritto: {args.md}")
    return args.csv, args.md


if __name__ == "__main__":
    main()
