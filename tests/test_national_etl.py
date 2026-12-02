import json
from pathlib import Path

import pytest

from water_risk.national_etl import (
    NATIONAL_SOURCES,
    NATIONAL_WATER_INTENSITY_M3_PER_KEUR,
    NEAREST_BASIN_MAX_DEG,
    build_national_dataset,
)


@pytest.fixture(scope="module")
def national_files(tmp_path_factory):
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import box, Point

    tmp = tmp_path_factory.mktemp("national")

    # Colonne reali ISPRA IdroGEO: pro_com, im_tot, im_idr_p3/p2/p1; -1 = mancante
    ispra_csv = tmp / "ispra_comuni.csv"
    ispra_csv.write_text(
        "pro_com,im_tot,im_idr_p3,im_idr_p2,im_idr_p1\n"
        "64007,100,30,60,90\n"      # zero-padding: 64007 -> 064007
        "58091,50,-1,25,40\n"        # -1 su p3 -> 0.0
        "27042,80,10,-1,-1\n"        # Venezia: costiero, fuori dal poligono bacino -> nearest fallback
        "82015,0,0,0,0\n"            # comune senza imprese: escluso
    )

    comuni = gpd.GeoDataFrame(
        {"PRO_COM_T": ["064007", "058091", "027042", "082015"],
         "COMUNE": ["A", "B", "Venezia", "C"], "COD_REG": ["06", "11", "05", "16"]},
        geometry=[box(11.9, 44.2, 12.0, 44.3), box(12.4, 44.5, 12.5, 44.6),
                  Point(12.33, 44.75), box(15.0, 41.0, 15.1, 41.1)],
        crs="EPSG:4326",
    )
    comuni["geom"] = comuni.to_crs("EPSG:32632").geometry
    comuni = comuni.drop(columns="geometry").set_geometry("geom", crs="EPSG:32632")
    istat_gpkg = tmp / "comuni.gpkg"
    comuni.to_file(istat_gpkg, driver="GPKG")

    # Bacino che copre solo i primi due comuni: Venezia resta UNMAPPED -> nearest
    aq = gpd.GeoDataFrame(
        {"pfaf_id": [7090123], "bws_score": [3.6], "drr_score": [3.0], "gtd_score": [2.8]},
        geometry=[box(11.0, 43.7, 13.0, 44.8)],
        crs="EPSG:4326",
    )
    aq_gpkg = tmp / "aqueduct.gpkg"
    aq.to_file(aq_gpkg, driver="GPKG")

    return str(ispra_csv), str(istat_gpkg), str(aq_gpkg), str(tmp / "italy_municipal_water_risk.parquet")


def test_national_dataset_schema_and_values(national_files):
    pytest.importorskip("duckdb")
    ispra_csv, istat_gpkg, aq_gpkg, out = national_files
    df = build_national_dataset(ispra_csv, istat_gpkg, aq_gpkg, out)

    assert len(df) == 3  # il comune con 0 imprese e' escluso
    assert set(df["asset_id"]) == {"064007", "058091", "027042"}  # zero-padding 6 cifre
    for col in ["pfaf_id", "classe_ispra", "asset_class", "asset_value_eur", "vulnerabilita",
                "pct_p3", "pct_p2", "pct_p1", "bws_score", "drr_score", "gtd_score",
                "water_intensity_m3_per_kEUR"]:
        assert col in df.columns

    row = df[df["asset_id"] == "064007"].iloc[0]
    assert row["pct_p3"] == 30.0                      # 30/100
    assert row["pct_p2"] == 30.0                      # 60/100 - 30/100 (nette)
    assert row["pct_p1"] == 30.0                      # 90/100 - 60/100
    assert row["classe_ispra"] == "P3"
    assert row["asset_value_eur"] == 100 * 450_000.0
    assert row["pfaf_id"] == "7090123"
    assert row["water_intensity_m3_per_kEUR"] == NATIONAL_WATER_INTENSITY_M3_PER_KEUR

    # -1 ISPRA convertito in 0.0
    row_b = df[df["asset_id"] == "058091"].iloc[0]
    assert row_b["pct_p3"] == 0.0
    assert row_b["pct_p2"] == 50.0

    # nearest-basin fallback: Venezia (027042) mappata entro 0.25 gradi, niente UNMAPPED
    row_v = df[df["asset_id"] == "027042"].iloc[0]
    assert row_v["pfaf_id"] == "7090123"
    assert "UNMAPPED" not in set(df["pfaf_id"])

    assert ((df["pct_p3"] + df["pct_p2"] + df["pct_p1"]) <= 100.01).all()
    assert set(df["classe_ispra"]) <= {"P3", "P2", "P1", "FUORI_FASCIA"}


def test_national_provenance_written(national_files):
    pytest.importorskip("duckdb")
    ispra_csv, istat_gpkg, aq_gpkg, out = national_files
    build_national_dataset(ispra_csv, istat_gpkg, aq_gpkg, out)
    prov = json.loads((Path(out).parent / "DATA_PROVENANCE.json").read_text())
    assert prov["level"] == "national_L1"
    assert prov["n_comuni"] == 3
    assert prov["nearest_basin_max_deg"] == NEAREST_BASIN_MAX_DEG
    for key in ["ispra_csv", "istat_comuni_gpkg", "aqueduct_gdb"]:
        assert len(prov["inputs"][key]["sha256"]) == 64
    for src in NATIONAL_SOURCES.values():
        assert src["licenza"] and src["url"].startswith("https://")
