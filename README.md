# water-risk-quantitative-monitoring

Quantitative water-risk monitoring: geospatial screening (WRI Aqueduct 4.0, ISPRA P1/P2/P3) + non-compensatory composite scoring + actuarial layer (JRC depth-damage, AAL, EP curves, Monte Carlo, Solvency II VaR 99.5%, Euler allocation, IPCC compound scenarios)

## Architettura

| Modulo | Contenuto |
| --- | --- |
| `water_risk/config.py` | Parametri di calibrazione (pesi, classi ISPRA, curve JRC, griglia AEP, copula) |
| `water_risk/scoring.py` | Score composito non compensativo `min(5, V·max(w_a·H_ISPRA + w_c·C_WRI, α·H_ISPRA))` |
| `water_risk/damage.py` | Curve depth-damage JRC Europa (Huizinga et al., 2017) |
| `water_risk/aal.py` | Perdite per scenario (Tr=35/150/400) e AAL via integrazione trapezoidale della curva EP |
| `water_risk/montecarlo.py` | Copula Student-t gerarchica (fattore macro + bacino + idiosincratico), VaR 99.0/99.5, TVaR, curva EP aggregata, analisi di sensibilita' (CRN) |
| `water_risk/euler.py` | Allocazione di Euler sul TVaR 99.5% (two-pass CRN) per asset e per bacino |
| `water_risk/scenarios.py` | Stress test climatici IPCC: compressione non stazionaria dei Tr + effetto compound siccita' -> alluvione (regime-switching su SPI) |
| `water_risk/data.py` | Generatore di portafoglio sintetico di esempio |
| `water_risk/cli.py` | Pipeline end-to-end con export CSV in `output/` |

## Installazione

```bash
pip install -e .          # core (numpy, pandas, scipy)
pip install -e .[geo]     # layer geospaziale opzionale (duckdb, geopandas, rasterio, pysheds)
pip install -e .[test]    # pytest
```

## Utilizzo

```bash
water-risk --output-dir output --n-assets 60 --n-sim 100000
# oppure
python -m water_risk.cli
```

Output in `output/`: score composito, AAL per asset, metriche Solvency II, curva EP aggregata, sensibilita' PML, allocazione Euler (asset e bacini), stress test climatico.

```python
from water_risk.data import generate_sample_portfolio
from water_risk.scoring import score_portfolio
from water_risk.aal import compute_portfolio_aal

portfolio = generate_sample_portfolio(n_assets=60)
scored = score_portfolio(portfolio)
gdf_aal = compute_portfolio_aal(portfolio)
```

## Test

```bash
python -m pytest
```

## Nota sullo spatial join

In produzione lo join spaziale ISPRA (P1/P2/P3, worst-case) e Aqueduct (HydroBASINS, score bws/drr/gtd) si esegue in DuckDB Spatial prima di alimentare questo pacchetto (vedi guida: armonizzazione CRS EPSG:32632/3035, `ST_MakeValid`, quote di area per asset poligonali, TWI da DTM via pysheds). Il layer `geo` opzionale fornisce le dipendenze necessarie.
