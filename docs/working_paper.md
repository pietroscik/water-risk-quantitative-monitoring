# Beyond Static Flood Maps: Non-Stationary Compound Water Risk and Model-Implied Capital Allocation in Italian Corporate Portfolios

**Autore:** Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali (LM-83)  
**Data:** Dicembre 2026  
**Repository & Riproducibilità:** `github.com/pietroscik/water-risk-quantitative-monitoring`  

> **Nota Deontologica e Perimetro Professionale:** Il presente documento costituisce un contributo di ricerca scientifica e modellazione quantitativa indipendente. Pur adottando il formalismo matematico della teoria del rischio e le metriche prudenziali di riferimento (Solvency II, allocazione di Euler), le stime qui riportate hanno finalità esclusivamente metodologiche ed esplorative. Esse **non costituiscono** attività riservate agli iscritti all'Albo Nazionale degli Attuari ai sensi della Legge 9 febbraio 1942, n. 194 (quali la funzione attuariale, la certificazione delle riserve tecniche o la validazione tariffaria regolamentare presso IVASS), né sostituiscono perizie ingegneristiche o valutazioni sottoscrittive vincolanti.

---

## Abstract

L'introduzione dell'obbligo assicurativo contro gli eventi catastrofali per le imprese italiane (Legge di Bilancio 2024 e successivo decreto attuativo) impone un ripensamento strutturale dei modelli di quantificazione del rischio alluvionale. Le metodologie tradizionali, ancorate alle mappe statiche di pericolosità idraulica (mosaicatura ISPRA P1/P2/P3), presentano tre limiti critici: l'incapacità di catturare i deflussi pluviali rapidi al di fuori delle fasce fluviali perimetrate, l'ipotesi di stazionarietà climatica e l'assenza di aggiornamento dinamico post-evento. Questo working paper propone un'architettura quantitativa aperta che integra dataset pubblici nazionali (7.516 comuni italiani, 44 bacini idrografici HydroBASINS, $2.248,3\text{ Mld €}$ di valore esposto stimato su base empirica (ISTAT-OMI-Catasto; $2.247,4\text{ Mld €}$ nella proxy uniforme 450k \texteuro/UL)) con una copula $t$ di Student spaziale a 100.000 simulazioni Monte Carlo, un modulo di aggiornamento bayesiano da osservazioni satellitari SAR e uno stress test non stazionario di tipo *compound* (siccità antecedente $\to$ riduzione della capacità di infiltrazione $\to$ piena). Su scala nazionale, la perdita attesa annua (AAL) si attesta a $2,43\text{ Mld €}$, mentre il VaR 99,5% model-implied (livello di confidenza di riferimento Solvency II) raggiunge $37,50\text{ Mld €}$ ($\text{TVaR}_{99,5\%} = 50,86\text{ Mld €}$), con un beneficio di diversificazione spaziale del $63,3\%$. Tutti i KPI canonici si ricavano dalla run `canonical_national_empirical_v1` (`output_national/RUN_MANIFEST.json`). L'analisi evidenzia che $2.342$ comuni ($31,2\%$ del tessuto produttivo censito) ricadono integralmente "Fuori fascia" secondo le mappe statiche ufficiali e che, in uno scenario climatico severo con effetto *compound* (SSP5-8.5), il fabbisogno di capitale al 99,5% raggiunge $52,92\text{ Mld €}$: $+48,1\%$ rispetto alla baseline interna della run di stress a 30.000 simulazioni ($35,73\text{ Mld €}$), oppure $+41,12\%$ rispetto al VaR canonico $37,50\text{ Mld €}$ (`RUN_MANIFEST.json`).

---

## 1. Impianto Metodologico e Premessa Terminologica

Per garantire rigore scientifico ed evitare ambiguità interpretative tra fonti informative e tecniche di calcolo, si premette una distinzione lungo due assi ortogonali e si definisce l'architettura epistemologica del modello.

### 1.1 Premessa Terminologica: Natura dei Dati e Metodi di Calcolo

Nel presente lavoro i termini relativi alla base informativa e agli algoritmi di stima sono empleados secondo le seguenti definizioni rigorose:

