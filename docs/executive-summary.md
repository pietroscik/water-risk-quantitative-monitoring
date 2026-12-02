# Executive Summary — 2 pagine per C-level, Risk Manager e Attuari

**Autore:** Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali (LM-83)
**Progetto:** water-risk-quantitative-monitoring (open-source, riproducibile) — run nazionale su 7.516 comuni italiani

> Nota deontologica: ricerca scientifica e modellazione quantitativa indipendente; le stime hanno finalità metodologiche ed esplorative e non costituiscono atti riservati agli attuari iscritti all'Albo (L. 194/1942).

## Il problema

I modelli CatNat attuali trattano le mappe ISPRA come stazionarie e ignorano l'effetto compound siccita'→alluvione. Risultato: **sottostima sistematica del VaR 99,5% model-implied (livello di confidenza di riferimento Solvency II) e dei premi CatNat**, proprio nella coda catastrofale. Su scala nazionale il punto cieco è misurabile: **2.342 comuni (31,2%) sono "Fuori fascia"** nelle mappe ufficiali e generano AAL = 0 € nei modelli tradizionali.

## I numeri (Italia reale: 7.516 comuni, 44 bacini HydroBASINS, 2.247,4 B€ di valore esposto)

| | Baseline | SSP5-8.5 + compound |
| --- | --- | --- |
| AAL | 2,40 B€ (MC vs analitica: 0,84%) | 5,97 B€ (+145,5%) |
| PML VaR 99,5% model-implied (rif. Solvency II) | 37,52 B€ | 54,99 B€ (+45,9%) |
| TVaR 99.5% | 51,26 B€ | 69,62 B€ (+33,0%) |

Beneficio di diversificazione spaziale: **63,3%** (vs 102,16 B€ di somma VaR standalone).

## Concentrazione di coda

Top 10 bacini su 44 = **73,54% del TVaR 99.5%**; top 3: Arno `215008` (7,58 B€, TCI 1,32), Romagna `214091` (5,75 B€, TCI 1,14), Liguria `215009` (5,68 B€, TCI 1,00). Top comuni: Firenze 1,89 B€, Genova 1,41 B€, Roma 1,08 B€, Rimini 1,04 B€, Venezia 0,97 B€.

## Risk Layering PPP nazionale (2 B€ ritenzione / 15 B€ Cat XL)

| Layer | Quota AAL | Quota VaR 99.5% |
| --- | --- | --- |
| Imprese (ritenzione) | 35,81% | 5,33% |
| Assicuratori/riassicuratori (Cat XL) | 50,81% | 39,97% |
| Backstop Stato | 13,38% | **54,70%** |

Il privato assorbe l'86,6% dell'AAL; lo Stato solo il 13,4% dell'AAL ma il **54,7% dello shock estremo** — senza backstop pubblico la coda sistemica non è sostenibile per il mercato.

## Riproducibilita'

- Dati reali: 3 file statici ufficiali (ISPRA IdroGEO, ISTAT, WRI Aqueduct 4.0) → `national_etl.py` → `water-risk --national-real ...` (SHA-256 in `DATA_PROVENANCE.json`)
- CI/Colab: benchmark sintetico 800 asset, 100k MC, 48 test automatici, badge **Open in Colab**
