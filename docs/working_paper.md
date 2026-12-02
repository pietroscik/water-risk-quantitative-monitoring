# Beyond Static Flood Maps: Non-Stationary Compound Water Risk, Bayesian Satellite Updating, and Solvency II Capital Allocation in Italian Corporate Portfolios

**Working Paper — draft**
**Autore:** Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali · ricerca quantitativa e attuariale
**Repository riproducibile:** `pietroscik/water-risk-quantitative-monitoring` (tutti i numeri di questo documento sono rigenerabili con `water-risk --benchmark`)

---

## Abstract

I modelli CatNat standard trattano le mappe ufficiali di pericolosita' (ISPRA P1/P2/P3) come stazionarie e usano copule gaussiane: superano i test di convergenza sulla perdita media (AAL) ma **sottostimano la coda catastrofale (TVaR 99.5%)**. Su un portafoglio benchmark di 800 asset industriali/commerciali/residenziali/agricoli distribuiti su 15 bacini italiani, il framework proposto — aggiornamento Bayesiano con osservazioni SAR, compressione non stazionaria dei tempi di ritorno e effetto compound siccita'→alluvione — mostra uno **shift del PML VaR 99.5% da 1.33 a 1.94 B€ (+46.2%)** nello scenario SSP5-8.5, a fronte di un AAL che sale del +146.6%. Il beneficio di diversificazione del portafoglio e' del 63.5% rispetto alla somma dei VaR standalone; il layer di backstop pubblico assorbe l'81.6% del VaR 99.5% residuo.

**Keywords:** water risk, compound risk, non-stationary return periods, Bayesian updating, SAR, Student-t copula, Solvency II VaR 99.5%, Euler allocation, risk layering, CatNat, Italy

---

## 1. Introduzione e policy context

Il *model risk* dei modelli CatNat stazionari e' il punto cieco del mercato italiano ed europeo: le mappe ISPRA (D.Lgs. 49/2010) fotografano il reticolo idraulico storico, ignorando consumo di suolo recente e drenaggio urbano (critica ANRA: aree "Fuori fascia" che si allagano ripetutamente). Parallelamente, la componente cronica (stress idrico, water utilization — tema Crenca) resta fuori dalla perdita economica in euro. Questo paper propone un framework attuariale-geospaziale open-source che chiude entrambi i gap e quantify il capitale Solvency II mancante nei portafogli calibrati sul passato.

## 2. Dati e aggiornamento Bayesiano

### 2.1 Fonti
WRI Aqueduct 4.0 (HydroBASINS Pfafstetter 6: `bws`, `drr`, `gtd`), ISPRA P1/P2/P3, DTM per il TWI pluviale (pysheds), curve di danno JRC (Huizinga et al., 2017), osservazioni SAR Copernicus EMS / Sentinel-1.

### 2.2 Aggiornamento Bayesiano (prior ISPRA + likelihood SAR)

La mappa ufficiale fornisce l'AEP a priori per classe; gli allagamenti osservati da satellite in $n$ anni forniscono la likelihood binomiale. Con prior Beta di strength $s=10$ "anni virtuali":

$$p(\text{AEP} \mid k, n) = \text{Beta}(a + k,\; b + n), \quad a = \text{AEP}_{prior} \cdot s,\; b = (1-\text{AEP}_{prior}) \cdot s$$

