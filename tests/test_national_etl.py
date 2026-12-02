import json

import pytest

from water_risk.national_etl import NATIONAL_SOURCES, build_national_dataset


@pytest.fixture(scope="module")
def national_files(tmp_path_factory):
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import box

    tmp = tmp_path_factory.mktemp("national")

    ispra_csv = tmp / "ispra_comuni.csv"
    ispra_csv.write_text(
        "pro_com,imp_tot,imp_p3,imp_p2,imp_p1\n"
        "64007,100,30,60,90\n"      # zero-padding: 64007 -> 064007
        "58091,50,0,25,40\n"
        "82015,0,0,0,0\n"           # comune senza imprese: escluso
    )

    comuni = gpd.GeoDataFrame(
        {"PRO_COM_T": ["064007", "058091", "082015"], "COMUNE": ["A", "B", "C"], "COD_REG": ["06", "11", "16"]},
        geometry=[box(11.9, 44.2, 12.0, 44.3), box(12.4, 44.5, 12.5, 44.6), box(15.0, 41.0, 15.1, 41.1)],
        crs="EPSG:4326",
    )
    comuni["geom"] = comuni.to_crs("EPSG:32632").geometry
    comuni = comuni.drop(columns="geometry").set_geometry("geom", crs="EPSG:32632")
    istat_gpkg = tmp / "comuni.gpkg"
    comuni.to_file(istat_gpkg, driver="GPKG")

    aq = gpd.GeoDataFrame(
        {"pfaf_id": [7090123], "bws_score": [3.6], "drr_score": [3.0], "gtd_score": [2.8]},
        geometry=[box(11.0, 43.7, 13.0, 45.0)],
        crs="EPSG:4326",
    )
    aq_gpkg = tmp / "aqueduct.gpkg"
    aq.to_file(aq_gpkg, driver="GPKG")

    return str(ispra_csv), str(istat_gpkg), str(aq_gpkg), str(tmp / "italy_municipal_water_risk.parquet")


def test_national_dataset_schema_and_values(national_files):
    pytest.importorskip("duckdb")
    ispra_csv, istat_gpkg, aq_gpkg, out = national_files
    df = build_national_dataset(ispra_csv, istat_gpkg, aq_gpkg, out)

    assert len(df) == 2  # il comune con 0 imprese e' escluso
    assert set(df["asset_id"]) == {"064007", "058091"}  # zero-padding 6 cifre
    for col in ["pfaf_id", "asset_class", "asset_value_eur", "vulnerabilita",
                "pct_p3", "pct_p2", "pct_p1", "bws_score", "drr_score", "gtd_score"]:
        assert col in df.columns
    row = df[df["asset_id"] == "064007"].iloc[0]
    assert row["pct_p3"] == 30.0                      # 30/100
    assert row["pct_p2"] == 30.0                      # 60/100 - 30/100 (nette)
    assert row["pct_p1"] == 30.0                      # 90/100 - 60/100
    assert row["asset_value_eur"] == 100 * 450_000.0
    assert row["pfaf_id"] == "7090123"
    assert ((df["pct_p3"] + df["pct_p2"] + df["pct_p1"]) <= 100.01).all()


def test_national_provenance_written(national_files):
    pytest.importorskip("duckdb")
    ispra_csv, istat_gpkg, aq_gpkg, out = national_files
    build_national_dataset(ispra_csv, istat_gpkg, aq_gpkg, out)
    prov = json.loads((__import__("pathlib").Path(out).parent / "DATA_PROVENANCE.json").read_text())
    assert prov["level"] == "national_L1"
    assert prov["n_comuni"] == 2
    for key in ["ispra_csv", "istat_comuni_gpkg", "aqueduct_gpkg"]:
        assert len(prov["inputs"][key]["sha256"]) == 64
    for src in NATIONAL_SOURCES.values():
        assert src["licenza"] and src["url"].startswith("https://")
    assert set(NATIONAL_SOURCES) == {"ispra_idrogeo_comunale", "istat_confini_comunali", "wri_aqueduct_40"}
