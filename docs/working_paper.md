# Beyond Static Flood Maps: Non-Stationary Compound Water Risk, Bayesian Satellite Updating, and Solvency II Capital Allocation in Italian Corporate Portfolios

**Working Paper — draft**
**Autore:** Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali · ricerca quantitativa e attuariale
**Repository riproducibile:** `pietroscik/water-risk-quantitative-monitoring` (tutti i numeri di questo documento sono rigenerabili con `water-risk --benchmark`)

---

## Abstract

I modelli CatNat standard trattano le mappe ufficiali di pericolosita' (ISPRA P1/P2/P3) come stazionarie e usano copule gaussiane: superano i test di convergenza sulla perdita media (AAL) ma **sottostimano la coda catastrofale (TVaR 99.5%)**. Su un portafoglio benchmark di 800 asset industriali/commerciali/residenziali/agricoli distribuiti su 15 bacini italiani, il framework proposto — aggiornamento Bayesiano con osservazioni SAR, compressione non stazionaria dei tempi di ritorno e effetto compound siccita'→alluvione — mostra uno **shift del PML VaR 99.5% da 1.33 a 1.96 B€ (+46.5%)** nello scenario SSP5-8.5, a fronte di un AAL che sale del +146%. Il beneficio di diversificazione del portafoglio e' del 62.8% rispetto alla somma dei VaR standalone; il layer di backstop pubblico assorbe l'82% del VaR 99.5% residuo.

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

## 5. Risultati (portafoglio benchmark: 800 asset, 15 bacini, 30k simulazioni MC)

### 5.1 Metriche di portafoglio (baseline stazionaria)

| Metrica | Valore |
| --- | --- |
| AAL analitica | 85.0 M€ |
| AAL simulata MC | 92.0 M€ (+8.2%, rumore di coda df=5) |
| PML VaR 99.0% (1-in-100) | 1.041 B€ |
| **PML VaR 99.5% Solvency II (1-in-200)** | **1.389 B€** |
| TVaR 99.5% | 1.877 B€ |
| Somma VaR 99.5% standalone | 3.734 B€ |
| **Beneficio di diversificazione** | **62.8%** |

### 5.2 Curva EP aggregata (selezione)

| Tr (anni) | PML (€) | TVaR (€) |
| --- | --- | --- |
| 10 | 241.9 M | 567.8 M |
| 50 | 762.4 M | 1.209 B |
| 100 | 1.041 B | 1.533 B |
| 200 | 1.389 B | 1.877 B |
| 500 | 1.794 B | 2.348 B |

### 5.3 Stress test climatico (delta vs baseline)

| Scenario | Δ AAL | Δ VaR 99.5% | Δ TVaR 99.5% |
| --- | --- | --- | --- |
| 1 Baseline stazionario | 0% | 0% | 0% |
| 2 SSP2-4.5 solo non-staz. | +59.8% | +23.5% | +15.5% |
| 3 SSP2-4.5 + compound | +62.3% | +25.4% | +17.4% |
| **4 SSP5-8.5 + compound** | **+146.1%** | **+46.5%** | **+33.6%** |

Il confronto 2 vs 3 isola il premio di rischio puro del compound; la coda (VaR/TVaR) si muove molto piu' della media — e' il *hidden tail risk* che i modelli stazionari non vedono.

### 5.4 Allocazione Euler e concentrazione di coda (top bacini)

Check di piena allocazione: $\sum_i C_i = \text{TVaR}_{99.5}$ con scarto **0.00 €**.

| Bacino | Asset | AAL (M€) | Euler TVaR 99.5% (M€) | share TVaR | Tail Concentration Idx |
| --- | --- | --- | --- | --- | --- |
| po_est (Emilia-Romagna) | 65 | 8.55 | 177.1 | 9.43% | 0.94 |
| arno (Toscana) | 63 | 8.48 | 173.8 | 9.26% | 0.93 |
| volturno (Campania) | 59 | 7.49 | 163.2 | 8.69% | 0.99 |
| simeto (Sicilia) | 67 | 7.40 | 161.0 | 8.58% | 0.99 |
| sele_sarno (Campania) | 53 | 6.89 | 158.6 | 8.45% | 1.04 |
| adige (Veneto) | 60 | 4.81 | 126.0 | 6.71% | **1.19** |

TCI > 1 = bacino che assorbe capitale in coda piu' che proporzionalmente alla sua AAL: candidato a limiti di sottoscrizione e coperture riassicurative mirate.

## 6. Risk Layering Pubblico-Privato (PPP)

Taglio della distribuzione su: **Ritenzione Impresa** (R = 50 M€), **Cat XL** (portata L = 200 M€), **Backstop Stato** oltre R+L.

| Layer | AAL (M€) | share AAL | VaR 99.5% | share VaR 99.5% |
| --- | --- | --- | --- | --- |
| 1 Ritenzione Impresa | 24.8 | 27.0% | 50.0 M€ | 3.6% |
| 2 Cat XL Assicuratore | 35.3 | 38.4% | 200.0 M€ | 14.4% |
| 3 Backstop Stato | 31.8 | 34.6% | 1.139 B€ | **82.0%** |

Il backstop pubblico assorbe la quasi totalita' del capitale di coda: il rischio sistemico non diversificabile (coda oltre Tr=200) non puo' stare a carico del solo mercato assicurativo. Trigger parametrico satellitare (soglia Tr=50): payoff automatico all'evidenza SAR, azzerando tempi di perizia.

## 7. Garanzie di riproducibilita'

1. **CRN** (seed 42) su tutti gli stress test
2. **Test automatici pytest (37):** piena allocazione Euler ($\sum C_i = \text{TVaR}$ entro 1 €), monotonicita' curve JRC/EP, no-downgrade Bayesiano, bound del portafoglio benchmark
3. **Portafoglio benchmark riproducibile** in ~30 s
4. **Separazione parametri empirici / di scenario:** `config.py` (empirici) vs `config.yaml` (scenario, con griglie di sensibilita')

## Appendice A — Sensitivita' (rho_basin × df_t)
Generata da `sensitivity_analysis` (CRN): `output/sensitivita_pml_var995.csv`.

## Appendice B — Limiti e sviluppi
- Tiranti proxy al posto dei raster PAI reali; TWI da DTM 20–30 m (LiDAR 1–2 m per scala edificio)
- Estensione CBI/supply-chain via grafo; layer satellitare reale (Copernicus EMS)
- Orizzonte 2040–2050; calibrazione di lambda su proiezioni GEV non stazionarie
