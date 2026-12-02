# Executive Summary — 2 pagine per C-level, Risk Manager e Attuari

**Autore:** Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali
**Progetto:** water-risk-quantitative-monitoring (open-source, riproducibile)

## Il problema

I modelli CatNat attuali trattano le mappe ISPRA come stazionarie e ignorano l'effetto compound siccita'→alluvione. Risultato: **sottostima sistematica del capitale Solvency II (VaR 99.5%) e dei premi CatNat**, proprio nella coda catastrofale.

## I numeri (portafoglio benchmark: 800 asset, 15 bacini italiani)

| | Baseline | SSP5-8.5 + compound |
| --- | --- | --- |
| AAL | 90.4 M€ | 223.8 M€ (+146.6%) |
| PML VaR 99.5% | 1.33 B€ | 1.94 B€ (+46.2%) |
| TVaR 99.5% | 1.85 B€ | 2.46 B€ (+33.1%) |

## Le tre distorsioni corrette

1. **Aree "Fuori fascia" che si allagano davvero** → aggiornamento Bayesiano con osservazioni satellitari SAR (la mappa ufficiale resta il prior; il satellite alza la classe, mai il contrario)
2. **Compressione climatica dei tempi di ritorno** → AEP_proj = λ/T_r (λ=2.4 in SSP5-8.5)
3. **Suoli compattati dalla siccita'** → moltiplicatore del tirante d_eff = d_base·[1+β·max(0,−SPI−1.5)]

## Cosa cambia in concreto

- **Underwriting (ANRA):** niente piu' falso senso di sicurezza nelle zone fuori fascia mappate
- **Water utilization (Crenca):** la scarsita' idrica entra in euro (Business Interruption), non solo nello score 0–5
- **CRO / riassicuratori:** Euler allocation per bacino con Tail Concentration Index — si vede quali bacini guidano il capitale di coda
- **Istituzioni:** risk layering PPP — Ritenzione 50 M€ / Cat XL 200 M€ / Backstop Stato assorbe l'81.6% del VaR 99.5% residuo; trigger parametrico SAR per liquidazione automatica

## Riproducibilita'

`water-risk --benchmark` rigenera ogni numero in pochi secondi (100k simulazioni vettorizzate); 37 test automatici, convergenza AAL MC vs analitica entro lo 0.5%, piena allocazione Euler (scarto ~1e-7 €).
