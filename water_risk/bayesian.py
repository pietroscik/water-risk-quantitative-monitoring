"""Aggiornamento Bayesiano della pericolosita': Prior (ISPRA+TWI) + Likelihood (SAR).

Idea: la mappa ufficiale ISPRA e' il prior; gli allagamenti osservati da
satellite (Copernicus EMS / Sentinel-1 SAR) sono la likelihood. Un'area
"Fuori fascia" con k allagamenti osservati in n anni non ha AEP ~ 0, ma una
frequenza empirica (posterior) che entra nella curva EP.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from water_risk.config import ISPRA_H_SCORES

# AEP a priori per classe ISPRA (dal tempo di ritorno proxy)
PRIOR_AEP = {"P3": 1.0 / 35.0, "P2": 1.0 / 150.0, "P1": 1.0 / 400.0, "FUORI_FASCIA": 0.0}


def posterior_aep_beta_binomial(k_events: int, n_years: int, prior_aep: float,
                                prior_strength: float = 10.0) -> float:
    """Posterior Beta-Binomiale sull'AEP.

    Prior Beta(a, b) centrato su prior_aep con strength totale `prior_strength`
    (quanti "anni virtuali" pesa la mappa ufficiale). Likelihood: k eventi
    osservati in n anni. Il posterior mean della frequenza e' la nuova AEP.
    """
    if n_years <= 0:
        return prior_aep
    a = max(prior_aep, 1e-6) * prior_strength
    b = (1.0 - max(prior_aep, 1e-6)) * prior_strength
    return float((a + k_events) / (a + b + n_years))


def bayesian_hazard_update(
    df: pd.DataFrame,
    sar_events_col: str = "sar_flood_events_10y",
    sar_years_col: str = "sar_observation_years",
    prior_strength: float = 10.0,
) -> pd.DataFrame:
    """Aggiunge aep_prior, aep_posterior e classe_effettiva al DataFrame.

    Regola: se il posterior supera l'AEP della classe superiore, la classe
    effettiva viene alzata (override di underwriting).
    """
    out = df.copy()
    out["aep_prior"] = out["classe_ispra"].map(PRIOR_AEP).fillna(0.0)
    k = out.get(sar_events_col, pd.Series(0, index=out.index)).fillna(0).astype(int)
    n = out.get(sar_years_col, pd.Series(10, index=out.index)).fillna(10).astype(int)
    out["aep_posterior"] = [
        posterior_aep_beta_binomial(int(ki), int(ni), float(pi), prior_strength)
        for ki, ni, pi in zip(k, n, out["aep_prior"])
    ]
    thresholds = sorted(PRIOR_AEP.items(), key=lambda kv: kv[1])  # FUORI, P1, P2, P3
    def effective_class(aep: float) -> str:
        cls = "FUORI_FASCIA"
        for name, a in thresholds:
            if aep >= a - 1e-12:
                cls = name
        return cls
    # Regola conservativa di underwriting: il satellite puo' solo ALZARE la
    # classe di rischio (mai abbassarla per assenza di osservazioni).
    h_prior = out["classe_ispra"].map(ISPRA_H_SCORES).fillna(0.0)
    h_post_raw = out["aep_posterior"].map(effective_class).map(ISPRA_H_SCORES).fillna(0.0)
    out["h_prior"] = h_prior
    out["h_posterior"] = np.maximum(h_prior, h_post_raw)
    score_to_class = {v: k for k, v in ISPRA_H_SCORES.items()}
    out["classe_effettiva"] = out["h_posterior"].map(score_to_class)
    out["sar_override"] = out["classe_effettiva"] != out["classe_ispra"]
    return out