Posterior mean come nuova AEP. **Regola conservativa di underwriting:** l'evidenza satellitare puo' solo *alzare* la classe di rischio, mai abbassarla (assenza di osservazioni SAR non e' prova di assenza di allagamento). Esempio: area "Fuori fascia" con $k=3$ eventi in $n=10$ anni → AEP posterior ≈ 5% → classe effettiva P3.

## 3. Modello economico bicomponente

$$L_{tot} = L_{stock}(\text{tirante}, V_{asset}) + L_{flusso}(\text{deficit idrico}, I_{water}, \text{margine})$$

- **Shock di stock** (alluvione): curve JRC depth-damage per classe d'uso, matrice dei tiranti proxy per scenario (P3: 0.60 m; P2: 1.40/0.60; P1: 2.20/1.30/0.50).
- **Shock di flusso** (scarsita'/BI): deficit $D = 0.6\cdot bws + 0.4\cdot drr$; giorni di fermo $= 2 \cdot \max(0, D - 3.0)$; perdita $= giorni \cdot margine\_giornaliero + V \cdot I_{water}/1000 \cdot c_{alt}$.

## 4. Motore stocastico non stazionario e compound

- **Copula Student-t gerarchica** su bacini: fattore macro ($\rho_{macro}=0.15$) + fattore di bacino ($\rho_{basin}=0.75$) + idiosincratico, df $=5$ (dipendenza di coda). Common Random Numbers (seed 42) su tutti gli scenari.
- **Compressione non stazionaria dei $T_r$:** $\text{AEP}_{proj}(T_r) = \min(1, \lambda / T_r)$, con $\lambda = 1.6$ (SSP2-4.5) e $2.4$ (SSP5-8.5) all'orizzonte 2040–2050.
- **Effetto compound** (suolo compattato dalla siccita'): $d_{eff} = d_{base} \cdot [1 + \beta \cdot \max(0, -SPI - \tau)]$, $\tau = 1.5$, $\beta = 0.25$ (0.15 sabbie – 0.35 argille/urbano), con regime-switching macro-regionale su SPI annuo.

## 5. Risultati (portafoglio benchmark: 800 asset, 15 bacini, 100.000 simulazioni MC, seed 42)

### 5.1 Metriche di portafoglio (baseline stazionaria)

| Metrica | Valore |
| --- | --- |
| AAL analitica | 90.4 M€ |
| AAL simulata MC | 90.9 M€ (**+0.46%**, convergenza entro il 2% richiesta) |
| PML VaR 99.0% (1-in-100) | 1.039 B€ |
| **PML VaR 99.5% Solvency II (1-in-200)** | **1.362 B€** |
| TVaR 99.5% | 1.839 B€ |
| Somma VaR 99.5% standalone | 3.734 B€ |
| **Beneficio di diversificazione** | **63.5%** |

### 5.2 Curva EP aggregata (selezione)

| Tr (anni) | PML (€) | TVaR (€) |
| --- | --- | --- |
| 10 | 240.1 M | 559.2 M |
| 50 | 740.8 M | 1.189 B |
| 100 | 1.039 B | 1.509 B |
| 200 | 1.362 B | 1.839 B |
| 500 | 1.781 B | 2.276 B |

### 5.3 Stress test climatico (delta vs baseline)

| Scenario | Δ AAL | Δ VaR 99.5% | Δ TVaR 99.5% |
| --- | --- | --- | --- |
| 1 Baseline stazionario | 0% | 0% | 0% |
| 2 SSP2-4.5 solo non-staz. | +60.0% | +22.1% | +15.4% |
| 3 SSP2-4.5 + compound | +62.5% | +23.4% | +17.3% |
| **4 SSP5-8.5 + compound** | **+146.6%** | **+46.2%** | **+33.1%** |

Il confronto 2 vs 3 isola il premio di rischio puro del compound; la coda (VaR/TVaR) si muove molto piu' della media — e' il *hidden tail risk* che i modelli stazionari non vedono.

### 5.4 Allocazione Euler e concentrazione di coda (top bacini)

Check di piena allocazione: $\sum_i C_i = \text{TVaR}_{99.5}$ con scarto **2.4e-07 €**.

| Bacino | Asset | AAL (M€) | Euler TVaR 99.5% (M€) | share TVaR | Tail Concentration Idx |
| --- | --- | --- | --- | --- | --- |
| arno (Toscana) | 63 | 8.97 | 176.9 | 9.62% | 0.97 |
| po_est (Emilia-Romagna) | 65 | 9.05 | 175.9 | 9.57% | 0.96 |
| volturno (Campania) | 59 | 7.98 | 169.5 | 9.22% | 1.05 |
| simeto (Sicilia) | 67 | 7.84 | 152.7 | 8.30% | 0.96 |
| sele_sarno (Campania) | 53 | 7.30 | 144.5 | 7.86% | 0.97 |
| brenta (Veneto) | 60 | 5.75 | 127.5 | 6.94% | **1.09** |

TCI > 1 = bacino che assorbe capitale in coda piu' che proporzionalmente alla sua AAL: candidato a limiti di sottoscrizione e coperture riassicurative mirate.

## 6. Risk Layering Pubblico-Privato (PPP)

Taglio della distribuzione su: **Ritenzione Impresa** (R = 50 M€), **Cat XL** (portata L = 200 M€), **Backstop Stato** oltre R+L.

| Layer | AAL (M€) | share AAL | VaR 99.5% | share VaR 99.5% |
| --- | --- | --- | --- | --- |
| 1 Ritenzione Impresa | 24.8 | 27.3% | 50.0 M€ | 3.7% |
| 2 Cat XL Assicuratore | 35.1 | 38.6% | 200.0 M€ | 14.7% |
| 3 Backstop Stato | 30.9 | 34.1% | 1.112 B€ | **81.6%** |

Il backstop pubblico assorbe la quasi totalita' del capitale di coda: il rischio sistemico non diversificabile (coda oltre Tr=200) non puo' stare a carico del solo mercato assicurativo. Trigger parametrico satellitare (soglia Tr=50): payoff automatico all'evidenza SAR, azzerando tempi di perizia.

## 7. Garanzie di riproducibilita'

1. **CRN** (seed 42) su tutti gli stress test
2. **Test automatici pytest (37):** piena allocazione Euler ($\sum C_i = \text{TVaR}$ entro 1 €), monotonicita' curve JRC/EP, no-downgrade Bayesiano, bound del portafoglio benchmark
3. **Portafoglio benchmark riproducibile** in pochi secondi (100k simulazioni vettorizzate)
4. **Separazione parametri empirici / di scenario:** `config.py` (empirici) vs `config.yaml` (scenario, con griglie di sensibilita')

## Appendice A — Sensitivita' (rho_basin × df_t)
Generata da `sensitivity_analysis` (CRN): `output/sensitivita_pml_var995.csv`.

## Appendice B — Limiti e sviluppi
- Tiranti proxy al posto dei raster PAI reali; TWI da DTM 20–30 m (LiDAR 1–2 m per scala edificio)
- Estensione CBI/supply-chain via grafo; layer satellitare reale (Copernicus EMS)
- Orizzonte 2040–2050; calibrazione di lambda su proiezioni GEV non stazionarie
