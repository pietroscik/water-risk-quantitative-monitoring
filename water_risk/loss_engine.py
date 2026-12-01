"""Loss engine bicomponente: shock di STOCK (alluvione) + shock di FLUSSO (scarsita'/BI).

L_tot = L_stock(tirante, valore asset) + L_flusso(deficit idrico, intensita'
idrica, margine operativo). Lo shock di flusso colpisce il conto economico
(Business Interruption da water utilization), non il patrimonio.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from water_risk.aal import scenario_losses

# Sensitivity del fermo impianto allo stress idrico cronico:
# giorni di fermo attesi per anno per punto di score oltre la soglia 3.0
DOWNTIME_DAYS_PER_SCORE = 2.0
STRESS_THRESHOLD = 3.0
# margine operativo giornaliero come frazione del valore asset (proxy)
DAILY_MARGIN_FRAC = 0.0008
# costo approvvigionamento idrico alternativo per m3 (EUR/m3)
ALT_WATER_COST_EUR_M3 = 2.5


def water_deficit_score(bws: float, drr: float) -> float:
    """Indice di deficit idrico [0,5] da stress (bws) e siccita' (drr)."""
    return float(0.6 * min(5.0, max(0.0, bws)) + 0.4 * min(5.0, max(0.0, drr)))


def business_interruption_loss(row: pd.Series) -> float:
    """Perdita annua attesa da scarsita' idrica (Business Interruption + OPEX).

   giorni_fermo = DOWNTIME_DAYS_PER_SCORE * max(0, deficit - STRESS_THRESHOLD)
    L_BI = giorni_fermo * daily_margin + water_intensity * fabbisogno * extra_cost
    """
    deficit = water_deficit_score(float(row["bws_score"]), float(row["drr_score"]))
    days = DOWNTIME_DAYS_PER_SCORE * max(0.0, deficit - STRESS_THRESHOLD)
    val = float(row["asset_value_eur"])
    daily_margin = DAILY_MARGIN_FRAC * val
    wi = float(row.get("water_intensity_m3_per_kEUR", 0.0))
    annual_water_m3 = wi * val / 1000.0
    alt_cost = annual_water_m3 * ALT_WATER_COST_EUR_M3 * max(0.0, deficit - STRESS_THRESHOLD) / 5.0
    return float(days * daily_margin + alt_cost)


def total_loss_engine(df: pd.DataFrame) -> pd.DataFrame:
    """Aggiunge a un DataFrame con pct_p*/asset_value/asset_class le perdite:

    loss_stock_* (da scenario_losses, alluvione) e loss_flow_eur (BI da scarsita').
    """
    out = df.copy()
    stock = df.apply(lambda r: scenario_losses(r), axis=1, result_type="expand")
    out["loss_stock_p3_eur"] = stock["P3"]
    out["loss_stock_p2_eur"] = stock["P2"]
    out["loss_stock_p1_eur"] = stock["P1"]
    out["loss_flow_eur"] = df.apply(business_interruption_loss, axis=1)
    out["loss_total_eur"] = out["loss_stock_p1_eur"] + out["loss_flow_eur"]
    return out
