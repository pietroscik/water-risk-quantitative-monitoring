# water-risk-quantitative-monitoring

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pietroscik/water-risk-quantitative-monitoring/blob/main/notebooks/00_reproduce_paper.ipynb)

**Autore:** Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali · ricerca quantitativa e attuariale (geospazio, CatNat, Solvency II)

> **Filone di ricerca: water risk** — ponte tra il filone flood/DTM ([DTM-LIDAR](https://github.com/pietroscik/DTM-LIDAR)) e il filone CatNat spaziale ([cat-nat-analisi-spaziale](https://github.com/pietroscik/cat-nat-analisi-spaziale)). Vedi anche il [profilo pietroscik](https://github.com/pietroscik).

**Quantitative water-risk monitoring**: geospatial screening (WRI Aqueduct 4.0, ISPRA P1/P2/P3) + non-compensatory composite scoring + actuarial layer (JRC depth-damage, AAL, EP curves, Monte Carlo, Solvency II VaR 99.5%, Euler allocation, IPCC compound scenarios)

## Abstract

Questo repository implementa la guida operativa *"Guida all'identificazione dei water risk"* (vedi [`docs/guida-water-risk.md`](docs/guida-water-risk.md)) come pipeline riproducibile in Python. L'obiettivo è trasformare la pericolosità idrica da dato qualitativo (mappe ISPRA, score Aqueduct) in **perdita economica attesa (AAL)** e **capitale di rischio (PML VaR 99.5% Solvency II)**, con allocazione del capitale per asset e per bacino e stress test climatici non stazionari.

**Keywords**: water risk, flood risk, drought, WRI Aqueduct 4.0, ISPRA P1/P2/P3, HydroBASINS, DuckDB Spatial, TWI, JRC depth-damage, AAL, EP curve, Monte Carlo, Student-t copula, Solvency II VaR 99.5%, Euler allocation, IPCC SSP2-4.5 / SSP5-8.5, compound risk, CatNat, Python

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

Curve JRC → perdita GUL per scenario → **AAL** come area sotto la curva EP (regola dei trapezi) → **Monte Carlo** con copula Student-t gerarchica (fattore macro + bacino + idiosincratico, df=5) → **PML VaR 99.5%** (Solvency II) e TVaR → **allocazione Euler** $C_i = \mathbb{E}[X_i \mid S \ge VaR_{99.5}(S)]$ → scenari **compound** (compressione non stazionaria $AEP_{proj}=\min(1,\lambda/T_r)$ + moltiplicatore di tirante da suolo siccitoso $d_{eff}=d_{base}[1+\beta\max(0,-SPI-\tau)]$).

## 5. Installazione e utilizzo

```bash
pip install -e .          # core (numpy, pandas, scipy)
pip install -e .[geo]     # layer geospaziale opzionale (duckdb, geopandas, rasterio, pysheds)
python -m pytest          # 24 test
water-risk --output-dir output --n-assets 60 --n-sim 100000
```

## 6. CI

Workflow `.github/workflows/pytest.yml`: pytest su Python 3.10–3.12 + smoke test CLI su ogni push/PR verso `main`.

## 7. Notebook

- [`notebooks/00_reproduce_paper.ipynb`](notebooks/00_reproduce_paper.ipynb) — riproduce il paper end-to-end (badge Open in Colab sopra)
- [`notebooks/01_exposure_sensitivity.ipynb`](notebooks/01_exposure_sensitivity.ipynb) — **sensitivity sull'esposizione**: valore unitario medio (450.000 €/unità locale) + eterogeneità log-normale (CV 0–2, ISTAT ATECO/AIDA, `cat-nat-analisi-spaziale`) a parità di esposizione totale; soglie PPP auto-calibrate. Logica in `water_risk/exposure_sensitivity.py`
- [`notebooks/02_copula_model_comparison.ipynb`](notebooks/02_copula_model_comparison.ipynb) — **model risk di coda**: copula t (ν=5) vs Gaussiana con CRN rigoroso; la gaussiana sottostima il VaR 99.5% (λ_U=0). Logica in `water_risk/montecarlo.compare_copulas`
- [`notebooks/03_empirical_exposure_calibration.ipynb`](notebooks/03_empirical_exposure_calibration.ipynb) — **calibrazione empirica dell'esposizione**: proxy 450k €/UL vs ISTAT ASIA + Conti Nazionali + OMI + Catasto D (ATECO, differenziazione comunale) + coda intra-classe via `heterogeneity_sensitivity`. Logica in `water_risk/exposure_calibration.py`, coefficienti in `config.yaml` (`exposure_calibration`)

## 8. Documentazione scientifica

- [`docs/working_paper.md`](docs/working_paper.md) — working paper completo (*Beyond Static Flood Maps...*) con i **risultati empirici nazionali reali** (7.516 comuni, 44 bacini HydroBASINS, 2.247,4 B€ esposti; AAL 2,40 B€, VaR 99.5% 37,52 B€, TVaR 51,26 B€, +45,9% VaR in SSP5-8.5+compound, PPP con backstop al 54,7% della coda) e architettura a 3 livelli (baseline ufficiale / proiezioni CMIP6 esterne / layer dinamico proprietario)
- [`docs/executive-summary.md`](docs/executive-summary.md) — executive summary di 2 pagine per C-level, Risk Manager e Attuari
- [`docs/guida-water-risk.md`](docs/guida-water-risk.md) — nota di reference della guida sorgente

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
