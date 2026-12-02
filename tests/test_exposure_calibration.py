import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from water_risk.exposure_calibration import (
    NUTS3_TO_ISTAT,
    compute_empirical_exposure,
    parse_catasto_2025,
    parse_istat_asia_sdmx,
    parse_omi_csv,
)
from water_risk.settings import load_config


def test_config_has_exposure_calibration():
    cfg = load_config()["exposure_calibration"]
    assert cfg["fallback_value_per_unit_eur"] == 450_000.0
    assert "B_E_industria" in cfg["ateco_capital_stock_eur"]
    assert cfg["ateco_capital_stock_eur"]["B_E_industria"]["impianti"] > cfg["ateco_capital_stock_eur"]["A_agricoltura"]["impianti"]
    assert len(cfg["vulnerability_multiplier"]) == 5


def test_nuts_mapping_anchors():
    assert NUTS3_TO_ISTAT["ITC11"] == "001"  # Torino
    assert NUTS3_TO_ISTAT["ITC44"] == "015"  # Milano
    assert len(NUTS3_TO_ISTAT) >= 100


def test_parse_omi_real_schema(tmp_path):
    # schema reale QI_20261_VALORI.csv: sep=';', latin-1, skiprows=1, decimal=','
    csv = (
        "header di prova\n"
        "Comune_ISTAT;Prov;Zona;Compr_min;Compr_max\n"
        "1001500;TO;Capannoni industriali;\"1.200,5\";\"1.800,5\"\n"
        "1001500;TO;Negozi;\"2.000,0\";\"3.000,0\"\n"
        "58091;RM;Uffici;\"1.500,0\";\"2.500,0\"\n"
    )
    f = tmp_path / "QI_20261_VALORI.csv"
    f.write_bytes(csv.encode("latin-1"))
    out = parse_omi_csv(str(f))
    row = out[out["asset_id"] == "001500"].iloc[0]
    assert row["omi_ind_eur_m2"] == pytest.approx((1200.5 + 1800.5) / 2)
    assert row["omi_com_eur_m2"] == pytest.approx(2500.0)
    assert row["omi_eur_m2"] == pytest.approx(((1200.5 + 1800.5) / 2 + 2500.0) / 2)
    assert out[out["asset_id"] == "058091"].iloc[0]["omi_eur_m2"] == pytest.approx(2000.0)


def _write_catasto_zip(tmp_path):
    grp_d = (
        "Area;Regione;Provincia;Cap;Categoria;UIU con rend;Totale_Rendita;UIU senza rend\n"
        "ITALIA;LAZIO;RM;cap;D01;10;50000;2\n"
        "ITALIA;LAZIO;RM;NonCap;D01;20;40000;5\n"
        "ITALIA;LAZIO;RM;cap;D07;5;30000;1\n"
    )
    grp_c = (
        "Area;Regione;Provincia;Cap;Categoria;Totale_UIU;Totale_Rendita;Totale_Consistenza_MQ\n"
        "ITALIA;LAZIO;RM;cap;C01;100;200000;8000\n"
        "ITALIA;LAZIO;RM;cap;C02;50;80000;3000\n"
    )
    z = tmp_path / "Tabelle2025.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("Tabelle2025/Gruppo_D.csv", grp_d)
        zf.writestr("Tabelle2025/Gruppo_C.csv", grp_c)
    return z


def test_parse_catasto_2025_zip(tmp_path):
    z = _write_catasto_zip(tmp_path)
    out = parse_catasto_2025(z)
    row = out[(out["Provincia"] == "RM") & (out["Cap"] == "cap")].iloc[0]
    assert row["catasto_d_intensity"] > 0
    # sup media commerciale: (8000/100 + 3000/50)/2 = (80+60)/2 = 70
    assert row["sup_mq_media_commerciale"] == pytest.approx(70.0)
    # cap vs non-cap: rendita D cap=80000, noncap=40000
    assert out["rendita_cap_noncap_ratio"].dropna().iloc[0] == pytest.approx(2.0)


def test_parse_catasto_2025_dir(tmp_path):
    z = _write_catasto_zip(tmp_path)
    import zipfile as zf
    with zf.ZipFile(z) as f:
        f.extractall(tmp_path / "tabelle")
    out = parse_catasto_2025(tmp_path / "tabelle" / "Tabelle2025")
    assert "catasto_d_intensity" in out.columns