* **Base dati empirica vs. base dati sintetica (natura dell'input):**
  * *Portafoglio empirico nazionale (dati reali):* l'insieme dei $7.516$ comuni italiani con attività produttive censite, costruito integrando esclusivamente fonti pubbliche ufficiali (ISTAT, ISPRA IdroGEO, WRI Aqueduct 4.0). Tutti i risultati economici e attuariali discussi nelle Sezioni 2–6 derivano da questa base dati reale.
  * *Portafoglio benchmark sintetico (dati artificiali):* un portafoglio di controllo composto da $800$ asset distribuiti su $15$ bacini, generato algoritmicamente mediante seme deterministico (`seed = 42`). Esso non rappresenta un campione reale, ma funge esclusivamente da fixture riproducibile per i test automatici di integrità e regressione continua (CI) del codice (Appendice A).
* **Calcolo analitico vs. stima simulativa (metodo di quantificazione):**
  * *Calcolo analitico (deterministico):* la valutazione esatta del valore atteso della perdita (AAL) ottenuta integrando numericamente la funzione di danno lungo i tempi di ritorno idraulici di ciascun comune. È un risultato chiuso, privo di errore campionario, ma limitato ai momenti marginali del primo ordine (non cattura la dipendenza spaziale tra comuni).
  * *Stima simulativa (Monte Carlo):* la generazione di $N = 100.000$ scenari annui congiunti tramite copula spaziale $t$ di Student. La simulazione stocastica è indispensabile per stimare i quantili estremi dell'intera distribuzione aggregata ($\text{VaR}_{99,5\%}$ e $\text{TVaR}_{99,5\%}$), le interazioni non lineari (*compound*) e la ripartizione delle perdite tra diversi livelli contrattuali (*risk layering*).

### 1.2 Architettura Epistemologica a Tre Livelli

Il framework separa nettamente i dati osservati ufficiali, le proiezioni climatiche prodotte da enti terzi e le componenti di modellazione dinamica proprietaria:

1. **Livello 1 — Baseline Statica Ufficiale (Benchmark di Mercato):** integra i limiti amministrativi comunali ISTAT, gli indicatori comunali di pericolosità idraulica ISPRA IdroGEO (quote di unità locali delle imprese esposte nelle fasce P3, P2 e P1) e la perimetrazione idrografica WRI Aqueduct 4.0 (`pfaf_id`). Rappresenta la fotografia statica su cui si fondano gli attuali standard di tariffazione del mercato CatNat.
2. **Livello 2 — Proiezioni Climatiche Esterne Dichiarate (Confronto Esogeno):** utilizza gli scenari futuri CMIP6 distribuiti da World Resources Institute (Aqueduct 4.0 Future Projections al 2030, 2050 e 2080). Tali serie sono dichiarate esplicitamente come previsioni di terzi e impiegate esclusivamente come termine di confronto esterno per verificare la coerenza direzionale degli stress test interni.
3. **Livello 3 — Layer Dinamico Proprietario (Valore Aggiunto del Modello):** supera la staticità delle fasce amministrative combinando tre meccanismi: (i) integrazione morfologica da Modelli Digitali del Terreno (DTM/LiDAR e *Topographic Wetness Index* per il rischio pluviale nelle aree non mappate), (ii) aggiornamento bayesiano coniugato Beta-Binomiale della frequenza di accadimento ($AEP$) tramite impronte satellitari post-evento (Copernicus Emergency Management Service), e (iii) modellazione stocastica non stazionaria *compound*, in cui il deficit idrico antecedente ($\text{SPI}$) amplifica il coefficiente di deflusso superficiale.

L'architettura computazionale distingue due rami che condividono la stessa base hazard→damage→AAL: il **Ramo A** di tariffazione (GLM Tweedie/Hurdle, Sezione 8) e il **Ramo B** di tail risk (copula $t_5$ + allocazione Euler + risk layering PPP + stress climatici, Sezioni 3–6):

```mermaid
flowchart LR
    A["Dati pubblici ufficiali<br/>ISTAT × ISPRA IdroGEO × WRI Aqueduct 4.0<br/>+ calibrazione empirica<br/>ASIA 2024 / OMI 2026-1 / Catasto 2025"] --> B["Scoring non compensativo<br/>+ curve danno JRC"]
    B --> C["AAL analitica<br/>(curva EP per comune)"]
    C --> RA["Ramo A — Tariffazione<br/>GLM Tweedie + Hurdle<br/>relatività exp(β), Gini, D²"]
    C --> RB["Ramo B — Tail risk<br/>copula t₅ gerarchica (100k MC, CRN)<br/>VaR/TVaR 99,5% → Euler per bacino<br/>→ PPP 2/15 Mld € → stress SSP"]
```

---

## 2. Dati Empirici Nazionali e Calibrazione dell'Esposizione

L'ingestione tramite motore geospaziale DuckDB Spatial ha permesso di fondere i tre dataset pubblici ufficiali sull'intero territorio italiano, selezionando i comuni con unità locali attive censite in IdroGEO. Poiché le fasce di pericolosità idraulica ISPRA sono definite in forma cumulativa ($P_3 \subseteq P_2 \subseteq P_1$, dove l'area a pericolosità elevata è sottoinsieme di quella media, a sua volta inclusa in quella bassa), per evitare doppi conteggi nel calcolo delle perdite le quote comunali sono state ricondotte a tre partizioni nette mutualmente esclusive:

$$q_{P3} = \min\left(1, \frac{N_{P3}}{N_{\text{tot}}}\right)$$

$$q_{P2} = \max\left(0, \min\left(1, \frac{N_{P2}}{N_{\text{tot}}}\right) - q_{P3}\right)$$

$$q_{P1} = \max\left(0, \min\left(1, \frac{N_{P1}}{N_{\text{tot}}}\right) - \max(q_{P2}, q_{P3})\right)$$

L'esposizione economica comunale è stata ancorata al numero reale di imprese e unità locali ($N_{\text{tot}}$) moltiplicato per un parametro esplicito di valore medio unitario pari a $450.000\text{ €}$ per unità locale (comprensivo di fabbricati, impianti e scorte).

| Classificazione ISPRA (Worst-Case Comunale) | Comuni Integrati | Quota Comuni | Valore Esposto (Mld €) | Ruolo nel Motore Attuariale |
|---|---:|---:|---:|---|
| **P3** (Pericolosità elevata, $T_r \approx 20\text{–}50$ anni) | 4.029 | 53,6% | 1.548,2 | Nucleo della perdita attesa frequente |
| **P2** (Pericolosità media, $T_r \approx 100\text{–}200$ anni) | 807 | 10,7% | 264,5 | Componente intermedia della curva EP |
| **P1** (Pericolosità bassa, $T_r \approx 300\text{–}500$ anni) | 338 | 4,5% | 91,3 | Esposizione agli eventi estremi rari |
| **Fuori fascia** ($q_{P3} = q_{P2} = q_{P1} = 0$) | 2.342 | 31,2% | 343,4 | Punto cieco statico ($\text{AAL} = 0\text{ €}$ senza layer DTM/SAR) |
| **Totale Nazionale (44 bacini `pfaf_id`)** | **7.516** | **100,0%** | **2.247,4** (proxy) | Portafoglio nazionale; empirico = 2.248,3 Mld € |

Il dato più rilevante sul piano regolamentare e assuntivo risiede nei **2.342 comuni "Fuori fascia"**: quasi un terzo dei comuni italiani con attività produttive presenta un'esposizione fluviale formalmente nulla nelle mappe statiche ISPRA. Nei modelli tariffari tradizionali questi territori generano una perdita attesa pari a zero, esponendo gli assicuratori a sinistri pluviali non prezzati (*silent flood risk*), come dimostrato empiricamente dagli eventi alluvionali del 2023 in Emilia-Romagna e Toscana.

---

## 3. Motore Stocastico e Metriche di Capitale Solvency II

La perdita aggregata annua del portafoglio nazionale $L = \sum_{i=1}^{7516} L_i$ è modellata combinando curve profondità-danno non lineari differenziate per classe di esposizione con una struttura di dipendenza spaziale. Mentre l'AAL marginale di ciascun comune è ottenuta per via **analitica** (integrazione deterministica sui tempi di ritorno idraulici), la distribuzione congiunta delle perdite di portafoglio è generata tramite $100.000$ estrazioni **simulative Monte Carlo** governate da una copula $t$ di Student ($\nu = 5$ gradi di libertà) parametrizzata a priori con coefficienti di dipendenza spaziale specificati nel modello (rho_macro=0,15, rho_bacino=0,75, nu=5) sui 44 bacini idrografici (`pfaf_id`) — non stimati empiricamente — così da catturare la co-occorrenza spaziale nelle code estremali.

### 3.1 Convergenza Numerica e Beneficio di Diversificazione

Il confronto tra l'AAL analitica (esatta) e la media campionaria delle 100.000 simulazioni Monte Carlo fornisce una verifica diretta dell'accuratezza numerica del generatore stocastico prima di valutare i quantili di coda:

| Metrica di Portafoglio (run illustrativa $N=100.000$, seed 42) | Valore | Significato Tecnico ed Economico |
|---|---:|---|
| **AAL Analitica (Integrale deterministico)** | **2,396 Mld €** | Valore atteso esatto da integrazione sulle curve EP comunali |
| **AAL Simulata Monte Carlo ($N = 100.000$)** | **2,416 Mld €** | Stima campionaria con scarto relativo vs. analitica dello **0,84%** |
| **PML $\text{VaR}_{99,0\%}$ ($T_r = 100$ anni)** | **28,26 Mld €** | Perdita massima probabile centennale (riferimento riassicurativo) |
| **VaR$_{99,5\%}$ model-implied (livello di confidenza di riferimento Solvency II, $T_r = 200$ anni)** | **37,52 Mld €** | Quantile del modello al 99,5° percentile — **non** lo SCR regolamentare |
| **$\text{TVaR}_{99,5\%}$ (Expected Shortfall)** | **51,26 Mld €** | Perdita media condizionata negli scenari oltre il $\text{VaR}_{99,5\%}$ |
| **Somma $\text{VaR}_{99,5\%}$ Standalone** | **102,16 Mld €** | Fabbisogno teorico in ipotesi di perfetta correlazione positiva |
| **Beneficio di Diversificazione Spaziale** | **63,3%** | Riduzione di capitale indotta dalla decorrelazione tra i 44 bacini |

La discrepanza contenuta entro lo **0,84%** tra AAL analitica ($2,396\text{ Mld €}$) e AAL simulata ($2,416\text{ Mld €}$) attesta la stabilità del campionamento Monte Carlo anche su un portafoglio reale ad alta dimensionalità e forte asimmetria. *Nota run:* questa tabella è la run illustrativa a 100.000 simulazioni; i **KPI canonici** del paper sono quelli della run `canonical_national_empirical_v1` (`RUN_MANIFEST.json`, `confronto_esposizione.csv`): AAL $2,429$ Mld €, VaR 99,5% $37,50$ Mld €, TVaR 99,5% $50,86$ Mld €.

### 3.2 Curva di Eccedenza delle Perdite (EP Curve Aggregata)

La curva di eccedenza aggregata sintetizza il profilo di severità dell'intero sistema produttivo italiano al crescere del tempo di ritorno $T_r = 1 / \text{AEP}$:

| Tempo di Ritorno ($T_r$, anni) | Probabilità di Eccedenza (AEP) | Livello di Confidenza | PML Aggregata (Mld €) | $\text{TVaR}$ Condizionato (Mld €) |
|---:|---:|---:|---:|---:|
| 10 | 10,00% | 90,00% | 6,16 | 15,02 |
| 20 | 5,00% | 95,00% | 11,02 | 21,85 |
| 25 | 4,00% | 96,00% | 12,90 | 24,33 |
| 50 | 2,00% | 98,00% | 19,99 | 32,71 |
| 100 | 1,00% | 99,00% | 28,26 | 41,83 |
| 150 | 0,67% | 99,33% | 33,83 | 47,32 |
| **200 (Solvency II)** | **0,50%** | **99,50%** | **37,50** | **50,86** |
| 250 | 0,40% | 99,60% | 40,72 | 54,28 |
| 500 | 0,20% | 99,80% | 50,63 | 63,66 |

![Figura 1 — Curve EP aggregate e risk layering PPP](figures/fig1_ep_ppp_layering.png)

**Figura 1.** *(a)* Curve di eccedenza aggregate per $T_r = 10\dots500$ anni: baseline proxy 450k €/UL (grigio) vs calibrazione empirica ISTAT+OMI+Catasto (blu); il marker rosso indica la soglia Solvency II $\text{VaR}_{99,5\%} = 37{,}50\text{ Mld €}$ a $T_r = 200$, mentre la croce viola quantifica il *model risk* della copula Gaussiana (CRN, 20.000 simulazioni): $\approx 20{,}3\text{ Mld €}$, uno **sconto del −45% sulla coda** che resterebbe invisibile usando la sola AAL (invariata). *(b)* Scomposizione del $\text{VaR}_{99,5\%}$ sui tre layer PPP a soglie fisse (2/15 Mld €) per i tre portafogli/scenari: il Backstop Stato passa dal 53,6% (proxy) al 54,7% (empirico) fino al 67,9% nello scenario SSP5-8.5 + compound. Fonte: `output_national/curva_ep_aggregata_*.csv`, `output_national/stress_test_compound.csv`, `output_national/sensitivity_copula_t_vs_gaussiana.csv`; rigenerazione con `python -m water_risk.figures`.

---

## 4. Allocazione di Euler e Concentrazione Spaziale di Coda

In un portafoglio soggetto a dipendenza spaziale di coda, il contributo di un singolo bacino idrografico al rischio sistemico non è proporzionale alla sua perdita attesa marginale. Per ripartire in modo coerente, additivo e privo di arbitrarietà il capitale di coda tra i 44 bacini, applichiamo il principio di allocazione di Euler al $\text{TVaR}_{99,5\%}$:

$$\text{Euler-TVaR}_{99,5\%}(b) = \mathbb{E}\left[ L_b \,\middle|\, L \ge \text{VaR}_{99,5\%}(L) \right], \qquad \sum_{b=1}^{44} \text{Euler-TVaR}_{99,5\%}(b) = \text{TVaR}_{99,5\%}(L)$$

Per misurare l'asimmetria tra rischio medio e rischio estremo definiamo il **Tail Concentration Index** ($\text{TCI}_b$) come rapporto tra la quota di capitale di coda allocato e la quota di perdita attesa del bacino $b$:

$$\text{TCI}_b = \frac{\text{Share}_{\text{TVaR}_{99,5\%}}(b)}{\text{Share}_{\text{AAL}}(b)}$$

Un valore $\text{TCI}_b > 1$ segnala che il bacino contribuisce alle catastrofi sistemiche in misura più che proporzionale rispetto alla sua sinistralità media annua; di conseguenza, una tariffazione basata esclusivamente sull'AAL sottostima sistematicamente il costo del capitale assorbito. Si noti che l'eventuale quota allocata al VaR ($\text{AllocatedVaR}_i = C_i / \text{TVaR} \times \text{VaR}$) è una **trasformazione proporzionale di reporting** dell'allocazione Euler sul TVaR, non una derivata analitica del VaR.

| Rank | Bacino (`pfaf_id`) | Area Geografica Principale | Comuni | Esposto (Mld €) | AAL (Mln €) | Quota AAL | Euler $\text{TVaR}$ (Mld €) | Quota $\text{TVaR}$ | $\text{TCI}$ |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | **215008** | Arno / Toscana centrale (Firenze, Prato) | 135 | 111,28 | 267,6 | 11,17% | **7,58** | **14,79%** | **1,32** |
| 2 | **214091** | Romagna / Fiumi romagnoli (Rimini, Ravenna) | 350 | 126,10 | 234,8 | 9,80% | **5,75** | **11,21%** | **1,14** |
| 3 | **215009** | Liguria / Versante tirrenico (Genova) | 234 | 84,63 | 266,1 | 11,11% | **5,68** | **11,08%** | **1,00** |
| 4 | **214080** | Reno / Emilia orientale (Bologna) | 74 | 50,25 | 158,2 | 6,60% | **3,58** | **6,98%** | **1,06** |
| 5 | **214061** | Alto Po / Ticino-Olona | 231 | 73,50 | 118,5 | 4,95% | **3,35** | **6,53%** | **1,32** |
| 6 | **214063** | Secchia-Panaro (Reggio Emilia, Modena) | 103 | 40,60 | 113,6 | 4,74% | **2,84** | **5,54%** | **1,17** |
| 7 | **215001** | Macro-bacino Padano centrale | 785 | 221,77 | 158,5 | 6,61% | **2,60** | **5,07%** | **0,77** |
| 8 | **214010** | Area nord-orientale / Adige-Brenta | 331 | 85,36 | 137,2 | 5,73% | **2,33** | **4,54%** | **0,79** |
| 9 | **214020** | Veneto orientale / Piave-Livenza | 179 | 66,05 | 122,1 | 5,10% | **2,11** | **4,12%** | **0,81** |
| 10 | **215006** | Tevere / Italia centrale (Roma) | 312 | 204,20 | 94,2 | 3,93% | **1,89** | **3,68%** | **0,94** |

Dalla scomposizione emergono tre evidenze strutturali:

* **Iper-concentrazione di coda:** i primi **10 bacini** (su 44) assorbono il **73,54%** del $\text{TVaR}_{99,5\%}$ nazionale (su $50,86\text{ Mld €}$ canonici), e i soli primi tre bacini (`215008`, `214091`, `215009`) concentrano il **37,08%** ($19,01\text{ Mld €}$).
* **Penalità di concentrazione ($\text{TCI} = 1,32$):** nei bacini dell'Arno (`215008`) e dell'Alto Po (`214061`), la co-occorrenza spaziale degli asset ad alto valore amplifica la coda del $+32\%$ rispetto alla perdita attesa. A livello comunale, i primi cinque centri per contributo al $\text{TVaR}_{99,5\%}$ risultano **Firenze** ($1,89\text{ Mld €}$), **Genova** ($1,41\text{ Mld €}$), **Roma** ($1,08\text{ Mld €}$), **Rimini** ($1,04\text{ Mld €}$) e **Venezia** ($0,97\text{ Mld €}$).
* **Effetto di dispersione spaziale ($\text{TCI} = 0,77$):** il macro-bacino padano `215001` (785 comuni, $221,8\text{ Mld €}$ di esposizione) presenta la quarta AAL nazionale, ma scende al settimo posto per capitale di coda perché la vasta estensione territoriale attenua la sincronia delle piene simultanee.

![Figura 2 — Concentrazione di coda per bacino (Euler/TCI)](figures/fig2_basin_euler_concentration.png)

**Figura 2.** *(a)* Top 12 bacini HydroBASINS per contributo marginale di Euler al $\text{TVaR}_{99,5\%}$ (barre blu, Mld €) confrontato con la quota di esposizione (rombi arancioni, asse superiore, %): l'Arno `215008` e l'Alto Po `214061` sovrastano la propria quota di esposizione, il Padano `215001` la sottosta. *(b)* Scatter quota AAL% vs quota $\text{TVaR}_{99,5\%}$% con bisettrice $\text{TCI}=1$: i bacini sopra la diagonale (TCI > 1, etichettati) sono penalizzati da una tariffazione basata sulla sola AAL. Fonte: `output_national/euler_allocation_bacini_empirica.csv`.

---

## 5. Stress Test Non-Stazionario e Rischio Compound

I modelli attuariali standard assumono che la distribuzione storica delle portate fluviali rimanga invariata nel tempo (*stazionarietà*). Il modulo climatico rimuove questa ipotesi agendo su due canali fisici: l'incremento della frequenza di accadimento degli eventi estremi ($\lambda_{\text{freq}}$) e l'amplificazione della severità idraulica tramite uno shock composto (*compound*). In particolare, un'anomalia negativa dell'indice di precipitazione standardizzato ($\Delta \text{SPI} < 0$, corrispondente a periodi di siccità antecedente) riduce la capacità di infiltrazione del suolo ($\beta_{\text{suolo}}$), incrementando il coefficiente di deflusso superficiale quando sopraggiungono precipitazioni intense.

Tutti i parametri climatici sono classificati per natura epistemica (cfr. `docs/model-risk-provenance.md`): non sono valori osservati, ma **scenario assumptions** imposti dal framework CMIP6/IPCC o assunzioni di calibrazione:

| Parametro | Valore | Natura epistemica | Origine |
| --- | --- | --- | --- |
| $\lambda_{\text{freq}}$ SSP2-4.5 / SSP5-8.5 | 1,60 / 2,40 | scenario imposto | CMIP6/IPCC via WRI Aqueduct 4.0 (rielaborato) |
| $\Delta\text{SPI}$ SSP2-4.5 / SSP5-8.5 | −0,35 / −0,70 | scenario imposto | CMIP6/IPCC via Aqueduct 4.0 |
| $\tau_{\text{SPI}}$ (soglia compound) | 1,50 | assunto di modello | soglia siccità severa |
| $\beta_{\text{suolo}}$ | 0,25 (0,15 sabbie – 0,35 argille/urbano) | calibrato su letteratura idrologica + assunto | elasticità deflusso–umidità suolo |

| Scenario Climatico | AAL Nazionale (Mld €) | $\Delta$ AAL vs. Baseline | PML $\text{VaR}_{99,5\%}$ (Mld €) | $\Delta \text{VaR}_{99,5\%}$ | $\text{TVaR}_{99,5\%}$ (Mld €) | $\Delta \text{TVaR}_{99,5\%}$ |
|---|---:|---:|---:|---:|---:|---:|
| **1. Baseline Stazionario** (run di stress, 30k sims) | 2,36 | — | 35,73 | — | 49,52 | — |
| **2. SSP2-4.5 Solo Non-Stazionario** | 3,80 | +61,1% | 43,56 | +21,9% | 57,84 | +16,8% |
| **3. SSP2-4.5 Non-Stazionario + Compound** | 3,87 | +63,8% | 44,22 | +23,8% | 58,65 | +18,4% |
| **4. SSP5-8.5 Non-Stazionario + Compound** | **5,90** | **+150,2%** | **52,92** | **+48,1%** | **67,26** | **+35,8%** |

L'interazione *compound* tra siccità antecedente e precipitazione intensa produce una non-linearità marcata: sotto lo scenario **SSP5-8.5 + Compound**, la perdita attesa annua aumenta di oltre due volte e mezza ($+150,2\%$ rispetto alla baseline interna della run di stress $2,36\text{ Mld €}$; $+143,0\%$ rispetto all'AAL canonica $2,429\text{ Mld €}$; da $2,36$ a $5,90\text{ Mld €}$) e il VaR 99,5% model-implied (livello di confidenza di riferimento Solvency II) sale di **$17,19\text{ Mld €}$** ($+48,1\%$ vs baseline interna della run di stress a 30.000 simulazioni = $35,73\text{ Mld €}$; $+41,12\%$ vs VaR canonico $37,50\text{ Mld €}$).

![Figura 3 — Tornado sensitività del VaR 99,5%](figures/fig3_tornado_sensitivity.png)

**Figura 3.** Tornado degli scostamenti del $\text{VaR}_{99,5\%}$ nazionale rispetto alla baseline empirica ($37{,}50\text{ Mld \u20ac}$, linea verticale allo 0%): in positivo gli scenari climatici (SSP5-8.5 + compound +41,1%, pari a $+15{,}4\text{ Mld \u20ac}$, secondo `stress_test_compound.csv` a 30.000 simulazioni) e l'eterogeneità intra-comunale log-normale CV = 2,0 (+6,5%, da `sensitivity_eterogeneita_cv.csv`); in negativo il *model risk* della copula Gaussiana ($\lambda_U = 0$, −46,0%, da `sensitivity_copula_t_vs_gaussiana.csv` a 20.000 simulazioni CRN) e la proxy uniforme 450k €/UL (−2,4% vs calibrazione empirica ISTAT+OMI+Catasto, da `confronto_esposizione.csv`). La coda è governata dalla struttura di dipendenza e dal clima, non dalla media dell'esposizione.

---

## 6. Architettura di Risk Layering Pubblico-Privato (PPP)

Per valutare la sostenibilità finanziaria dello schema CatNat nazionale, la distribuzione simulata delle perdite è stata scomposta su una struttura a tre livelli calibrata su scala macroeconomica: una **ritenzione aggregata delle imprese** (franchigie e scoperti) fissata a $2,00\text{ Mld €}$, una **capacità assicurativa e riassicurativa privata (Cat XL)** pari a $15,00\text{ Mld €}$ in eccesso a $2,00\text{ Mld €}$, e un **backstop pubblico (Stato / SACE)** per le perdite catastrofali eccedenti $17,00\text{ Mld €}$.

| Layer di Trasferimento del Rischio | Intervallo di Perdita (Mld €) | AAL Assorbita (Mld €) | Quota AAL | $\text{VaR}_{99,5\%}$ Assorbito (Mld €) | Quota $\text{VaR}_{99,5\%}$ |
|---|---|---:|---:|---:|---:|
| **1. Ritenzione Imprese** | $0,00 \text{ – } 2,00$ | 0,865 | 35,81% | 2,00 | 5,33% |
| **2. Mercato Privato (Cat XL)** | $2,00 \text{ – } 17,00$ | 1,228 | 50,81% | 15,00 | 39,97% |
| **3. Backstop Pubblico (Stato)** | $> 17,00$ | 0,323 | 13,38% | **20,52** | **54,70%** |
| **Totale Sistema Nazionale** | **Intera distribuzione** | **2,429** | **100,00%** | **37,50** | **100,00%** |

I numeri evidenziano una netta asimmetria funzionale tra frequenza e coda:

* Il **settore privato** (imprese tramite ritenzione e assicuratori/riassicuratori tramite layer Cat XL) assorbe l'**86,62%** della perdita attesa annua ($2,093\text{ Mld €}$ su $2,429\text{ Mld €}$), gestendo in modo efficiente la sinistralità ordinaria e medio-grave.
* Il **backstop pubblico** interviene solo per il **13,38%** della perdita attesa ($323,2\text{ Mln €}$), ma assorbe il **54,70%** ($20,52\text{ Mld €}$) dello shock estremo al 99,5° percentile. Senza una garanzia pubblica di ultima istanza sulle code estreme, l'immobilizzo di capitale privato necessario per coprire l'intero SCR nazionale risulterebbe economicamente proibitivo.

---

## 7. Limiti Metodologici, Dati e Perimetro Professionale

Una valutazione quantitativa rigorosa richiede di esplicitare con chiarezza sia i confini tecnici del modello sia il perimetro regolamentare e deontologico entro cui l'analisi si colloca.

### 7.1 Limiti dei Dati e Ipotesi Semplificatrici

* **Omogeneità della proxy economica:** l'esposizione comunale è stimata applicando un valore medio uniforme di $450.000\text{ €}$ per unità locale censita. Nei portafogli reali, la distribuzione del valore tra grandi impianti industriali, PMI e micro-imprese presenta una forte asimmetria destra (coda paretiana) e una diversa vulnerabilità settoriale (ATECO) tra fabbricati, macchinari e merci.
* **Assenza di condizioni contrattuali micro-assicurative:** le simulazioni nazionali stimano la perdita lorda al suolo (*ground-up loss*) prima dell'applicazione di sottolimiti per sinistro, franchigie percentuali per polizza, clausole di coassicurazione e limiti aggregati di indennizzo previsti dalla normativa CatNat.
* **Aggregazione spaziale tramite centroidi comunali:** l'associazione tra comuni e bacini HydroBASINS (`pfaf_id`) avviene tramite il centroide geometrico del confine amministrativo. Nei comuni costieri o lagunari complessi (es. Venezia, `027042`), il centroide può cadere marginalmente al di fuori del poligono idrografico terrestre: il modulo `national_etl.py` applica un criterio di prossimità (*nearest-basin fallback* entro $0,25^\circ$) per garantire la copertura completa del territorio.
* **Calibrazione parametrica del moltiplicatore *compound*:** l'elasticità del deflusso rispetto al deficit di umidità del suolo ($\beta_{\text{suolo}}$) è calibrata su letteratura idrologica e testata in analisi di sensitività, ma richiede una validazione empirica su serie storiche di sinistri liquidati per singola area pedologica.

### 7.2 Perimetro Professionale e Riserve di Legge

* **Distinzione tra ricerca quantitativa e atti riservati:** ai sensi della Legge 9 febbraio 1942, n. 194 e della normativa di vigilanza assicurativa (Codice delle Assicurazioni Private e regime Solvency II), l'assunzione della responsabilità della Funzione Attuariale, la certificazione delle riserve tecniche, il parere sulla politica di sottoscrizione e sugli accordi di riassicurazione, nonché la validazione dei modelli interni regolamentari sono **prerogative esclusive degli attuari iscritti all'Albo Professionale (Sezione A)**.
* **Finalità del presente studio:** elaborato dall'autore in qualità di *Dottore in Scienze Statistiche ed Attuariali (LM-83)* e ricercatore indipendente di metodi quantitativi per la gestione del rischio, questo paper ha natura esclusivamente scientifica, metodologica e di *policy analysis*. Ogni impiego operativo dei modelli o del codice sorgente associato in ambito assicurativo, riassicurativo o finanziario richiede la preventiva validazione e sottoscrizione da parte di un attuario abilitato e degli organi di controllo competenti.

---


---

### 7.3 Model Risk e Provenance dei Parametri

In linea con la distinzione epistemica della Sezione 1, ogni parametro del modello è tracciato in [`docs/model-risk-provenance.md`](model-risk-provenance.md) (CSV: `output_national/parameter_provenance_matrix.csv`) con fonte, natura epistemica (osservato / stimato / calibrato / assunto / scenario imposto), metodo di stima e sensitivity di riferimento. Le principali sensitività quantitative committate sono:

* **coda EP** (`sensitivity_coda_ep.csv`, 20.000 sims, portafoglio empirico): scalando la perdita della regione $T_r > 400$ di un fattore 0,5–2,0, il VaR 99,5% varia da **31,8 a 51,0 Mld €** — la coda è la principale fonte di model risk del percentile 99,5%;
* **convergenza Monte Carlo**: benchmark sintetico 800 asset stabile entro ±1% da 20k a 200k sims (`sensitivity_mc_convergence.csv`); **prima verifica nazionale** a 10k–30k sims sul portafoglio reale: VaR 99,5% = 37,33 / 36,96 / 36,42 Mld € (spread ~2,4% vs canonico 37,50; `sensitivity_mc_convergence_nazionale.csv`). Repliche a 5 seed indipendenti (42/137/2024/7/99, 20k sims ciascuna): VaR 99,5% da 35,30 a 38,09 Mld €, spread 7,58% (`sensitivity_mc_replicate_nazionale.csv`) — a 20k simulazioni l'errore campionario del quantile 99,5% NON è trascurabile; la convergenza a 100k+ con intervalli del quantile resta da eseguire su Colab.
* **riconciliazione delle run**: ogni tabella/figura del paper è riconducibile a una riga di `output_national/run_reconciliation.csv` (run_id, n_sim, seed, baseline, KPI, fonte);
* **copula** (`sensitivity_copula_t_vs_gaussiana.csv`, CRN): nel framework specificato il confronto $t_5$ vs Gaussiana quantifica la sensitivity del capitale alla dipendenza di coda (−45% sul VaR 99,5%);
* **esposizione** (`exposure_sensitivity`, `sensitivity_eterogeneita_cv.csv`, `confronto_esposizione.csv`): griglia 250k–650k €/UL e CV 0–2 quantificano l'impatto del valore unitario assunto (450k €/UL) e dell'eterogeneità intra-comunale.

#### 7.3.1 Decomposizione unificata del model risk sul VaR 99,5%

`water_risk/model_risk_decomposition.py` (`python -m water_risk.model_risk_decomposition`) compone le sei dimensioni di incertezza in `output_national/model_risk_decomposition.csv`. Ogni riga riporta l'intervallo $[\min(\text{VaR}_{99,5\%}), \max(\text{VaR}_{99,5\%})]$, il file sorgente e lo **spread relativo rispetto al baseline di riga** (`relative_spread_pct = \Delta / \text{baseline di riga} \times 100`; baseline canonica nazionale = 37,50 Mld € della run `canonical_national_empirical_v1`), inteso esclusivamente come ampiezza relativa dello spread — non come "quota spiegata" di model risk, data la non ortogonalità delle dimensioni:

| Dimensione | Tipo | Intervallo VaR 99,5% (Mld €) | Δ (Mld €) | relative_spread_pct | Fonte |
| --- | --- | --- | ---:| ---:| --- |
| EP-tail extrapolation ($T_r > 400$, fattore 0,5×–2,0×; rif. fattore 1,0 = 36,96) | specification | 31,81 – 51,03 | 19,22 | **51,99%** | `sensitivity_coda_ep.csv` |
| Climate & compound (baseline vs SSP5-8.5 + compound) | scenario | 37,50 – 52,92 | 15,42 | **41,12%** | `stress_test_compound.csv` |
| Copula tail dependence ($t_5$ vs Gaussiana, CRN; rif. $t_5$ = 36,96) | dependence | 20,27 – 36,96 | 16,70 | **45,17%** | `sensitivity_copula_t_vs_gaussiana.csv` |
| Eterogeneità intra-comunale CV 0–2 (rif. CV=0 = 37,33) | exposure | 37,33 – 39,94 | 2,62 | **7,01%** | `sensitivity_eterogeneita_cv.csv` |
| Calibrazione macro esposizione (proxy 2.247,4 vs empirica 2.248,3 Mld €) | exposure | 36,60 – 37,50 | 0,90 | **2,40%** | `confronto_esposizione.csv` |
| Varianza di campionamento MC (benchmark 800 asset, 20k–200k sims; NON scala nazionale) | numerical | 1,333 – 1,357 (benchmark) | 0,02 | **1,77%** | `sensitivity_mc_convergence.csv` |

![Figura 4 — Model risk decomposition del VaR 99,5%](figures/fig4_model_risk_decomposition.png)

**Figura 4.** Range-interval plot delle sei dimensioni: segmento $[\min, \max]$ del VaR 99,5% model-implied in Mld €, linea verticale sul baseline nazionale (37,50 Mld €), badge dello `relative_spread_pct` e colorazione per `uncertainty_type`. La banda numerica (1,77% sul **benchmark sintetico** 800 asset, 20k–200k sims) è evidenza di stabilità del generatore stocastico, **non** una misura diretta dell'errore campionario del portafoglio nazionale (7.516 comuni), che richiederebbe una run di convergenza nazionale dedicata. Questa banda **non è confrontabile direttamente** con gli spread nazionali di coda EP, copula e clima: documenta solo la stabilità numerica del generatore sul benchmark sintetico. Per quantificare l'errore campionario nazionale rispetto alle altre fonti di incertezza serve una run di convergenza sul portafoglio nazionale (repliche indipendenti o stima dell'incertezza del quantile).

Due dichiarazioni metodologiche conseguono direttamente dalla tabella:

* **Invarianza aggregata ≠ invarianza del rischio di coda:** proxy uniforme (2.247,4 Mld €) e calibrazione empirica (2.248,3 Mld €) hanno esposizione aggregata quasi identica, ma *stessa esposizione aggregata* $\not\Rightarrow$ *stessa distribuzione del rischio*: l'eterogeneità intra-comunale (CV) e la concentrazione geografica spostano la massa di rischio nella coda (VaR 36,60 → 37,50 Mld €; TCI dei bacini fino a 1,36).
* **Il valore di 37,50 Mld € rappresenta una stima baseline model-implied, non una stima puntuale esente da incertezza di modello**: con la sola coda EP a fattore 0,5×–2,0× l'intervallo plausibile copre 31,8–51,0 Mld €.

I parametri climatici ($\lambda$, $\Delta\text{SPI}$, $\beta$, $\tau$) sono classificati nella matrice di provenance come **IPCC/Aqueduct-informed scenario parameterization** (Livello 1: scenario parametrico stilizzato informato dalla letteratura IPCC AR6 e da WRI Aqueduct 4.0, non estratto direttamente da output GCM/RCM; Livello 2 futuro: ingestione diretta CMIP6/EURO-CORDEX con downscaling e bias correction).

---

## 8. Benchmark Tariffario GLM (Legge 213/2023 e D.M. 18/2025)

Per tradurre il rischio misurato in **premio puro atteso** a livello comunale, il repository include `water_risk/glm_pricing.py` con un benchmark attuariale GLM conforme al quadro CatNat obbligatoria (L. 213/2023, D.M. 18/2025):

* **(a) GLM Tweedie** (var_power = 1.55, link log, offset = log exposure) sull'intero portafoglio nazionale: modello frequency-severity continuo per l'AAL attesa;
* **(b) Two-Part Hurdle**: Logit per $\mathbb{P}(\text{AAL} > 0)$ + Gamma (link log, ponderata per esposizione) sui soli comuni con perdita attesa positiva;
* diagnostiche: tabella delle relatività $\exp(\hat{\beta})$ con IC 95% e p-value, devianza spiegata $D^2$, dispersione $\hat{\phi}$, indice di Gini sulla curva di Lorenz ponderata per l'esposizione.

Su dati reali calibrati (ISTAT ASIA 2024 + OMI 2026/1 + Catasto 2025, 7.516 comuni): $D^2 = 0{,}584$, $\hat{\phi} = 186{,}6$, Gini = 0,690 (forte concentrazione del premio nei comuni P3). *Nota diagnostica:* il componente Logit dell'hurdle non converge sui dati reali (quasi-separazione: `logit_converged = 0` in `glm_diagnostiche.csv`); il modello di pricing principale (Tweedie) converge invece regolarmente. Le relatività Tweedie ordinano i fattori di rischio come atteso: `pct_p3` relatività 1,067 (IC 95%: 1,066–1,068, p < 0,001), `pct_p2` 1,031, `pct_p1` 1,018, `gtd_score` 1,148, mentre `drr_score` 0,908 (p = 0,0002) — la componente cronica agisce da modulatore negativo sulla frequenza alluvionale. Output CSV in `output_national/glm_*.csv`.

![Figura 5 — Relatività GLM e curva di Lorenz](figures/fig5_glm_relativities_lorenz.png)

**Figura 5.** *(a)* Forest plot delle relatività tariffarie $\exp(\hat{\beta})$ del GLM Tweedie con intervalli di confidenza al 95% e linea di parità a 1,00: le quote ISPRA P3/P2/P1 e il GTD di Aqueduct hanno relatività > 1 (rischio acuto), il DRR < 1 (modulatore cronico). *(b)* Curva di Lorenz del premio puro previsto, ponderata per l'esposizione stimata su base empirica: l'area tra la curva e la diagonale dà Gini = 0,690, con $D^2 = 0{,}584$ — la disuguaglianza del premio puro è concentrata in una coda ristretta di comuni ad alta pericolosità. Fonte: `output_national/glm_tweedie_relativita.csv`, `output_national/glm_diagnostiche.csv`, Parquet nazionale.

### 8.1 Confronto esposizione: proxy 450k €/UL vs empirica (dati reali)

| Metrica | Baseline 450k €/UL | Empirica ISTAT/OMI/Catasto |
|---|---:|---:|
| AAL nazionale | 2,396 Mld € | 2,429 Mld € |
| VaR 99,5% (100k MC, seed 42) | 36,60 Mld € | 37,50 Mld € |
| TVaR 99,5% | 49,86 Mld € | 50,86 Mld € |
| Convergenza AAL MC vs analitica | −0,87% | −0,88% |

La calibrazione empirica alza il capitale di coda del +2,5% senza muovere l'AAL: l'eterogeneità settoriale (ATECO) e territoriale (OMI) pesa quasi solo sulla coda, non sulla media. Dettaglio in `output_national/confronto_esposizione.csv`.

## Appendice A — Riproducibilità e Verifica Continua (Portafoglio Sintetico CI)

Per garantire la verificabilità continua della pipeline computazionale anche in ambienti privi di accesso ai dataset nazionali esterni, il repository include un **portafoglio benchmark sintetico** deterministico ($800$ asset artificiali distribuiti su $15$ bacini, $100.000$ estrazioni Monte Carlo, `seed = 42`). Su tale fixture di controllo il motore verifica automaticamente in *Continuous Integration* (80 test superati + 4 geospaziali saltati nella suite standard; 84 test senza skip nel job CI con extra [geo] completo):

* la convergenza tra AAL analitica ($90,45\text{ Mln €}$) e AAL simulata Monte Carlo ($90,86\text{ Mln €}$, scarto relativo pari allo **$0,46\%$**);
* la chiusura esatta dell'allocazione di Euler sul $\text{TVaR}_{99,5\%}$ ($1,839\text{ Mld €}$, residuo numerico inferiore a $10^{-7}\text{ €}$);
* la riproducibilità end-to-end tramite il notebook interattivo `notebooks/00_reproduce_paper.ipynb`.

**Repository sorgente (unico):** `github.com/pietroscik/water-risk-quantitative-monitoring` — tutti i dati, il codice e i CSV di output citati nel paper sono in quel repository (provenance SHA-256 in `data/national/DATA_PROVENANCE.json`). I repository collegati indicati nel README (`DTM-LIDAR`, `cat-nat-analisi-spaziale`, `campi-flegrei-quantitative-monitoring`) sono filoni di ricerca citati a corredo, **non** fonti dati di questo lavoro.

**Enfasi sui dati:** tutti i risultati economici e attuariali del presente paper (Sezioni 2–8) derivano esclusivamente dal **portafoglio empirico nazionale** (7.516 comuni reali ISTAT/ISPRA/WRI + calibrazione ASIA/OMI/Catasto). Il portafoglio benchmark sintetico (800 asset, seed=42) **non** è un campione reale: è una fixture deterministica usata solo per i test automatici CI qui elencati.
