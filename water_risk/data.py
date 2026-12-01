"""Generazione di un portafoglio asset di esempio (senza dipendenze geospaziali esterne).

In produzione gli asset llegan dopo lo spatial join DuckDB (ISPRA P1/P2/P3 +
HydroBASINS Aqueduct); qui si genera un portafoglio sintetico ma realistico.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

_BASINS = {
    "po": {"bws": 3.2, "drr": 2.8, "gtd": 2.5},
    "adige": {"bws": 2.8, "drr": 2.4, "gtd": 2.0},
    "tevere": {"bws": 3.6, "drr": 3.1, "gtd": 3.0},
    "arno": {"bws": 3.4, "drr": 3.0, "gtd": 2.6},
    "tevere_sud": {"bws": 3.9, "drr": 3.4, "gtd": 3.2},
}

_CLASSES = ["industrial", "commercial", "residential", "agriculture"]


def generate_sample_portfolio(n_assets: int = 60, seed: int = 42) -> pd.DataFrame:
    """Portafoglio sintetico: asset puntuali con classe ISPRA, quote % e score Aqueduct."""
    rng = np.random.default_rng(seed)
    basin_names = list(_BASINS.keys())

    rows = []
    for i in range(n_assets):
        basin = basin_names[i % len(basin_names)]
        b = _BASINS[basin]
        classe = rng.choice(["P3", "P2", "P1", "FUORI_FASCIA"], p=[0.25, 0.30, 0.25, 0.20])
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
        rows.append(
            {
                "asset_id": f"ASSET-{i + 1:04d}",
                "pfaf_id": basin,
                "classe_ispra": classe,
                "pct_p3": round(p3, 1),
                "pct_p2": round(p2, 1),
                "pct_p1": round(p1, 1),
                "bws_score": round(b["bws"] + rng.normal(0, 0.2), 2),
                "drr_score": round(b["drr"] + rng.normal(0, 0.2), 2),
                "gtd_score": round(b["gtd"] + rng.normal(0, 0.2), 2),
                "vulnerabilita": round(float(rng.uniform(0.7, 1.4)), 2),
                "asset_class": _CLASSES[i % len(_CLASSES)],
                "asset_value_eur": round(float(rng.uniform(2e6, 50e6)), 2),
                "soil_beta": round(float(rng.choice([0.15, 0.25, 0.35])), 2),
            }
        )
    return pd.DataFrame(rows)
