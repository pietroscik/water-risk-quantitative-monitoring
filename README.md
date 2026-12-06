# water-risk-quantitative-monitoring

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pietroscik/water-risk-quantitative-monitoring/blob/main/notebooks/00_reproduce_paper.ipynb)
[![pytest](https://img.shields.io/badge/pytest-97%20passed-brightgreen)](#6-ci)
[![Python](https://img.shields.io/badge/python-3.10%20%E2%80%93%203.12-blue)](pyproject.toml)
[![Municipalities](https://img.shields.io/badge/dati%20reali-7.516%20comuni%20italiani-blueviolet)](data/national/italy_municipal_water_risk.parquet)
[![VaR 99.5%](https://img.shields.io/badge/VaR%2099.5%25%20model--implied%20(rif.%20Solvency%20II)-orange)](#kpi-nazionali-dati-reali)
[![GLM](https://img.shields.io/badge/pricing-GLM%20Tweedie%2FGamma%20(hurdle)-teal)](#kpi-nazionali-dati-reali)
[![Provenance](https://img.shields.io/badge/provenance-SHA--256%20verificata-lightgrey)](data/national/DATA_PROVENANCE.json)

**Autore:** Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali · ricerca quantitativa e attuariale (geospazio, CatNat, Solvency II)

> **Filone di ricerca: water risk** — ponte tra il filone flood/DTM ([DTM-LIDAR](https://github.com/pietroscik/DTM-LIDAR)) e il filone CatNat spaziale ([cat-nat-analisi-spaziale](https://github.com/pietroscik/cat-nat-analisi-spaziale)). Vedi anche il [profilo pietroscik](https://github.com/pietroscik).

**Quantitative water-risk monitoring**: geospatial screening (WRI Aqueduct 4.0, ISPRA P1/P2/P3) + non-compensatory composite scoring + actuarial layer (JRC depth-damage, AAL, EP curves, Monte Carlo, model-implied VaR 99.5% at the Solvency II reference confidence level, Euler allocation on TVaR, IPCC compound scenarios)

## Abstract

Questo repository implementa la guida operativa *"Guida all'identificazione dei water risk"* (vedi [`docs/guida-water-risk.md`](docs/guida-water-risk.md)) come pipeline riproducibile in Python. L'obiettivo è trasformare la pericolosità idrica da dato qualitativo (mappe ISPRA, score Aqueduct) in **perdita economica attesa model-implied (AAL)** e **capitale di rischio (PML VaR 99,5% model-implied, livello di confidenza di riferimento Solvency II — non lo SCR regolamentare)**, con allocazione del capitale per asset e per bacino e stress test climatici non stazionari.

**Keywords**: water risk, flood risk, drought, WRI Aqueduct 4.0, ISPRA P1/P2/P3, HydroBASINS, DuckDB Spatial, TWI, JRC depth-damage, AAL, EP curve, Monte Carlo, Student-t copula, model-implied VaR 99.5% (Solvency II reference level), Euler allocation on TVaR, IPCC SSP2-4.5 / SSP5-8.5, compound risk, CatNat, Python

## KPI nazionali (dati reali)

Risultati su **7.516 comuni italiani** (44 bacini HydroBASINS, dati ISPRA/ISTAT/WRI + calibrazione empirica ISTAT ASIA 2024 + OMI 2026/1 + Catasto 2025), 100.000 simulazioni Monte Carlo `seed=42`, copula t₅ gerarchica. CSV definitivi in [`output_national/`](output_national/), figure in [`docs/figures/`](docs/figures/).

| KPI | Valore | Note |
| --- | ---:| --- |
| Esposizione stimata su base empirica (ISTAT+OMI+Catasto) | **2.248,3 Mld €** | vs 2.247,4 Mld € proxy 450k €/UL |
| AAL nazionale (analitica / MC) | **2,429 Mld €** | MC 100k sims |
| VaR 99,5% model-implied (rif. Solvency II, $T_r$=200) | **37,50 Mld €** | TVaR 99,5% = 50,86 Mld €; non è lo SCR regolamentare |
| Copula Gaussiana (CRN) — model risk | **−45% sul VaR 99,5%** | 20,27 Mld € a 20k sims |
| Gini GLM (Lorenz premio puro) / $D^2$ | **0,690** / 0,584 | Tweedie var_power=1.55 |
| Backstop Stato PPP (soglie 2/15 Mld €) | **54,67% del VaR 99,5%** | 20,50 Mld € su 37,50 |
| SSP5-8.5 + compound | **+41% VaR 99,5%** | 52,92 Mld € (stress 30k sims) |

### Architettura a doppio motore

```mermaid
flowchart LR
    A["Dati pubblici ufficiali<br/>ISTAT × ISPRA IdroGEO × WRI Aqueduct 4.0<br/>+ calibrazione empirica<br/>ASIA 2024 / OMI 2026-1 / Catasto 2025"] --> B["Scoring non compensativo<br/>+ curve danno JRC"]
    B --> C["AAL analitica<br/>(curva EP per comune)"]
    C --> RamoA["Ramo A — Tariffazione<br/>GLM Tweedie + Hurdle<br/>relatività exp(β), Gini, D²"]
    C --> RamoB["Ramo B — Tail risk<br/>Copula t₅ gerarchica (100k MC, CRN)<br/>VaR/TVaR 99,5% → Euler per bacino<br/>→ PPP 2/15 Mld € → stress SSP"]
    RamoA --> WP["Working paper<br/>docs/working_paper.md"]
    RamoB --> WP
```

### Tavole grafiche (300 DPI, in `docs/figures/`)

| Figura | Contenuto |
| --- | --- |
| [`fig5_glm_relativities_lorenz.png`](docs/figures/fig5_glm_relativities_lorenz.png) | Forest plot relatività GLM + curva di Lorenz (Gini 0,690) |
| [`fig1_ep_ppp_layering.png`](docs/figures/fig1_ep_ppp_layering.png) | Curve EP $T_r$=10–500 + risk layering PPP sul VaR 99,5% |
| [`fig2_basin_euler_concentration.png`](docs/figures/fig2_basin_euler_concentration.png) | Top-12 bacini Euler TVaR + scatter TCI |
| [`fig3_tornado_sensitivity.png`](docs/figures/fig3_tornado_sensitivity.png) | Tornado sensitività del VaR 99,5% |
| [`fig4_model_risk_decomposition.png`](docs/figures/fig4_model_risk_decomposition.png) | Model risk decomposition: intervalli VaR 99,5% per dimensione (specification/scenario/dependence/exposure/numerical) — `model_risk_decomposition.csv` |

![Fig. 1 — Curve EP e risk layering PPP](docs/figures/fig1_ep_ppp_layering.png)
![Fig. 2 — Concentrazione di coda per bacino (Euler/TCI)](docs/figures/fig2_basin_euler_concentration.png)
![Fig. 3 — Tornado sensitività VaR 99,5%](docs/figures/fig3_tornado_sensitivity.png)
![Fig. 4 — Model risk decomposition del VaR 99,5%](docs/figures/fig4_model_risk_decomposition.png)
![Fig. 5 — Relatività GLM e curva di Lorenz](docs/figures/fig5_glm_relativities_lorenz.png)

Rigenerazione: `python -m water_risk.figures` (legge `output_national/` + Parquet nazionale).

## 1. Tassonomia del water risk

| Categoria | Fattori principali | Impatti |
| --- | --- | --- |
| **Fisico – Quantità** | Stress idrico cronico (BWS), esaurimento falde, siccità, alluvioni fluviali/costiere | Fermo impianti, danni ad asset, razionamento |
| **Fisico – Qualità** | Inquinamento, eutrofizzazione, intrusione salina, temperatura dei corpi idrici | Costi di trattamento, corrosione, raffreddamento industriale |
| **Normativo e reputazionale** | Limiti alle concessioni, tariffe, sanzioni sugli scarichi, conflitti locali | Costi di compliance, licenza sociale, contenziosi ESG |

## 2. Fonti dati

- **WRI Aqueduct 4.0** (HydroBASINS Pfafstetter 6): `bws_score`, `drr_score`, `gtd_score`, `rfr/cfr_score` — rischio cronico a scala di bacino
- **ISPRA** (D.Lgs. 49/2010): mosaicatura nazionale pericolosità idraulica **P1/P2/P3** — rischio acuto ad alta risoluzione
- **WWF Water Risk Filter**, **Autorità di Bacino Distrettuali** (raster dei tiranti PAI), **IPCC SSP2-4.5 / SSP5-8.5** (proiezioni 2030/2050)
- **Curve di danno JRC Europa** (Huizinga et al., 2017)

## 3. Metodologia in 4 fasi

1. **Mappatura per bacino** (watershed approach): asset associati al bacino idrografico, non al confine amministrativo
2. **Screening geospaziale multi-hazard**: spatial join ISPRA (acuto) + Aqueduct (cronico); no doppia conta tra `rfr_score` e P1/P2/P3
3. **Vulnerabilità e dipendenza operativa**: fabbisogno idrico per unità di output, tempo di resistenza
4. **Scenari climatici**: proiezioni IPCC per precipitazioni estreme e disponibilità idrica futura

## 4. Pipeline

| Modulo | Contenuto |
| --- | --- |
| `water_risk/config.py` | Parametri di calibrazione (pesi, classi ISPRA, curve JRC, griglia AEP, copula) |
| `water_risk/scoring.py` | Score composito non compensativo (sotto) |
| `water_risk/damage.py` | Curve depth-damage JRC |
| `water_risk/aal.py` | Perdite per scenario Tr=35/150/400 e AAL via curva EP |
| `water_risk/montecarlo.py` | Copula Student-t gerarchica, VaR 99.0/99.5, TVaR, curva EP aggregata, sensitivity (CRN) |
| `water_risk/euler.py` | Allocazione Euler sul TVaR 99.5% per asset e bacino |
| `water_risk/scenarios.py` | Stress test IPCC: compressione dei Tr + effetto compound siccità→alluvione (SPI) |
| `water_risk/cli.py` | Pipeline end-to-end con export CSV in `output/` |

### 4.1 Scoring composito non compensativo

$$R_{tot} = \min\left(5,\; V_{asset} \cdot \max\left(w_a H_{ISPRA} + w_c C_{WRI},\; \alpha H_{ISPRA}\right)\right)$$

con $w_a=0.55$, $w_c=0.45$, $\alpha=0.80$ (floor sul rischio acuto), $V_{asset}\in[0.5,1.5]$, mapping ISPRA: P3→5.0, P2→3.5, P1→1.5. Il fattore pluviale TWI da DTM pesa `0.80 × h_pluvial` nel termine acuto.

### 4.2 Strato attuariale

Curve JRC → perdita GUL per scenario → **AAL** come area sotto la curva EP (regola dei trapezi) → **Monte Carlo** con copula Student-t gerarchica (fattore macro + bacino + idiosincratico, df=5) → **PML VaR 99,5% model-implied** (livello di confidenza di riferimento Solvency II) e TVaR → **allocazione Euler sul TVaR** $C_i = \mathbb{E}[X_i \mid S \ge VaR_{99.5}(S)]$ → scenari **compound** (compressione non stazionaria $AEP_{proj}=\min(1,\lambda/T_r)$ + moltiplicatore di tirante da suolo siccitoso $d_{eff}=d_{base}[1+\beta\max(0,-SPI-\tau)]$).

## 5. Installazione e utilizzo

```bash
pip install -e .          # core (numpy, pandas, scipy, statsmodels)
pip install -e .[geo]     # layer geospaziale opzionale (duckdb, geopandas, rasterio, pysheds)
pip install -e .[figures] # tavole grafiche (matplotlib) — python -m water_risk.figures
python -m pytest          # 97 test (4 test geo saltati senza extra [geo]; 101 nel job CI geo)
water-risk --output-dir output --n-assets 60 --n-sim 100000
```

**Verifica della provenance (chiusa nei percorsi coperti dai test):** il sistema registra identità del codice, configurazione, dataset, hash acquisiti prima e dopo l'elaborazione e risultati per singola esecuzione (`output_national/runs/`). La suite comprende test positivi e negativi ed è eseguita in CI. Questa evidenza attesta la correttezza dei controlli implementati nei percorsi verificati, **ma non è certificazione universale del processo né validazione statistica del modello** (livelli distinti: software verificato / numerica verificata / modello calibrato / modello validato).

## 6. CI

Workflow `.github/workflows/pytest.yml`: pytest su Python 3.10–3.12 + smoke test CLI su ogni push/PR verso `main`.

## 7. Notebook

- [`notebooks/00_reproduce_paper.ipynb`](notebooks/00_reproduce_paper.ipynb) — riproduce il paper end-to-end (badge Open in Colab sopra)
- [`notebooks/01_exposure_sensitivity.ipynb`](notebooks/01_exposure_sensitivity.ipynb) — **sensitivity sull'esposizione**: valore unitario medio (450.000 €/unità locale) + eterogeneità log-normale (CV 0–2, ISTAT ATECO/AIDA, `cat-nat-analisi-spaziale`) a parità di esposizione totale; soglie PPP auto-calibrate. Logica in `water_risk/exposure_sensitivity.py`
- [`notebooks/02_copula_model_comparison.ipynb`](notebooks/02_copula_model_comparison.ipynb) — **model risk di coda**: copula t (ν=5) vs Gaussiana con CRN rigoroso; la gaussiana sottostima il VaR 99.5% (λ_U=0). Logica in `water_risk/montecarlo.compare_copulas`
- [`notebooks/03_empirical_exposure_calibration.ipynb`](notebooks/03_empirical_exposure_calibration.ipynb) — **calibrazione empirica dell'esposizione**: proxy 450k €/UL vs ISTAT ASIA + Conti Nazionali + OMI + Catasto D (ATECO, differenziazione comunale) + coda intra-classe via `heterogeneity_sensitivity`. Logica in `water_risk/exposure_calibration.py`, coefficienti in `config.yaml` (`exposure_calibration`)

## 8. Documentazione scientifica

- [`docs/working_paper.md`](docs/working_paper.md) — working paper completo (*Beyond Static Flood Maps...*) con i **risultati empirici nazionali reali** (7.516 comuni, 44 bacini HydroBASINS, 2.248,3 B€ esposti (empirico); KPI canonici run `canonical_national_empirical_v1` (`output_national/RUN_MANIFEST.json`): AAL 2,429 B€, VaR 99,5% 37,50 B€, TVaR 50,86 B€, +41,12% VaR in SSP5-8.5+compound vs VaR canonico (+48,1% vs baseline interna della run di stress a 30k sims), PPP con backstop al 54,7% della coda) e architettura a 3 livelli (baseline ufficiale / proiezioni CMIP6 esterne / layer dinamico proprietario)
- [`docs/executive-summary.md`](docs/executive-summary.md) — executive summary di 2 pagine per C-level, Risk Manager e Attuari
- [`docs/guida-water-risk.md`](docs/guida-water-risk.md) — nota di reference della guida sorgente
- [`docs/model-risk-provenance.md`](docs/model-risk-provenance.md) — **Model Risk & Parameter Provenance Matrix**: ogni parametro collegato a fonte → natura epistemica (osservato/stimato/calibrato/assunto/scenario imposto) → metodo → sensitivity → impatto; CSV in `output_national/parameter_provenance_matrix.csv`

### Compilazione PDF del working paper (XeLaTeX)

```bash
pip install pypandoc-binary          # genera docs/working_paper.tex da docs/working_paper.md
bash docs/build_pdf.sh                # richiede TeX Live + xelatex -> docs/working_paper.pdf
```

Su Colab (dove è installato TeX Live):

```python
import os, shutil, subprocess
os.chdir("/content/water-risk-quantitative-monitoring")
# clone effimero di Colab: fetch + reset hard su origin/main (ignora modifiche locali)
subprocess.run(["git", "fetch", "-q", "origin"], check=True)
subprocess.run(["git", "reset", "-q", "--hard", "origin/main"], check=True)
# se manca xelatex, installa il pacchetto TeX minimo
if shutil.which("xelatex") is None:
    subprocess.run(["apt-get", "update", "-qq"], check=True)
    subprocess.run(["apt-get", "install", "-y", "-qq",
                    "texlive-xetex", "texlive-latex-recommended", "texlive-latex-extra",
                    "texlive-fonts-recommended", "texlive-lang-italian", "lmodern"], check=True)
subprocess.run(["pip", "install", "-q", "pypandoc-binary"], check=True)
r = subprocess.run(["bash", "docs/build_pdf.sh"])           # -> docs/working_paper.pdf
if r.returncode != 0:   # diagnostica: stampa il tail del log LaTeX
    log = "/content/water-risk-quantitative-monitoring/docs/build/working_paper.log"
    if os.path.exists(log):
        print(open(log).read()[-3000:])
    raise SystemExit("build PDF fallita: vedi log sopra")
```

## 8. Dati reali: distretti pilota (caso studio del paper)

Il paper gira su **dati pubblici, open e verificabili** oltre che sul benchmark sintetico:

| Componente | Fonte reale | Licenza |
| --- | --- | --- |
| Pericolosità P1/P2/P3 | ISPRA IdroGEO (D.Lgs. 49/2010, WFS) | CC-BY 4.0 |
| Stress cronico + scenari IPCC | WRI Aqueduct 4.0 (HydroBASINS liv. 6) | CC-BY 4.0 |
| Allagamenti osservati (SAR) | Copernicus EMS Rapid Mapping (es. **EMSR664**, Emilia-Romagna 2023) | Copernicus open |
| Asset reali | OpenStreetMap via Overpass (building=industrial/warehouse/commercial) + proxy valore ISTAT €/m² | ODbL |
| TWI pluviale | TINITALY 10 m (INGV) / Copernicus DEM GLO-30 | CC-BY 4.0 |

**Distretti pilota** (`water_risk/pilots.py`): `emilia_romagna` (primario, EMSR664) e `campania` (confronto Volturno/Sarno).

```bash
# 1) download fonti reali sul pilota + provenance (richiede rete; non in CI)
python -m water_risk.fetch_real_data emilia_romagna data/pilot
#    -> data/pilot/pilot_assets.parquet + DATA_PROVENANCE.json (URL, licenza, SHA-256)

# 2) pipeline attuariale completa sui dati reali
water-risk --real-pilot data/pilot/pilot_assets.parquet --output-dir output_pilot --n-sim 100000
```

I file grezzi restano fuori da GitHub (`.gitignore`: `data/pilot/`); la riproducibilità è garantita da `DATA_PROVENANCE.json` con checksum SHA-256.

## 9. Livello 1 Nazionale: tutti i comuni italiani (dati statici ufficiali)

Per girare il motore su **tutta l'Italia reale** (~7.900 comuni) senza API live fragili, carica 3 file statici ufficiali e lancia l'ETL nazionale:

| File | Fonte ufficiale | Licenza |
| --- | --- | --- |
| CSV indicatori comunali mosaicatura idraulica (PRO_COM_T, imprese/superficie in P1/P2/P3) | [ISPRA IdroGEO](https://idrogeo.isprambiente.it/) | CC-BY 4.0 |
| GPKG limiti amministrativi comunali (PRO_COM_T, geometria) | [ISTAT Limiti Comunali](https://www.istat.it/it/archivio/222527) | CC-BY 4.0 |
| GPKG HydroBASINS liv. 6 (pfaf_id, bws/drr/gtd_score) | [WRI Aqueduct 4.0](https://www.wri.org/aqueduct) | CC-BY 4.0 |

```python
from water_risk.national_etl import build_national_dataset
df = build_national_dataset("ispra_comuni.csv", "comuni.gpkg", "aqueduct_40_italia.gpkg",
                            "data/national/italy_municipal_water_risk.parquet")
# -> scrive anche data/national/DATA_PROVENANCE.json con SHA-256 dei 3 input
```

```bash
water-risk --national-real data/national/italy_municipal_water_risk.parquet --output-dir output_national --n-sim 100000
```

`national_etl.py` normalizza `PRO_COM_T` a 6 cifre, fa join ISTAT×ISPRA su codice comunale e spatial join centroide×Aqueduct su `pfaf_id`, calcola le quote nette P3/P2/P1 mutualmente esclusive e ancora `asset_value_eur` al tessuto produttivo reale (`n_imprese × 450.000 €`, parametro esplicito). Il motore attuariale (AAL, Monte Carlo, Euler, stress test, PPP) resta identico.

## 10. Perimetro e filoni collegati

- **Scope**: Italia-first (layer ISPRA), estendibile a Europa/Mediterraneo via HydroBASINS/Aqueduct
- **Filoni collegati**: [DTM-LIDAR](https://github.com/pietroscik/DTM-LIDAR) (rischio acuto/flood da DTM), [cat-nat-analisi-spaziale](https://github.com/pietroscik/cat-nat-analisi-spaziale) (CatNat L. 78/2025, SDM/ML), [campi-flegrei-quantitative-monitoring](https://github.com/pietroscik/campi-flegrei-quantitative-monitoring) (hazard sismico/vulcanico)
- In produzione lo spatial join ISPRA/Aqueduct si esegue in DuckDB Spatial (EPSG:32632/3035, `ST_MakeValid`, quote di area per poligoni, TWI da DTM via pysheds) a monte di questo pacchetto