def _asia_sdmx(tmp_path, name="ASIAULP_2.csv"):
    csv = (
        "DATAFLOW,FREQ,REF_AREA,DATA_TYPE,ECON_ACTIVITY_NACE_2007,PERS_EMPL_SIZE_CLASS,TIME_PERIOD,OBS_VALUE\n"
        "DF, A,ITC11,LU,C,W0_9,2024,100\n"
        "DF, A,ITC11,LUEMPDAA,C,W0_9,2024,900\n"
        "DF, A,ITC11,LU,G,W0_9,2024,50\n"
        "DF, A,ITC11,LUEMPDAA,G,W0_9,2024,200\n"
        "DF, A,ITC44,LU,C,W0_9,2024,200\n"
        "DF, A,ITC44,LUEMPDAA,C,W0_9,2024,3000\n"
        "DF, A,ITC11,LU,C,W0_9,2023,999\n"  # anno sbagliato: filtrato
    )
    f = tmp_path / name
    f.write_text(csv)
    return f


def test_parse_istat_asia_sdmx(tmp_path):
    f = _asia_sdmx(tmp_path)
    out = parse_istat_asia_sdmx(str(f))
    tor = out[(out["cod_prov"] == "001")]
    assert set(tor["sezione"]) == {"C", "G"}
    row_c = tor[tor["sezione"] == "C"].iloc[0]
    assert row_c["unita_locali"] == 100.0  # 2023 filtrato
    assert row_c["peso_ul"] == pytest.approx(100 / 150)
    assert row_c["dim_media_addetti"] == pytest.approx(9.0)
    assert out[out["cod_prov"] == "015"].iloc[0]["dim_media_addetti"] == pytest.approx(15.0)


def test_parse_asia_size_class_cv(tmp_path):
    f2 = _asia_sdmx(tmp_path, "ASIAULP_2.csv")
    csv1 = (
        "DATAFLOW,FREQ,REF_AREA,DATA_TYPE,ECON_ACTIVITY_NACE_2007,PERS_EMPL_SIZE_CLASS,TIME_PERIOD,OBS_VALUE\n"
        "DF,A,ITC11,LU,C,W0_9,2024,80\n"
        "DF,A,ITC11,LU,C,W_GE250,2024,20\n"
    )
    f1 = tmp_path / "ASIAULP_1.csv"
    f1.write_text(csv1)
    out = parse_istat_asia_sdmx(str(f2), str(f1))
    assert "cv_empirical" in out.columns
    assert out[out["cod_prov"] == "001"]["cv_empirical"].iloc[0] > 0


def test_compute_empirical_fallback_offline():
    df = pd.DataFrame({"asset_id": ["064007"], "asset_value_eur": [4_500_000.0]})
    out = compute_empirical_exposure(df)
    assert out.iloc[0]["asset_value_empirical_eur"] == pytest.approx(4_500_000.0)  # n_imprese_tot derivato
    assert out.iloc[0]["vulnerabilita_settoriale"] == 1.0
    assert out.iloc[0]["calibration_source"] == "fallback_uniform_450k"


def test_compute_empirical_with_omi(tmp_path):
    csv = (
        "hdr\n"
        "Comune_ISTAT;Prov;Zona;Compr_min;Compr_max\n"
        "64007;BO;Capannoni industriali;\"3.000,0\";\"3.000,0\"\n"
    )
    f = tmp_path / "QI_20261_VALORI.csv"
    f.write_bytes(csv.encode("latin-1"))
    omi = parse_omi_csv(str(f))
    df = pd.DataFrame({"asset_id": ["064007"], "asset_value_eur": [4_500_000.0]})
    out = compute_empirical_exposure(df, omi_df=omi)
    assert out.iloc[0]["omi_eur_m2"] == pytest.approx(3000.0)
    # OMI 2x media nazionale -> fattore (0.4 + 0.6*2) = 1.6 sul fallback
    assert out.iloc[0]["asset_value_empirical_eur"] == pytest.approx(4_500_000.0 * 1.6, rel=1e-6)
