"""Portafoglio benchmark italiano: 500-1000 asset su 10-15 bacini reali.

I bacini sono quelli chiave d'Italia (Pianura Padana, Veneto, Toscana,
Lazio, Campania, Puglia, Sicilia). Coordinate approssimative del baricentro
del bacino, score Aqueduct realistici per macro-area, classe ISPRA con
esposizione alluvionale differenziata (es. Pianura Padana alta).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# basin_id, nome, lat, lon baricentro, (bws, drr, gtd) score Aqueduct, quota asset P3/P2/P1/FUORI
_BASINS = [
    ("po_ovest", "Po occidentale (Piemonte/Lombardia)", 45.2, 8.0, 3.2, 2.8, 2.5, (0.30, 0.30, 0.25, 0.15)),
    ("po_est", "Po orientale (Emilia-Romagna)", 44.8, 11.3, 3.6, 3.0, 2.8, (0.35, 0.30, 0.20, 0.15)),
    ("adige", "Adige (Veneto/Trentino)", 45.5, 11.3, 2.6, 2.2, 1.9, (0.20, 0.30, 0.30, 0.20)),
    ("piave", "Piave (Veneto)", 45.8, 12.3, 2.4, 2.0, 1.7, (0.25, 0.30, 0.25, 0.20)),
    ("brenta", "Brenta (Veneto)", 45.6, 11.7, 2.8, 2.3, 2.0, (0.25, 0.30, 0.25, 0.20)),
    ("tevere", "Tevere (Lazio/Umbria)", 42.3, 12.5, 3.6, 3.1, 3.0, (0.25, 0.30, 0.25, 0.20)),
    ("arno", "Arno (Toscana)", 43.7, 11.0, 3.4, 3.0, 2.6, (0.30, 0.30, 0.25, 0.15)),
    ("volturno", "Volturno (Campania)", 41.3, 14.2, 3.3, 3.0, 2.8, (0.30, 0.30, 0.25, 0.15)),
    ("sele_sarno", "Sele/Sarno (Campania)", 40.6, 14.9, 3.5, 3.2, 3.0, (0.35, 0.30, 0.20, 0.15)),
    ("ofanto", "Ofanto (Puglia/Basilicata)", 41.2, 15.6, 3.8, 3.5, 3.3, (0.20, 0.30, 0.30, 0.20)),
    ("bradano_basento", "Bradano-Basento (Puglia/Basilicata)", 40.5, 16.3, 3.9, 3.6, 3.4, (0.15, 0.30, 0.35, 0.20)),
    ("simeto", "Simeto (Sicilia orientale)", 37.4, 14.7, 4.1, 3.9, 3.8, (0.20, 0.30, 0.30, 0.20)),
    ("alcantara", "Alcantara (Sicilia orientale)", 37.9, 15.1, 3.4, 3.1, 2.9, (0.25, 0.30, 0.30, 0.15)),
    ("catania_sud", "Area Catania (Sicilia)", 37.5, 15.1, 4.2, 4.0, 3.9, (0.30, 0.30, 0.25, 0.15)),
    ("sud_sicilia", "Sicilia meridionale", 37.0, 13.8, 4.0, 3.8, 3.7, (0.15, 0.30, 0.35, 0.20)),
]

_CLASSES = ["industrial", "commercial", "residential", "agriculture"]


def generate_benchmark_portfolio(n_assets: int = 800, seed: int = 42) -> pd.DataFrame:
    """Portafoglio benchmark: asset distribuiti sui bacini italiani reali.

    Colonne: asset_id, pfaf_id, nome_bacino, lat, lon, classe_ispra,
    pct_p3/p2/p1 (quote nette %), score Aqueduct, vulnerabilita, asset_class,
    asset_value_eur, soil_beta, water_intensity (m3 per 1000 EUR di fatturato).
    """
    rng = np.random.default_rng(seed)
    n_basins = len(_BASINS)
    basin_idx = rng.integers(0, n_basins, size=n_assets)

    rows = []
    for i in range(n_assets):
        bid, nome, blat, blon, bws, drr, gtd, probs = _BASINS[basin_idx[i]]
        classe = rng.choice(["P3", "P2", "P1", "FUORI_FASCIA"], p=probs)
        if classe == "P3":
            p3, p2, p1 = rng.uniform(30, 80), rng.uniform(10, 30), rng.uniform(0, 15)
        elif classe == "P2":
            p3, p2, p1 = 0.0, rng.uniform(40, 80), rng.uniform(10, 30)
        elif classe == "P1":
            p3, p2, p1 = 0.0, 0.0, rng.uniform(50, 90)
        else:
            p3, p2, p1 = 0.0, 0.0, 0.0
        tot = p3 + p2 + p1
        if tot > 100.0:
            p3, p2, p1 = p3 / tot * 100.0, p2 / tot * 100.0, p1 / tot * 100.0
        p1 = min(p1, max(0.0, 100.0 - p3 - p2))

        asset_class = _CLASSES[i % len(_CLASSES)]
        water_intensity = {
            "industrial": rng.uniform(8, 60),
            "commercial": rng.uniform(0.5, 3),
            "residential": rng.uniform(0.2, 1),
            "agriculture": rng.uniform(150, 600),
        }[asset_class]

        rows.append(
            {
                "asset_id": f"IT-{i + 1:05d}",
                "pfaf_id": bid,
                "nome_bacino": nome,
                "lat": round(blat + rng.normal(0, 0.25), 4),
                "lon": round(blon + rng.normal(0, 0.35), 4),
                "classe_ispra": classe,
                "pct_p3": round(p3, 1),
                "pct_p2": round(p2, 1),
                "pct_p1": round(p1, 1),
                "bws_score": round(max(0.0, min(5.0, bws + rng.normal(0, 0.2))), 2),
                "drr_score": round(max(0.0, min(5.0, drr + rng.normal(0, 0.2))), 2),
                "gtd_score": round(max(0.0, min(5.0, gtd + rng.normal(0, 0.2))), 2),
                "vulnerabilita": round(float(rng.uniform(0.7, 1.4)), 2),
                "asset_class": asset_class,
                "asset_value_eur": round(float(rng.uniform(2e6, 50e6)), 2),
                "soil_beta": round(float(rng.choice([0.15, 0.25, 0.35])), 2),
                "water_intensity_m3_per_kEUR": round(water_intensity, 2),
            }
        )
    return pd.DataFrame(rows)
