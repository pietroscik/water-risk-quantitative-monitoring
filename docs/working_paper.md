# Beyond Static Flood Maps: Non-Stationary Compound Water Risk, Bayesian Satellite Updating, and Solvency II Capital Allocation in Italian Corporate Portfolios

**Autore:** Pietro Maietta — Dottore in Scienze Statistiche ed Attuariali (LM-83)

**Data:** Dicembre 2026

**Repository & Riproducibilità:** [github.com/pietroscik/water-risk-quantitative-monitoring](https://github.com/pietroscik/water-risk-quantitative-monitoring)

> **Nota Deontologica e Perimetro Professionale:** Il presente documento costituisce un contributo di ricerca scientifica e modellazione quantitativa indipendente. Pur adottando il formalismo matematico della teoria del rischio e le metriche prudenziali di riferimento (Solvency II, allocazione di Euler), le stime qui riportate hanno finalità esclusivamente metodologiche ed esplorative. Esse **non costituiscono** attività riservate agli iscritti all'Albo Nazionale degli Attuari ai sensi della Legge 9 febbraio 1942, n. 194 (quali la funzione attuariale, la certificazione delle riserve tecniche o la validazione tariffaria regolamentare presso IVASS), né sostituiscono perizie ingegneristiche o valutazioni sottoscrittive vincolanti.

---

## Abstract

L'introduzione dell'obbligo assicurativo contro gli eventi catastrofali per le imprese italiane (Legge di Bilancio 2024 e successivo decreto attuativo) impone un ripensamento dei modelli di quantificazione del rischio alluvionale. Le metodologie tradizionali, ancorate alle mappe statiche di pericolosità idraulica (mosaicatura ISPRA P1/P2/P3), soffrono di tre limiti strutturali: l'incapacità di catturare i deflussi pluviali rapidi al di fuori delle fasce fluviali perimetrate, l'ipotesi di stazionarietà climatica e l'assenza di aggiornamento dinamico post-evento. Questo working paper presenta un'architettura quantitiva aperta che integra dataset pubblici nazionali (7.516 comuni italiani, 44 bacini idrografici HydroBASINS, $2.247,4\text{ B€}$ di valore esposto stimato) con una copula $t$ di Student spaziale a 100.000 simulazioni Monte Carlo, un modulo di aggiornamento bayesiano da osservazioni satellitari SAR e uno stress test non stazionario di tipo *compound* (siccità antecedente $\to$ riduzione della capacità di infiltrazione $\to$ piena). Su scala nazionale, la perdita attesa annua (AAL) si attesta a $2,40\text{ B€}$, mentre il capitale economico al 99,5% ($\text{VaR}_{99,5\%}$) raggiunge $37,52\text{ B€}$ ($\text{TVaR}_{99,5\%} = 51,26\text{ B€}$), con un beneficio di diversificazione spaziale del $63,3\%$. L'analisi evidenzia che $2.342$ comuni ($31,2\%$ del tessuto produttivo censito) ricadono integralmente "Fuori fascia" secondo le mappe statiche ufficiali e che, in uno scenario climatico severo con effetto *compound* (SSP5-8.5), il fabbisogno di capitale al 99,5% cresce del $+45,9\%$ fino a $54,99\text{ B€}$.

---

## 1. Architettura Epistemologica a Tre Livelli

Per garantire trasparenza metodologica e rigore scientifico, il framework separa nettamente i dati osservati ufficiali, le proiezioni climatiche prodotte da enti terzi e le componenti di modellazione dinamica proprietaria:

1. **Livello 1 — Baseline Statica Ufficiale (Benchmark di Mercato):** integra i limiti amministrativi comunali ISTAT (aggiornamento 2026), gli indicatori comunali di pericolosità idraulica ISPRA IdroGEO (quote di unità locali delle imprese esposte nelle fasce P3, P2 e P1) e la perimetrazione idrografica WRI Aqueduct 4.0 (`pfaf_id`). Rappresenta la fotografia statica su cui si basano gli attuali standard di tariffazione del mercato CatNat.
2. **Livello 2 — Proiezioni Climatiche Esterne Dichiarate (Confronto Esogeno):** utilizza gli scenari futuri CMIP6 distribuiti da World Resources Institute (Aqueduct 4.0 Future Projections al 2030, 2050 e 2080). Tali serie sono dichiarate esplicitamente come previsioni di terzi e impiegate esclusivamente come termine di confronto esterno per verificare la coerenza direzionale degli stress test interni.
3. **Livello 3 — Layer Dinamico Proprietario (Valore Aggiunto del Modello):** supera la staticità delle fasce amministrative combinando tre meccanismi: (i) integrazione morfologica da Modelli Digitali del Terreno (DTM/LiDAR e *Topographic Wetness Index* per il rischio pluviale nelle aree non mappate), (ii) aggiornamento bayesiano coniugato Beta-Binomiale della frequenza di accadimento ($AEP$) tramite impronte satellitari post-evento (Copernicus Emergency Management Service), e (iii) modellazione stocastica non stazionaria *compound*, in cui il deficit idrico antecedente ($\text{SPI}$) amplifica il coefficiente di deflusso superficiale.

---

## 2. Dati Empirici Nazionali e Calibrazione dell'Esposizione

L'ingestione tramite motore geospaziale DuckDB Spatial ha permesso di fondere i tre dataset pubblici ufficiali sull'intero territorio italiano, selezionando i comuni con unità locali attive censite in IdroGEO. Per eliminare le sovrapposizioni tra le fasce cumulative ISPRA ($P_3 \subseteq P_2 \subseteq P_1$), le quote comunali sono state ricondotte a partizioni mutualmente esclusive:

$$q_{P3} = \min\left(1, \frac{N_{P3}}{N_{\text{tot}}}\right), \quad q_{P2} = \max\left(0, \min\left(1, \frac{N_{P2}}{N_{\text{tot}}}\right) - q_{P3}\right), \quad q_{P1} = \max\left(0, \min\left(1, \frac{N_{P1}}{N_{\text{tot}}}\right) - \max(q_{P2}, q_{P3})\right)$$

L'esposizione economica comunale è stata ancorata al numero reale di imprese/unità locali ($N_{\text{tot}}$) moltiplicato per un parametro esplicito di valore medio unitario pari a $450.000\text{ €}$ per unità locale (comprensivo di fabbricati, impianti e scorte).

| Classificazione ISPRA (Worst-Case Comunale) | Comuni Integrati | Quota Comuni (%) | Valore Esposto Aggregato (B€) | Ruolo nel Motore Attuariale |
| --- | --- | --- | --- | --- |
| **P3** (Pericolosità elevata, $T_r \approx 20\text{–}50$ anni) | 4.029 | 53,6% | 1.548,2 | Nucleo della perdita attesa frequente |
| **P2** (Pericolosità media, $T_r \approx 100\text{–}200$ anni) | 807 | 10,7% | 264,5 | Componente intermedia della curva EP |
| **P1** (Pericolosità bassa, $T_r \approx 300\text{–}500$ anni) | 338 | 4,5% | 91,3 | Esposizione agli eventi estremi rari |
| **Fuori fascia** ($q_{P3} = q_{P2} = q_{P1} = 0$) | 2.342 | 31,2% | 343,4 | **Punto cieco statico** (AAL $= 0\text{ €}$ senza layer DTM/SAR) |
| **Totale Nazionale (44 bacini `pfaf_id`)** | **7.516** | **100,0%** | **2.247,4** | **Portafoglio empirico nazionale** |

Il dato più rilevante sul piano regolamentare e assuntivo risiede nei **2.342 comuni "Fuori fascia"**: quasi un terzo dei comuni italiani con attività produttive presenta un'esposizione fluviale formalmente nulla nelle mappe statiche ISPRA. Nei modelli tariffari tradizionali questi territori generano una perdita attesa pari a zero, esponendo gli assicuratori a sinistri pluviali non prezzati (*silent flood risk*), come dimostrato empiricamente dagli eventi alluvionali del 2023 in Emilia-Romagna e Toscana.

---

## 3. Motore Stocastico e Metriche di Capitale Solvency II

La perdita aggregata annua di portafoglio $L = \sum_{i=1}^{7516} L_i$ è simulata tramite $100.000$ estrazioni Monte Carlo governate da una copula $t$ di Student ($\nu = 5$ gradi di libertà) calibrata sulla matrice di dipendenza spaziale dei 44 bacini idrografici (`pfaf_id`). La funzione di danno utilizza curve profondità-danno non lineari differenziate per classe di esposizione, integrate analiticamente sui tempi di ritorno idraulici per il calcolo dell'AAL esatta.

### 3.1 Convergenza Numerica e Beneficio di Diversificazione

| Metrica di Portafoglio (Baseline Nazionale) | Valore Empirico | Note Tecniche |
| --- | --- | --- |
| **AAL Analitica (Integrale esatto)** | **2,396 B€** | Calcolo deterministico su curve EP comunali |
| **AAL Simulata Monte Carlo ($N = 100.000$)** | **2,416 B€** | Scarto relativo vs. analitica pari allo **0,84%** |
| **PML $\text{VaR}_{99,0\%}$ ($T_r = 100$ anni)** | **28,26 B€** | Soglia standard per trattati riassicurativi |
| **PML $\text{VaR}_{99,5\%}$ Solvency II ($T_r = 200$ anni)** | **37,52 B€** | Requisito di capitale SCR al 99,5% |
| **$\text{TVaR}_{99,5\%}$ (Expected Shortfall)** | **51,26 B€** | Perdita media condizionata oltre il 99,5° percentile |
| **Somma $\text{VaR}_{99,5\%}$ Standalone** | **102,16 B€** | Somma dei $\text{VaR}$ individuali senza diversificazione |
| **Beneficio di Diversificazione Spaziale** | **63,3%** | Riduzione del capitale grazie alla decorrelazione tra bacini |

La discrepanza dello **0,84%** tra AAL analitica ($2,396\text{ B€}$) e AAL simulata ($2,416\text{ B€}$) conferma la stabilità numerica del generatore stocastico anche su un portafoglio reale ad alta dimensionalità e forte asimmetria.

### 3.2 Curva di Eccedenza delle Perdite (EP Curve Aggregata)

| Tempo di Ritorno ($T_r$, anni) | Probabilità di Eccedenza (AEP) | Livello di Confidenza | PML Aggregata (B€) | $\text{TVaR}$ Condizionato (B€) |
| --- | --- | --- | --- | --- |
| 10 | 10,00% | 90,00% | 6,16 | 15,02 |
| 20 | 5,00% | 95,00% | 11,02 | 21,85 |
| 25 | 4,00% | 96,00% | 12,90 | 24,33 |
| 50 | 2,00% | 98,00% | 19,99 | 32,71 |
| 100 | 1,00% | 99,00% | 28,26 | 41,83 |
| 150 | 0,67% | 99,33% | 33,83 | 47,32 |
| **200 (Solvency II)** | **0,50%** | **99,50%** | **37,52** | **51,26** |
| 250 | 0,40% | 99,60% | 40,72 | 54,28 |
| 500 | 0,20% | 99,80% | 50,63 | 63,66 |

---

## 4. Allocazione di Euler e Concentrazione Spaziale di Coda

Per attribuire in modo coerente e additivo il capitale di coda ai singoli bacini idrografici e comuni, applichiamo il principio di allocazione di Euler al $\text{TVaR}_{99,5\%}$:

$$\text{Euler-TVaR}_{99,5\%}(b) = \mathbb{E}\left[ L_b \,\middle\vert{}\, L \ge \text{VaR}_{99,5\%}(L) \right], \qquad \sum_{b=1}^{44} \text{Euler-TVaR}_{99,5\%}(b) = \text{TVaR}_{99,5\%}(L)$$

Definiamo inoltre il **Tail Concentration Index** ($\text{TCI}_b$) come rapporto tra la quota di capitale di coda allocato e la quota di perdita attesa:

$$\text{TCI}_b = \frac{\text{Share}_{\text{TVaR}_{99,5\%}}(b)}{\text{Share}_{\text{AAL}}(b)}$$

Un valore $\text{TCI}_b > 1$ indica che il bacino contribuisce al rischio estremo di sistema in misura più che proporzionale rispetto alla sua perdita media annua; pertanto, un pricing basato esclusivamente sull'AAL sottostima sistematicamente il costo del capitale assorbito.

| Rank | Bacino (`pfaf_id`) | Area Geografica Principale | Comuni | Valore Esposto (B€) | AAL (M€) | Quota AAL (%) | Euler $\text{TVaR}_{99,5\%}$ (B€) | Quota $\text{TVaR}$ (%) | $\text{TCI}$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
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

* **Iper-concentrazione di coda:** i primi **10 bacini** (su 44) assorbono il **73,54%** del $\text{TVaR}_{99,5\%}$ nazionale ($37,69\text{ B€}$ su $51,26\text{ B€}$), e i soli primi tre bacini (`215008`, `214091`, `215009`) concentrano il **37,08%** ($19,01\text{ B€}$).
* **Penalità di concentrazione ($\text{TCI} = 1,32$):** nei bacini dell'Arno (`215008`) e dell'Alto Po (`214061`), la co-occorrenza spaziale degli asset ad alto valore amplifica la coda del $+32\%$ rispetto alla perdita attesa. A livello comunale, i primi cinque centri per contributo al $\text{TVaR}_{99,5\%}$ risultano **Firenze** ($1,89\text{ B€}$), **Genova** ($1,41\text{ B€}$), **Roma** ($1,08\text{ B€}$), **Rimini** ($1,04\text{ B€}$) e **Venezia** ($0,97\text{ B€}$).
* **Effetto di dispersione spaziale ($\text{TCI} = 0,77$):** il macro-bacino padano `215001` (785 comuni, $221,8\text{ B€}$ di esposizione) presenta la quarta AAL nazionale, ma scende al settimo posto per capitale di coda perché la vasta estensione territoriale attenua la sincronia delle piene simultanee.

---

## 5. Stress Test Non-Stazionario e Rischio Compound

Il modulo climatico rilassa l'ipotesi di stazionarietà modificando sia la frequenza degli eventi estremi ($\lambda_{\text{freq}}$) sia la severità idraulica attraverso uno shock composto: un'anomalia negativa dello *Standardized Precipitation Index* ($\Delta \text{SPI} < 0$, suolo essiccato e compattato) riduce la permeabilità del terreno ($\beta_{\text{suolo}}$), aumentando il deflusso superficiale in occasione di precipitazioni intense.

| Scenario Climatico | AAL Nazionale (B€) | $\Delta$ AAL vs. Baseline | PML $\text{VaR}_{99,5\%}$ (B€) | $\Delta \text{VaR}_{99,5\%}$ | $\text{TVaR}_{99,5\%}$ (B€) | $\Delta \text{TVaR}_{99,5\%}$ |
| --- | --- | --- | --- | --- | --- | --- |
| **1. Baseline Stazionario** | 2,43 | — | 37,69 | — | 52,33 | — |
| **2. SSP2-4.5 Solo Non-Stazionario** | 3,88 | +59,4% | 45,66 | +21,2% | 60,19 | +15,0% |
| **3. SSP2-4.5 Non-Stazionario + Compound** | 3,94 | +62,0% | 46,72 | +24,0% | 61,37 | +17,3% |
| **4. SSP5-8.5 Non-Stazionario + Compound** | **5,97** | **+145,5%** | **54,99** | **+45,9%** | **69,62** | **+33,0%** |

L'interazione *compound* tra siccità antecedente e precipitazione intensa produce una non-linearità marcata: sotto lo scenario **SSP5-8.5 + Compound**, la perdita attesa annua aumenta di quasi due volte e mezza ($+145,5\%$, da $2,43\text{ B€}$ a $5,97\text{ B€}$) e il requisito di capitale Solvency II ($\text{VaR}_{99,5\%}$) sale di **$17,30\text{ B€}$** ($+45,9\%$).

---

## 6. Architettura di Risk Layering Pubblico-Privato (PPP)

Per valutare la sostenibilità finanziaria dello schema CatNat nazionale, la distribuzione delle perdite simulate è stata scomposta su una struttura a tre livelli calibrata su scala macroeconomica: una **ritenzione aggregata delle imprese** (franchigie e scoperti) fissata a $2,00\text{ B€}$, una **capacità assicurativa/riassicurativa privata (Cat XL)** pari a $15,00\text{ B€}$ in eccesso a $2,00\text{ B€}$, e un **backstop pubblico (Stato / SACE)** per le perdite catastrofali eccedenti $17,00\text{ B€}$.

| Layer di Trasferimento del Rischio | Intervallo di Perdita (B€) | AAL Assorbita (B€) | Quota AAL (%) | $\text{VaR}_{99,5\%}$ Assorbito (B€) | Quota $\text{VaR}_{99,5\%}$ (%) |
| --- | --- | --- | --- | --- | --- |
| **1. Ritenzione Imprese** | $0,00 \text{ – } 2,00$ | 0,865 | 35,81% | 2,00 | 5,33% |
| **2. Mercato Privato (Cat XL)** | $2,00 \text{ – } 17,00$ | 1,228 | 50,81% | 15,00 | 39,97% |
| **3. Backstop Pubblico (Stato)** | $> 17,00$ | 0,323 | 13,38% | **20,52** | **54,70%** |
| **Totale Sistema Nazionale** | **Intera distribuzione** | **2,416** | **100,00%** | **37,52** | **100,00%** |

I numeri evidenziano una netta asimmetria funzionale tra frequenza e coda:

* Il **settore privato** (imprese tramite ritenzione + assicuratori/riassicuratori tramite layer Cat XL) assorbe l'**86,62%** della perdita attesa annua ($2,093\text{ B€}$ su $2,416\text{ B€}$), gestendo in modo efficiente la sinistralità ordinaria e medio-grave.
* Il **backstop pubblico** interviene solo per il **13,38%** della perdita attesa ($323,2\text{ M€}$), ma assorbe il **54,70%** ($20,52\text{ B€}$) dello shock estremo al 99,5° percentile. Senza una garanzia pubblica di ultima istanza sulle code estreme, la capacità privata necessaria per coprire l'intero SCR nazionale risulterebbe economicamente proibitiva.

---

## 7. Limiti Metodologici, Dati e Perimetro Professionale

Una valutazione quantitativa rigorosa richiede di esplicitare con chiarezza sia i confini tecnici del modello sia il perimetro regolamentare e deontologico entro cui l'analisi si colloca.

### 7.1 Limiti dei Dati e Ipotesi Semplificatrici

* **Omogeneità della proxy economica:** l'esposizione comunale è stimata applicando un valore medio uniforme di $450.000\text{ €}$ per unità locale censita. Nei portafogli reali, la distribuzione del valore tra grandi impianti industriali, PMI e micro-imprese presenta una forte asimmetria destra (coda paretiana) e una diversa vulnerabilità settoriale (ATECO) tra fabbricati, macchinari e merci.
* **Assenza di condizioni contrattuali micro-assicurative:** le simulazioni nazionali stimano la perdita lorda al suolo (*ground-up loss*) prima dell'applicazione di sottolimiti per sinistro, franchigie percentuali per polizza, clausole di coassicurazione e limiti aggregati di indennizzo previsti dalla normativa CatNat.
* **Aggregazione spaziale tramite centroidi comunali:** l'associazione tra comuni e bacini HydroBASINS (`pfaf_id`) avviene tramite il centroide geometrico del confine amministrativo. Nei comuni costieri o lagunari complessi (es. Venezia, `027042`), il centroide può cadere marginalmente al di fuori del poligono idrografico terrestre: il modulo `national_etl.py` applica il *nearest-basin fallback* entro 0,25° per eliminare i bacini UNMAPPED.
* **Calibrazione parametrica del moltiplicatore *compound*:** l'elasticità del deflusso rispetto al deficit di umidità del suolo ($\beta_{\text{suolo}}$) è calibrata su letteratura idrologica e testata in analisi di sensitività, ma richiede una validazione empirica su serie storiche di sinistri liquidati per singola area pedologica.

### 7.2 Perimetro Professionale e Riserve di Legge

* **Distinzione tra ricerca quantitativa e atti riservati:** ai sensi della Legge n. 194/1942 e della normativa di vigilanza assicurativa (Codice delle Assicurazioni Private e regime Solvency II), l'assunzione della responsabilità della Funzione Attuariale, la certificazione delle riserve tecniche, il parere sulla politica di sottoscrizione e sugli accordi di riassicurazione, nonché la validazione dei modelli interni regolamentari sono **prerogative esclusive degli attuari iscritti all'Albo Professionale (Sezione A)**.
* **Finalità del presente studio:** elaborato dall'autore in qualità di *Dottore in Scienze Statistiche ed Attuariali (LM-83)* e ricercatore indipendente di metodi quantitativi per la gestione del rischio, questo paper ha natura esclusivamente scientifica, metodologica e di *policy analysis*. Ogni impiego operativo dei modelli o del codice sorgente associato in ambito assicurativo, riassicurativo o finanziario richiede la preventiva validazione e sottoscrizione da parte di un attuario abilitato e degli organi di controllo competenti.

---

L'evidenza empirica raccolta sui 7.516 comuni italiani dimostra che l'integrazione tra dati istituzionali pubblici (ISPRA, ISTAT), modelli idrologici globali (WRI Aqueduct) e tecniche attuariali di allocazione del capitale (copule a code pesanti, scomposizione di Euler) consente di misurare con precisione sia l'esposizione aggregata del sistema produttivo sia le criticità strutturali delle mappe statiche. Il superamento del punto cieco rappresentato dai 2.342 comuni "Fuori fascia" e l'incorporazione della non-stazionarietà climatica costituiscono i due passaggi tecnici indispensabili per rendere sostenibile, nel lungo periodo, il partenariato pubblico-privato contro le catastrofi naturali in Italia.

---

## Appendice — Riproducibilità CI (benchmark sintetico)

I risultati nazionali di cui sopra provengono dalla run L1 reale (`water-risk --national-real`, vedi README §9). Per la CI e la validazione continua del motore resta il **benchmark sintetico riproducibile** (800 asset, 15 bacini, 100k MC, seed 42): convergenza AAL MC vs analitica 0,46%, piena allocazione Euler (scarto ~1e-7 €), 48 test automatici. Vedi `notebooks/00_reproduce_paper.ipynb` (badge Open in Colab nel README).
