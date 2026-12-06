# v1.0.0 — Release stabile del framework (software + documentazione)

**Natura della release:** snapshot stabile del framework di ricerca quantitativa e della relativa
documentazione. **Non** è una certificazione scientifica, attuariale o regolamentare dei risultati:
le stime AAL/VaR/TVaR sono *model-implied* su assunzioni dichiarate e gli atti professionali riservati
ex L. 194/1942 sono esclusi (vedi nota deontologica nel working paper).

## Contenuti
- Pipeline completa: geospatial screening (ISPRA P1/P2/P3, WRI Aqueduct 4.0) → scoring non compensativo →
  curve JRC → AAL/EP → Monte Carlo 100k con copula Student-t gerarchica (CRN) → VaR/TVaR 99,5% model-implied →
  allocazione Euler per bacino → PPP 2/15 Mld € → stress test compound SSP → GLM Tweedie/Hurdle.
- Dati reali nazionali: 7.516 comuni (parquet + provenance SHA-256 in `data/national/DATA_PROVENANCE.json`).
- Run canonica `canonical_national_empirical_v1` con manifest (`output_national/RUN_MANIFEST.json`):
  AAL 2,429 Mld €, VaR 99,5% 37,50 Mld €, TVaR 50,86 Mld €; SSP5-8.5+compound 52,92 Mld €
  (+41,12% vs canonico; +48,1% vs baseline interna della run di stress a 30k sims).
- Model Risk & Parameter Provenance Matrix (`docs/model-risk-provenance.md`,
  `output_national/model_risk_decomposition.csv`, `parameter_provenance_matrix.csv`).
- 5 figure 300 DPI in `docs/figures/` (numerate 1–5 in ordine di apparizione nel paper).
- Working paper + build PDF XeLaTeX (`docs/build_pdf.sh`, cella Colab nel README).
- 77 test passed (+4 geo skip) su Python 3.10–3.12, CI GitHub Actions green.

## Riproduzione
```bash
pip install -e ".[test,figures]" && python -m pytest
python -m water_risk.figures && python -m water_risk.provenance && python -m water_risk.model_risk_decomposition
```
Notebook Colab: `notebooks/00_reproduce_paper.ipynb` (badge Open in Colab nel README).

## Known limitations
- Copula parametrizzata a priori (non stimata empiricamente); coda EP T_r>400 discretizzata
  (sensitivity VaR 31,8–51,0 Mld €).
- Parametri climatici = IPCC/Aqueduct-informed scenario parameterization (Livello 1 stilizzato, non GCM/RCM diretto).
- Convergenza Monte Carlo misurata sul benchmark sintetico 800 asset, non ancora sul portafoglio nazionale.
