import numpy as np
import pandas as pd

from water_risk.aal import (
    analytical_aal,
    asset_ep_curve,
    compute_asset_aal,
    compute_portfolio_aal,
    scenario_losses,
)
from water_risk.config import AEP_GRID_ASC, DEPTH_MATRIX_M
from water_risk.damage import damage_ratio


def _row(**overrides):
    base = dict(
        asset_id="A1",
        pfaf_id="po",
        asset_value_eur=10_000_000.0,
        asset_class="industrial",
        pct_p3=50.0,
        pct_p2=20.0,
        pct_p1=10.0,
    )
    base.update(overrides)
    return pd.Series(base)


def test_damage_ratio_monotonic_and_bounded():
    assert damage_ratio(0.0, "industrial") == 0.0
    assert damage_ratio(6.0, "industrial") == 1.0
    d = [damage_ratio(x, "residential") for x in np.linspace(0, 6, 25)]
    assert all(b >= a for a, b in zip(d, d[1:]))
    assert all(0.0 <= x <= 1.0 for x in d)


def test_damage_ratio_unknown_class_falls_back_to_industrial():
    assert damage_ratio(1.0, "sconosciuta") == damage_ratio(1.0, "industrial")


def test_scenario_losses_crescono_col_tempo_di_ritorno():
    losses = scenario_losses(_row())
    assert losses["P3"] <= losses["P2"] <= losses["P1"]


def test_scenario_losses_zero_exposure():
    losses = scenario_losses(_row(pct_p3=0.0, pct_p2=0.0, pct_p1=0.0))
    assert all(v == 0.0 for v in losses.values())


def test_aal_positive_and_below_max_loss():
    res = compute_asset_aal(_row())
    assert 0.0 < res["aal_eur"] < 10_000_000.0
    assert res["pure_rate_permille"] > 0.0
    assert res["loss_tr35_eur"] <= res["loss_tr150_eur"] <= res["loss_tr400_eur"]


def test_aal_matches_trapezoid_integration():
    row = _row()
    aep, ep_losses = asset_ep_curve(row)
    res = compute_asset_aal(row)
    assert np.isclose(res["aal_eur"], analytical_aal(aep, ep_losses), atol=0.01)


def test_portfolio_aal_adds_columns():
    df = pd.DataFrame([_row(asset_id="A1").to_dict(), _row(asset_id="A2", pct_p3=10.0).to_dict()])
    out = compute_portfolio_aal(df)
    for col in ["loss_tr35_eur", "loss_tr150_eur", "loss_tr400_eur", "aal_eur", "pure_rate_permille"]:
        assert col in out.columns
    assert out["aal_eur"].sum() > 0


def test_aep_grid_ascending():
    assert np.all(np.diff(AEP_GRID_ASC) > 0)
    assert len(DEPTH_MATRIX_M) == 3
