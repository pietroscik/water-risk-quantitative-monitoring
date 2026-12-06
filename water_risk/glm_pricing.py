"""Benchmark tariffario GLM (Tweedie + Two-Part Hurdle) per il premio CatNat.

Contesto normativo: Legge 213/2023 (obbligo CatNat imprese) e D.M. 18/2025.
Il modulo stima il premio puro atteso per comune come AAL/exposure con:
(a) GLM Tweedie (var_power=1.55, link log, offset=log(exposure)) sull'intero
    portafoglio — modello frequency-severity continuo;
(b) Two-Part Hurdle: Logit per P(AAL>0) + Gamma (link log) ponderato
    sull'esposizione per i comuni con AAL>0.
Ritorna relativita' exp(beta) con IC 95% e p-value, devianza spiegata D^2,
dispersione phi-hat e indice di Gini (curva di Lorenz ponderata).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def diagnostics_frame(res: dict) -> "pd.DataFrame":
    """DataFrame diagnostiche (persistente in glm_diagnostiche.csv).

    Include logit_converged: se False, il Logit hurdle NON ha raggiunto la
    convergenza (quasi-separazione dei dati reali) e va documentato come
    limite diagnostico — il modello di pricing principale resta il Tweedie.
    """
    import pandas as pd

    conv = bool(res.get("logit_converged", False))
    return pd.DataFrame([{
        "deviance_explained": res["deviance_explained"],
        "dispersion_phi": res["dispersion_phi"],
        "gini_index": res["gini_index"],
        "n_obs": res["n_obs"],
        "n_active": int(res.get("n_active", 0)),
        "logit_converged": int(conv),
        "nota": "" if conv else "Logit hurdle non convergente (quasi-separazione); Tweedie convergente",
    }])


def _gini_index(y: np.ndarray, w: np.ndarray | None = None) -> float:
    """Indice di Gini su curva di Lorenz (ponderata se w fornita)."""
    y = np.asarray(y, dtype=float)
    w = np.ones_like(y) if w is None else np.asarray(w, dtype=float)
    order = np.argsort(y)
    y, w = y[order], w[order]
    cw = np.cumsum(w)
    cy = np.cumsum(y * w)
    if cy[-1] <= 0:
        return 0.0
    lorenz = cy / cy[-1]
    x = cw / cw[-1]
    return float(1.0 - 2.0 * np.trapezoid(lorenz, x))


def fit_actuarial_glm(
    df: pd.DataFrame,
    var_power: float = 1.55,
    exposure_col: str = "asset_value_eur",
    target_col: str = "aal_eur",
    covariates: list[str] | None = None,
) -> dict:
    """Fit GLM Tweedie + Hurdle e ritorna un dict con risultati e diagnostiche."""
    import statsmodels.api as sm
    from statsmodels.stats.outliers_influence import variance_inflation_factor  # noqa: F401

    if covariates is None:
        covariates = [c for c in ["pct_p3", "pct_p2", "pct_p1", "bws_score", "drr_score", "gtd_score"]
                      if c in df.columns]
    # escludi covariate costanti
    covariates = [c for c in covariates if df[c].nunique() > 1]

    d = df.dropna(subset=[exposure_col, target_col] + covariates).copy()
    d = d[d[exposure_col] > 0]
    exposure = d[exposure_col].astype(float).to_numpy()
    y = d[target_col].astype(float).to_numpy()
    X = sm.add_constant(d[covariates].astype(float))
    offset = np.log(exposure)

    # (a) Tweedie
    fam = sm.families.Tweedie(var_power=var_power, link=sm.families.links.Log())
    glm = sm.GLM(y, X, family=fam, offset=offset).fit()
    d2 = float(1.0 - glm.deviance / glm.null_deviance) if glm.null_deviance > 0 else 0.0
    phi = float(glm.deviance / glm.df_resid) if glm.df_resid > 0 else np.nan

    ci = glm.conf_int()
    table = pd.DataFrame({
        "coef": glm.params,
        "relativity": np.exp(glm.params),
        "ci_low": np.exp(ci[0]),
        "ci_high": np.exp(ci[1]),
        "p_value": glm.pvalues,
    })

    # (b) Two-part hurdle
    active = y > 0
    # maxiter alzato a 200: a default 35 l'ottimizzazione non convergeva sui dati reali
    # (ConvergenceWarning); il flag di convergenza e' esposto nei diagnostici
    logit = sm.Logit(active.astype(int), X).fit(disp=0, maxiter=200)
    pos = d[active]
    Xp = sm.add_constant(pos[covariates].astype(float))
    gamma = sm.GLM(pos[target_col].astype(float), Xp,
                   family=sm.families.Gamma(link=sm.families.links.Log()),
                   offset=np.log(pos[exposure_col].astype(float)),
                   freq_weights=pos[exposure_col].astype(float)).fit()

    # Gini sul premio puro previsto (Tweedie)
    prem_puro = glm.fittedvalues / exposure
    gini = _gini_index(prem_puro.to_numpy(), exposure)

    return {
        "tweedie": glm,
        "hurdle_logit": logit,
        "hurdle_gamma": gamma,
        "relativity_table": table,
        "deviance_explained": d2,
        "dispersion_phi": phi,
        "gini_index": gini,
        "n_obs": int(len(d)),
        "logit_converged": bool(logit.mle_retvals.get("converged", False)),
        "n_active": int(active.sum()),
        "n_active": int(active.sum()),
        "covariates": covariates,
    }
