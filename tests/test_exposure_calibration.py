import numpy as np
import pandas as pd
import pytest

from water_risk.exposure_calibration import (
    compute_empirical_exposure,
    parse_asia_csv,
    parse_catasto_d_csv,
    parse_omi_csv,
)
from water_risk.settings import load_config


def test_config_has_exposure_calibration():
    cfg = load_config()["exposure_calibration"]
    assert cfg["fallback_value_per_unit_eur"] == 450_000.0
    assert "B_E_industria" in cfg["ateco_capital_stock_eur"]
    assert cfg["ateco_capital_stock_eur"]["B_E_industria"]["impianti"] > cfg["ateco_capital_stock_eur"]["A_agricoltura"]["impianti"]
    assert len(cfg["vulnerability_multiplier"]) == 5


@pytest.fixture
def asia_df():
    return pd.DataFrame({
        "pro_com_t": ["64007", "64007", "58091"],
        "branca": ["C", "G", "A"],
        "unita_locali": [10.0, 5.0, 20.0],
        "addetti": [300.0, 20.0, 40.0],
    })


def test_parsers(tmp_path):
    asia_csv = tmp_path / "asia.csv"
    asia_csv.write_text("pro_com,ateco_1,unita_locali,addetti\n64007,C,10,300\n")
    a = parse_asia_csv(str(asia_csv))
    assert a.iloc[0]["pro_com_t"] == "064007"  # zero-padding
    assert a.iloc[0]["branca"] == "C"

    omi_csv = tmp_path / "omi.csv"
    omi_csv.write_text("pro_com,eur_m2\n64007,2100\n")
    o = parse_omi_csv(str(omi_csv))
    assert o.iloc[0]["omi_eur_m2"] == 2100.0

    cat_csv = tmp_path / "cat.csv"
    cat_csv.write_text("pro_com,consistenza\n64007,500\n")
    c = parse_catasto_d_csv(str(cat_csv))
    assert c.iloc[0]["consistenza_d"] == 500.0


def test_fallback_offline_without_inputs():
    df = pd.DataFrame({"asset_id": ["064007"], "n_imprese_tot": [10.0]})
    out = compute_empirical_exposure(df)
    assert out.iloc[0]["asset_value_empirical_eur"] == 4_500_000.0
    assert out.iloc[0]["vulnerabilita_settoriale"] == 1.0
    assert out.iloc[0]["calibration_source"] == "fallback_uniform_450k"


def test_empirical_exposure_ateco_differentiation(asia_df):
    df = pd.DataFrame({"asset_id": ["064007", "058091"], "n_imprese_tot": [15.0, 20.0]})
    out = compute_empirical_exposure(df, asia_df=asia_df)
    row64007 = out[out["asset_id"] == "064007"].iloc[0]
    # 10 UL industria (900k) + 5 UL commercio (380k) = 11.9 M€
    assert row64007["asset_value_empirical_eur"] == pytest.approx(10 * 900_000 + 5 * 380_000, rel=1e-6)
    assert row64007["quota_manifattura_pct"] == pytest.approx(100 * 10 / 15, rel=1e-6)
    assert row64007["vulnerabilita_settoriale"] > 1.0  # mix industria/commercio
    assert out.iloc[0]["calibration_source"].startswith("empirical_istat_asia")


def test_omi_modulates_building_component(asia_df):
    omi = pd.DataFrame({"pro_com_t": ["064007"], "omi_eur_m2": 3000.0})  # 2x media nazionale
    df = pd.DataFrame({"asset_id": ["064007"], "n_imprese_tot": [15.0]})
    base = compute_empirical_exposure(df, asia_df=asia_df)
    with_omi = compute_empirical_exposure(df, asia_df=asia_df, omi_df=omi)
    # OMI alto -> fattore fabbricati x2 => valore sale (0.4 + 0.6*2 = 1.6)
    assert with_omi.iloc[0]["asset_value_empirical_eur"] == pytest.approx(base.iloc[0]["asset_value_empirical_eur"] * 1.6, rel=1e-6)


def test_catasto_d_raises_vulnerability(asia_df):
    cat = pd.DataFrame({"pro_com_t": ["064007"], "consistenza_d": [100.0]})
    df = pd.DataFrame({"asset_id": ["064007"], "n_imprese_tot": [15.0]})
    base = compute_empirical_exposure(df, asia_df=asia_df)
    with_cat = compute_empirical_exposure(df, asia_df=asia_df, catasto_d_df=cat)
    assert with_cat.iloc[0]["vulnerabilita_settoriale"] > base.iloc[0]["vulnerabilita_settoriale"]
