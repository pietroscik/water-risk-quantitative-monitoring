# Executive Summary — 2 pagine per C-level, Risk Manager e Attuari

**Autore:** Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali (LM-83)
**Progetto:** water-risk-quantitative-monitoring (open-source, riproducibile) — run nazionale su 7.516 comuni italiani

> Nota deontologica: ricerca scientifica e modellazione quantitativa indipendente; le stime hanno finalità metodologiche ed esplorative e non costituiscono atti riservati agli attuari iscritti all'Albo (L. 194/1942).

## Il problema

Un modello basato esclusivamente sulla perimetrazione statica ISPRA non rappresenta necessariamente il rischio pluviale locale, le condizioni antecedenti di umidità del suolo e l'evoluzione climatica: può quindi produrre una **sottostima delle perdite modellate** nei territori non adeguatamente rappresentati (senza confronto con sinistri osservati, non si può affermare una sottostima sistematica). Su scala nazionale il punto cieco è misurabile: **2.342 comuni (31,2%) sono "Fuori fascia"** nelle mappe ufficiali e generano AAL = 0 € nei modelli tradizionali.

## I numeri (Italia reale: 7.516 comuni, 44 bacini HydroBASINS, 2.248,3 B€ di valore esposto stimato su base empirica)

| | Baseline | SSP5-8.5 + compound |
| --- | --- | --- |
| AAL | 2,429 B€ (run canonica) | 5,90 B€ (+150,2% vs baseline run di stress 30k) |
| PML VaR 99,5% model-implied (rif. Solvency II) | 37,50 B€ | 52,92 B€ (+41,12% vs canonico; +48,1% vs baseline run di stress 30k) |
| TVaR 99.5% | 50,86 B€ | 67,26 B€ (+35,8%) |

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
- CI/Colab: benchmark sintetico 800 asset, 100k MC, 77 test superati + 4 saltati (componente geo opzionale), badge **Open in Colab**
