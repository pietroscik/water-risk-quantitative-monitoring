# Guida all'identificazione dei water risk — nota di reference

*Documento di riferimento del progetto — ricerca quantitative & attuariale, Dottore in Scienze Statistiche ed Attuariali (pietroscik).*

Riepilogo della guida operativa (43 pagine) che questo repository implementa. Il PDF di origine è la *Guida all'identificazione dei water risk* (conversazione Gemini esportata).

## 1. Tassonomia

Tre categorie: **fisico-quantità** (stress idrico cronico, siccità, alluvioni), **fisico-qualità** (inquinamento, intrusione salina, temperatura), **normativo-reputazionale** (concessioni, tariffe, sanzioni, conflicts community).

## 2. Metodologia in 4 fasi

1. Mappatura a livello di bacino (watershed approach, non confini amministrativi)
2. Screening geospaziale multi-hazard: WRI Aqueduct + WWF Water Risk Filter + ISPRA P1/P2/P3 + piezometrie
3. Analisi di vulnerabilità e dipendenza operativa (fabbisogno per unità di output, tempo di resistenza)
4. Valutazione prospettica con scenari IPCC SSP2-4.5 / SSP5-8.5 al 2030 e 2050

## 3. Pipeline ETL geospaziale (DuckDB Spatial)

- **Scale mismatch**: ISPRA in poligoni 1:10.000–1:25.000 vs Aqueduct su sottobacini HydroBASINS Pfafstetter 6 → dimensioni ortogonali
- **CRS**: EPSG:32632/3035 per aree/buffer, EPSG:4326 per point-in-polygon; `ST_Transform` esplicito, `ST_MakeValid` sui poligoni PAI
- **Spatial join ISPRA**: worst-case (P3 prevale su P2/P1) per asset puntuali; per poligoni, quote di area mutualmente esclusive (P3 ⊂ P2 ⊂ P1 → sottrazione delle classi superiori)
- **Spatial join Aqueduct**: su centroide per asset poligonali; score cronico `C_WRI = 0.5·bws + 0.3·drr + 0.2·gtd`
- **No doppia conta**: ISPRA come baseline del rischio acuto locale; Aqueduct per il cronico e come moltiplicatore prospettico sugli scenari IPCC
- **Componente pluviale**: TWI da DTM (pysheds + rasterio), 90° percentile dentro il poligono, normalizzato [4,18]→[0,5], peso 0.80 nel termine acuto

## 4. Scoring composito non compensativo

$$R_{tot} = \min(5,\; V_{asset} \cdot \max(w_a H_{ISPRA} + w_c C_{WRI},\; \alpha H_{ISPRA}))$$

Mapping ISPRA: P3→5.0 (Tr 20–50), P2→3.5 (Tr 100–200), P1→1.5 (Tr 300–500). Default: `w_a=0.55`, `w_c=0.45`, `α=0.80`.

## 5. Strato attuariale

- **Curve di danno JRC Europa** (Huizinga et al., 2017) per classe d'uso (residential, commercial, industrial, agriculture)
- **Matrice dei tiranti proxy** per scenario (P3: 0.60 m; P2: 1.40/0.60 m; P1: 2.20/1.30/0.50 m), sostituibile con raster PAI reali
- **AAL** = area sotto la curva EP, integrazione trapezoidale su AEP [1/10, 1/35, 1/150, 1/400, 1/1000]
- **Monte Carlo**: copula Student-t gerarchica su pfaf_id (fattore macro ρ=0.15, bacino ρ=0.75, df=5), 100k simulazioni a batch, Common Random Numbers
- **Metriche**: AAL (analitica vs simulata), PML VaR 99.0/99.5% (Solvency II), TVaR 99.5%, beneficio di diversificazione vs somma dei VaR standalone
- **Allocazione Euler** sul TVaR 99.5% (two-pass CRN): `C_i = E[X_i | S ≥ VaR_99.5(S)]`, aggregazione per bacino con indice di concentrazione di coda
- **Stress test climatici**: compressione non stazionaria dei Tr (`AEP_proj = min(1, λ/T_r)`, λ=1.6 SSP2-4.5, λ=2.4 SSP5-8.5) + effetto compound siccità→alluvione (`d_eff = d_base·[1 + β·max(0, −SPI − τ)]`, τ=1.5, β=0.25 default) con regime-switching su SPI macro-regionale

## 6. Estensioni concettuali (dai post stakeholder ANRA / Crenca)

1. Aggiornamento Bayesiano ISPRA + satellite (Copernicus EMS / Sentinel-1 SAR) come prior/likelihood
2. Dualismo stock (alluvione, property damage) vs flusso (scarsità, business interruption)
3. Da poligono a grafo: CBI via connettività (accessi, fornitori, nodi logistici)
4. Non-stazionarietà dei Tr e effetto compound (implementati in `scenarios.py`)
5. Risk layering pubblico-privato (ritenzione / Cat XL / backstop estatal) e trigger parametrici da dato satellitare
