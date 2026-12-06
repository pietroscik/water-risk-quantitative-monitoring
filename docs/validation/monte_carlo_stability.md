# Fase 1 — Stabilità Monte Carlo del portafoglio nazionale

Protocollo: 10 seed indipendenti × {20.000, 50.000, 100.000} simulazioni sul
portafoglio reale (7.516 comuni, esposizione empirica). Output:
`output_national/validation_mc_stability.csv` (per seed) e
`validation_mc_stability_summary.csv` (per N). Rigenerazione:

```bash
python -m water_risk.validation_mc --n-sims 20000 50000 100000
```

## Cosa misura (e cosa no)

Con N = 100.000, la coda oltre il 99,5% contiene ≈ 500 osservazioni. Questo
protocollo misura la **variabilità numerica** (Monte Carlo) del VaR/TVaR tra
seed e al crescere di N, con intervallo di confidenza esatto (Clopper-Pearson)
sulla probabilità di coda. **Non** misura l'incertezza parametrica (stima di
ρ, ν) né quella di specificazione (scelta della copula): sono le Fasi 3 e 5.

## Risultati

*(tabella riempita dopo l'esecuzione — vedi CSV di output)*

| N | seed | VaR 99,5% medio (Mld €) | CV% tra seed | TVaR 99,5% medio (Mld €) | IC 95% coda 0,5% |
| --- | ---: | ---: | ---: | ---: | --- |
| 20.000 | 10 | — | — | — | — |
| 50.000 | 10 | — | — | — | — |
| 100.000 | 10 | — | — | — | — |

## Criteri di accettazione (misurati, non arbitrari)

- media, deviazione standard, min, max del VaR tra i 10 seed per ogni N;
- intervallo bootstrap/delle statistiche d'ordine per il quantile 99,5%;
- intervallo per il TVaR (media di coda: incertezza propria, non solo del VaR);
- stabilità al crescere di N (20k → 50k → 100k);
- errore standard della stima del quantile.

## Interpretazione

La convergenza MC non dimostra la calibrazione del modello: separa solo
l'errore numerico dall'incertezza parametrica e di specificazione.
