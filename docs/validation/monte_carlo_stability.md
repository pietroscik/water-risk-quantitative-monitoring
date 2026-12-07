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

| N | seed | VaR 99,5% medio (Mld €) | std (Mld €) | range (Mld €) | CV% tra seed | TVaR 99,5% medio (Mld €) | IC 95% coda 0,5% |
| --- | ---: | ---: | ---: | --- | ---: | ---: | --- |
| 20.000 | 10 | 36,70 | 1,27 | 35,30–39,31 | 3,45% | 51,20 | 0,405%–0,600% |
| 50.000 | 10 | 37,01 | 0,76 | 35,61–37,97 | 2,05% | 50,65 | 0,440%–0,562% |
| 100.000 | 10 | 37,10 | 0,75 | 36,02–38,08 | 2,03% | 50,53 | 0,457%–0,544% |

## Criteri di accettazione (misurati, non arbitrari)

- media, deviazione standard, min, max del VaR tra i 10 seed per ogni N;
- intervallo bootstrap/delle statistiche d'ordine per il quantile 99,5%;
- intervallo per il TVaR (media di coda: incertezza propria, non solo del VaR);
- stabilità al crescere di N (20k → 50k → 100k);
- errore standard della stima del quantile.

## Interpretazione

Il CV tra seed scende da 3,45% (20k) a 2,05% (50k) e **resta praktically invariato a
2,03% (100k)**: si osserva una riduzione della variabilita' tra 20k e 50k, ma **non
una convergenza ulteriore tra 50k e 100k**. A 100k il range del VaR resta ampio
(36,0–38,1 Mld €): la media di 37,1 Mld € **non va letta come stima precisa**, perche'
la coda vive su ≈ 500 osservazioni.

Per ogni seed il CSV riporta anche l'**IC 95% del VaR in euro** (statistiche d'ordine:
indici da quantili di Binomiale(N, 0,995)) e il **TVaR con massa di coda esatta 0,5%**
(peso frazionario sul confine). La colonna `tail_freq_binomial_*` e' un intervallo
sulla FREQUENZA di coda attesa — **non** un IC del VaR né del TVaR (oggetti distinti).

La convergenza MC non dimostra la calibrazione del modello: separa solo
l'errore numerico (misurato qui) dall'incertezza parametrica (Fase 3) e di
specificazione (Fase 5). Per il TVaR resta da quantificare l'incertezza propria
della media di coda (Fase 2).
