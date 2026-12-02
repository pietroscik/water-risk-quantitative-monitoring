import json

import pytest

from water_risk.fetch_real_data import overpass_json_to_geojson

# Payload Overpass reale (out geom): un way poligonale industriale + un node
SAMPLE_OVERPASS = {
    "version": 0.6,
    "generator": "Overpass API",
    "elements": [
        {
            "type": "way",
            "id": 123,
            "tags": {"building": "industrial", "name": "Stabilimento Test"},
            "geometry": [
                {"lat": 44.2, "lon": 11.9},
                {"lat": 44.2, "lon": 11.91},
                {"lat": 44.21, "lon": 11.91},
                {"lat": 44.21, "lon": 11.9},
                {"lat": 44.2, "lon": 11.9},
            ],
        },
        {"type": "node", "id": 456, "lat": 44.5, "lon": 12.4, "tags": {"building": "warehouse"}},
    ],
}


def test_overpass_payload_to_valid_geojson():
    gj = overpass_json_to_geojson(SAMPLE_OVERPASS)
    assert gj["type"] == "FeatureCollection"
    assert len(gj["features"]) == 2
    poly = gj["features"][0]
    assert poly["geometry"]["type"] == "Polygon"
    assert poly["properties"]["building"] == "industrial"
    node = gj["features"][1]
    assert node["geometry"] == {"type": "Point", "coordinates": [12.4, 44.5]}


def test_overpass_payload_rejects_garbage():
    with pytest.raises(ValueError):
        overpass_json_to_geojson({"error": "rate limited"})
    with pytest.raises(ValueError):
        overpass_json_to_geojson("<html>504 Gateway Timeout</html>")


def test_converted_geojson_readable_by_duckdb(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    duckdb.sql("INSTALL spatial; LOAD spatial;")
    gj = overpass_json_to_geojson(SAMPLE_OVERPASS)
    path = tmp_path / "osm_assets_raw.geojson"
    path.write_text(json.dumps(gj))
    n = duckdb.sql(f"SELECT COUNT(*) FROM ST_Read('{path}')").fetchall()[0][0]
    assert n == 2
    kinds = duckdb.sql(
        f"SELECT DISTINCT ST_GeometryType(geom) FROM ST_Read('{path}')"
    ).fetchall()
    assert {k[0] for k in kinds} == {"ST_Polygon", "ST_Point"}
