import json

import numpy as np
import pandas as pd
import pytest

from water_risk.fetch_real_data import build_provenance, overpass_query_industrial, sha256_of, write_provenance
from water_risk.pilots import DATA_SOURCES, PILOT_DISTRICTS


def test_pilots_defined():
    assert set(PILOT_DISTRICTS) == {"emilia_romagna", "campania"}
    assert PILOT_DISTRICTS["emilia_romagna"]["copernicus_ems_event"] == "EMSR664"
    for p in PILOT_DISTRICTS.values():
        assert len(p["bbox_wgs84"]) == 4
        assert p["crs_metric"] == "EPSG:32632"


def test_data_sources_have_license_and_url():
    for name, src in DATA_SOURCES.items():
        assert src["url"].startswith("https://")
        assert src["licenza"]
        assert src["ruolo"]


def test_overpass_query_contains_bbox_and_tags():
    q = overpass_query_industrial((11.0, 43.7, 12.8, 44.7))
    assert "43.7,11.0,44.7,12.8" in q
    assert "building=industrial" in q
    assert "building=warehouse" in q
    assert "building=commercial" in q
    assert "out center;" in q


def test_provenance_sha256(tmp_path):
    f = tmp_path / "pilot_assets.parquet"
    f.write_bytes(b"fake-parquet-bytes")
    prov = build_provenance("emilia_romagna", {"pilot_assets": str(f)})
    assert prov["pilot"] == "emilia_romagna"
    assert prov["files"]["pilot_assets"]["sha256"] == sha256_of(f)
    assert len(prov["files"]["pilot_assets"]["sha256"]) == 64
    assert prov["copernicus_ems_event"] == "EMSR664"
    out = write_provenance(tmp_path, prov)
    loaded = json.loads(out.read_text())
    assert loaded["sources"]["ispra_idrogeo"]["licenza"].startswith("CC-BY")


def test_provenance_rejects_unknown_pilot():
    with pytest.raises(KeyError):
        build_provenance("non_esiste", {})


def test_spatial_etl_with_synthetic_gpkg(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    gpd = pytest.importorskip("geopandas")
    shapely = pytest.importorskip("shapely")
    from shapely.geometry import Point, Polygon, box

    from water_risk.spatial_etl import spatial_join_pilot

    crs = "EPSG:4326"
    assets = gpd.GeoDataFrame(
        {"tags": [{"name": "stab1", "building": "industrial"}, {"name": "stab2", "building": "warehouse"}]},
        geometry=[box(11.9, 44.2, 11.91, 44.21), box(12.4, 44.5, 12.41, 44.51)],
        crs=crs,
    )
    assets_path = tmp_path / "assets.geojson"
    assets.to_file(assets_path, driver="GeoJSON")

    ispra = gpd.GeoDataFrame(
        {"classe": ["P3", "P2"]},
        geometry=[box(11.89, 44.19, 11.92, 44.22), box(12.3, 44.4, 12.5, 44.6)],
        crs=crs,
    )
    ispra_path = tmp_path / "ispra.gpkg"
    ispra.to_file(ispra_path, driver="GPKG")

    aq = gpd.GeoDataFrame(
        {"pfaf_id": ["po_est"], "bws_score": [3.6], "drr_score": [3.0], "gtd_score": [2.8]},
        geometry=[box(11.0, 43.7, 13.0, 45.0)],
        crs=crs,
    )
    aq_path = tmp_path / "aqueduct.gpkg"
    aq.to_file(aq_path, driver="GPKG")

    df = spatial_join_pilot(
        assets_path=str(assets_path),
        ispra_gpkg=str(ispra_path),
        aqueduct_gpkg=str(aq_path),
        bbox_wgs84=(11.0, 43.7, 12.8, 44.7),
    )
    assert len(df) == 2
    assert set(df["classe_ispra"]) <= {"P3", "P2", "P1", "FUORI_FASCIA"}
    assert ((df["pct_p3"] + df["pct_p2"] + df["pct_p1"]) <= 100.2).all()
    assert df["pfaf_id"].fillna("po_est").isin(["po_est"]).all()
    assert (df["sar_flood_events_10y"] == 0).all()
