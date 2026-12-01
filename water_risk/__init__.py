"""Quantitative water-risk monitoring pipeline."""

from water_risk.config import (
    AEP_GRID_ASC,
    CRONIC_WEIGHTS,
    DEPTH_GRID,
    DEPTH_MATRIX_M,
    FLOOR_ALPHA,
    ISPRA_H_SCORES,
    JRC_CURVES_EU,
    RETURN_PERIODS,
    W_ACUTO,
    W_CRONICO,
)
from water_risk.scoring import composite_water_risk_score
from water_risk.damage import damage_ratio
from water_risk.aal import compute_asset_aal, compute_portfolio_aal
from water_risk.montecarlo import (
    build_ep_losses_matrix,
    run_portfolio_mc,
    portfolio_metrics,
    export_ep_curve,
    sensitivity_analysis,
)
from water_risk.euler import compute_euler_allocation
from water_risk.scenarios import (
    SCENARIOS,
    build_ep_matrix_for_depth_mult,
    run_compound_mc,
    run_climate_stress_test,
)

__all__ = [
    "AEP_GRID_ASC",
    "CRONIC_WEIGHTS",
    "DEPTH_GRID",
    "DEPTH_MATRIX_M",
    "FLOOR_ALPHA",
    "ISPRA_H_SCORES",
    "JRC_CURVES_EU",
    "RETURN_PERIODS",
    "W_ACUTO",
    "W_CRONICO",
    "composite_water_risk_score",
    "damage_ratio",
    "compute_asset_aal",
    "compute_portfolio_aal",
    "build_ep_losses_matrix",
    "run_portfolio_mc",
    "portfolio_metrics",
    "export_ep_curve",
    "sensitivity_analysis",
    "compute_euler_allocation",
    "SCENARIOS",
    "build_ep_matrix_for_depth_mult",
    "run_compound_mc",
    "run_climate_stress_test",
]

__version__ = "0.1.0"
