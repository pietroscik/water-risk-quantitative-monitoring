"""Download delle fonti pubbliche ufficiali sul bounding box pilota + provenance.

NOTA: richiede accesso di rete (Overpass, WFS ISPRA, Copernicus). In CI/sandbox
non viene eseguito: i test usano fixture locali. Genera data/pilot/pilot_assets.parquet
e DATA_PROVENANCE.json con URL sorgente, licenza, data di estrazione e SHA-256.

FIX: la risposta Overpass e' JSON proprietario ({"version": 0.6, "elements": [...]}),
NON GeoJSON: viene convertita esplicitamente in FeatureCollection prima di ST_Read.
Ogni download verifica lo status HTTP (raise_for_status) e non salva mai pagine di
errore HTML su file .geojson/.gpkg.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

from water_risk.pilots import DATA_SOURCES, PILOT_DISTRICTS

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.nchc.org.tw/api/interpreter",
]
HTTP_TIMEOUT_S = 60


def sha256_of(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_provenance(pilot: str, extracted_files: dict[str, str]) -> dict:
    """Record DATA_PROVENANCE.json con hash SHA-256 per file estratto."""
    if pilot not in PILOT_DISTRICTS:
        raise KeyError(f"Pilota '{pilot}' non definito in PILOT_DISTRICTS")
    p = PILOT_DISTRICTS[pilot]
    return {
        "pilot": pilot,
        "nome": p["nome"],
        "bbox_wgs84": list(p["bbox_wgs84"]),
        "copernicus_ems_event": p["copernicus_ems_event"],
        "extracted_at_utc": datetime.now(timezone.utc).isoformat(),
        "sources": DATA_SOURCES,
        "files": {
            name: {"path": str(path), "sha256": sha256_of(path)}
            for name, path in extracted_files.items()
            if Path(path).exists()
        },
    }


def write_provenance(out_dir: str | Path, provenance: dict) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    dest = out / "DATA_PROVENANCE.json"
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(provenance, fh, indent=2, ensure_ascii=False)
    return dest


def overpass_query_industrial(bbox_wgs84: tuple[float, float, float, float]) -> str:
    """Query Overpass (out geom) per poligoni industriali/commerciali nel bbox."""
    min_lon, min_lat, max_lon, max_lat = bbox_wgs84
    bbox = f"{min_lat},{min_lon},{max_lat},{max_lon}"
    # out center (non out geom): risposta molto piu' leggera, evita timeout su bbox ampi
    return (
        "[out:json][timeout:45];"
        f"(nw[building=industrial]({bbox});way[building=industrial]({bbox});"
        f"relation[building=industrial]({bbox});"
        f"nw[building=warehouse]({bbox});way[building=warehouse]({bbox});"
        f"nw[building=commercial]({bbox});way[building=commercial]({bbox}););out center;"
    )


def overpass_json_to_geojson(payload: dict) -> dict:
    """Converte il JSON proprietario Overpass in una FeatureCollection GeoJSON valida.

    Supporta elementi con `geometry` (out geom: lista di {lat, lon}) e con `center`.
    """
    if not isinstance(payload, dict) or "elements" not in payload:
        raise ValueError("Payload Overpass non valido: manca la chiave 'elements'")
    features = []
    for el in payload["elements"]:
        tags = el.get("tags", {})
        geom = None
        if el.get("type") == "node" and "lat" in el and "lon" in el:
            geom = {"type": "Point", "coordinates": [el["lon"], el["lat"]]}
        elif "geometry" in el:  # way con out geom
            coords = [[pt["lon"], pt["lat"]] for pt in el["geometry"]]
            if el["type"] == "way" and coords[0] == coords[-1]:
                geom = {"type": "Polygon", "coordinates": [coords]}
            else:
                geom = {"type": "LineString", "coordinates": coords}
        elif "center" in el:
            geom = {"type": "Point", "coordinates": [el["center"]["lon"], el["center"]["lat"]]}
        if geom is not None:
            features.append({"type": "Feature", "properties": tags, "geometry": geom})
    return {"type": "FeatureCollection", "features": features}


def _post_checked(url: str, data: str, timeout: int = HTTP_TIMEOUT_S) -> dict:
    """POST con verifica status: alza sempre su 4xx/5xx, mai salva risposte di errore."""
    req = urllib.request.Request(
        url, data=data.encode("utf-8"), headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise ConnectionError(f"HTTP {resp.status} da {url}")
        return json.loads(resp.read().decode("utf-8"))


def fetch_overpass_assets(bbox_wgs84, out_path: str | Path) -> Path:
    """Scarica gli asset industriali OSM e salva un GeoJSON standard valido."""
    query = overpass_query_industrial(bbox_wgs84)
    last_err: Exception | None = None
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            payload = _post_checked(endpoint, f"data={query}")
            geojson = overpass_json_to_geojson(payload)
            if not geojson["features"]:
                raise ValueError(f"Nessun elemento Overpass dal bbox {bbox_wgs84}")
            out = Path(out_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            with open(out, "w", encoding="utf-8") as fh:
                json.dump(geojson, fh, ensure_ascii=False)
            return out
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as err:
            last_err = err
    raise ConnectionError(f"Overpass non raggiungibile su tutti gli endpoint: {last_err}")


def download_checked(url: str, dest: str | Path, timeout: int = HTTP_TIMEOUT_S) -> Path:
    """GET con verifica status per WFS/GeoPackage/Copernicus: mai HTML di errore su disco."""
    req = urllib.request.Request(url, headers={"User-Agent": "water-risk-pilot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise ConnectionError(f"HTTP {resp.status} da {url}")
        payload = resp.read()
    if payload[:15].lstrip().startswith(b"<") and b"<html" in payload[:200].lower():
        raise ConnectionError(f"Risposta HTML di errore invece del dato: {url}")
    out = Path(dest)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(payload)
    return out


def fetch_pilot(pilot: str, out_dir: str | Path, ispra_gpkg: str | None = None,
                aqueduct_gpkg: str | None = None, ems_geojson: str | None = None) -> Path:
    """Scarica i layer reali sul pilota e scrive pilot_assets.parquet + provenance."""
    from water_risk.spatial_etl import spatial_join_pilot

    p = PILOT_DISTRICTS[pilot]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    assets_path = fetch_overpass_assets(p["bbox_wgs84"], out / "osm_assets_raw.geojson")

    joined = spatial_join_pilot(
        assets_path=str(assets_path),
        ispra_gpkg=ispra_gpkg,
        aqueduct_gpkg=aqueduct_gpkg,
        ems_geojson=ems_geojson,
        bbox_wgs84=p["bbox_wgs84"],
        crs_metric=p["crs_metric"],
    )
    parquet_path = out / "pilot_assets.parquet"
    joined.to_parquet(parquet_path, index=False)

    provenance = build_provenance(pilot, {"pilot_assets": str(parquet_path), "osm_assets": str(assets_path)})
    return write_provenance(out, provenance)


if __name__ == "__main__":
    import sys

    pilot = sys.argv[1] if len(sys.argv) > 1 else "emilia_romagna"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "data/pilot"
    print(fetch_pilot(pilot, out_dir))
