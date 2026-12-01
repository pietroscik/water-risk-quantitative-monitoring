import numpy as np
import pandas as pd

from water_risk.config import FLOOR_ALPHA, W_ACUTO, W_CRONICO
from water_risk.scoring import (
    chronic_wri_score,
    composite_water_risk_score,
    score_portfolio,
)


def test_chronic_wri_score_weights_sum_to_one():
    assert chronic_wri_score(5.0, 5.0, 5.0) == 5.0
    assert chronic_wri_score(0.0, 0.0, 0.0) == 0.0


def test_floor_non_compensativo():
    # Asset in P3 con bacino a basso stress cronico: lo score non viene "annacquato"
    score = composite_water_risk_score(h_ispra=5.0, c_wri=0.0, v_asset=1.0)
    assert score == min(5.0, 1.0 * max(W_ACUTO * 5.0, FLOOR_ALPHA * 5.0))
    assert score >= FLOOR_ALPHA * 5.0


def test_score_capped_at_5_and_vulnerability_scales():
    assert composite_water_risk_score(5.0, 5.0, v_asset=1.5) == 5.0
    low = composite_water_risk_score(1.0, 1.0, v_asset=0.5)
    high = composite_water_risk_score(1.0, 1.0, v_asset=1.5)
    assert high > low


def test_score_portfolio_columns():
    df = pd.DataFrame(
        {
            "asset_id": ["A", "B"],
            "classe_ispra": ["P3", "FUORI_FASCIA"],
            "bws_score": [4.0, 1.0],
            "drr_score": [3.0, 1.0],
            "gtd_score": [2.0, 1.0],
        }
    )
    out = score_portfolio(df)
    assert "water_risk_score" in out.columns
    assert out.loc[0, "h_ispra"] == 5.0
    assert out.loc[1, "h_ispra"] == 0.0
    assert (out["water_risk_score"] >= 0).all() and (out["water_risk_score"] <= 5).all()
    assert np.isclose(W_ACUTO + W_CRONICO, 1.0)
