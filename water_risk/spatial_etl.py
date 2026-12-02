"""Spatial join reali su distretto pilota: DuckDB Spatial + GeoPandas.

Join: asset (poligoni reali OSM, EPSG:32632) x ISPRA P1/P2/P3 (quote nette
mutualmente esclusive) x Aqueduct 4.0 HydroBASINS (bws/drr/gtd su centroide)
x Copernicus EMS (flag/conteggio allagamento osservato per bayesian.py).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from water_risk.config import ISPRA_H_SCORES


def _connect():
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    return con


def spatial_join_pilot(
    assets_path: str,
    ispra_gpkg: str | None,
    aqueduct_gpkg: str | None,
    ems_geojson: str | None = None,
    bbox_wgs84: tuple[float, float, float, float] | None = None,
    crs_metric: str = "EPSG:32632",
) -> pd.DataFrame:
    """Esegue gli spatial join e ritorna un DataFrame pronto per la pipeline.

    Colonne: asset_id, pfaf_id, classe_ispra, pct_p3/p2/p1 (quote nette %),
    bws_score, drr_score, gtd_score, sar_flood_events_10y, vulnerabilita,
    asset_class, asset_value_eur, soil_beta, water_intensity_m3_per_kEUR.
    """
    con = _connect()

    con.execute(
        f"""
        CREATE OR REPLACE TABLE assets AS
        SELECT
            ROW_NUMBER() OVER () AS asset_id,
            COALESCE(tags->>'name', 'asset_' || ROW_NUMBER() OVER ()) AS nome,
            COALESCE(NULLIF(tags->>'building', ''), 'industrial') AS asset_class,
            ST_MakeValid(ST_Transform(geom, 'EPSG:4326', '{crs_metric}', always_xy := true)) AS geom,
            GREATEST(ST_Area(ST_MakeValid(ST_Transform(geom, 'EPSG:4326', '{crs_metric}', always_xy := true))), 1.0) AS area_m2
        FROM ST_Read('{assets_path}');
        """
    )

    con.execute(
        f"""
        CREATE OR REPLACE TABLE ispra_flood AS
        SELECT
            classe,
            CASE classe WHEN 'P3' THEN 5.0 WHEN 'P2' THEN 3.5 WHEN 'P1' THEN 1.5 ELSE 0.0 END AS h_score,
            ST_MakeValid(ST_Transform(geom, 'EPSG:4326', '{crs_metric}', always_xy := true)) AS geom
        FROM ST_Read('{ispra_gpkg}');
        """
    )

    con.execute(
        f"""
        CREATE OR REPLACE TABLE aqueduct AS
        SELECT
            pfaf_id,
            NULLIF(bws_score, -9999) AS bws_score,
            NULLIF(drr_score, -9999) AS drr_score,
            NULLIF(gtd_score, -9999) AS gtd_score,
            ST_Transform(geom, 'EPSG:4326', '{crs_metric}', always_xy := true) AS geom
        FROM ST_Read('{aqueduct_gpkg}');
        """
    )

    query = f"""
    WITH ispra_overlaps AS (
        SELECT a.asset_id, i.classe,
               ST_Area(ST_Intersection(a.geom, ST_Union_Agg(i.geom))) / a.area_m2 AS frac_raw
        FROM assets a JOIN ispra_flood i ON ST_Intersects(a.geom, i.geom)
        GROUP BY a.asset_id, a.geom, a.area_m2, i.classe
    ),
    ispra_net AS (
        SELECT
            a.asset_id,
            COALESCE(MAX(CASE WHEN o.classe = 'P3' THEN LEAST(1.0, o.frac_raw) END), 0.0) AS p3,
            COALESCE(MAX(CASE WHEN o.classe = 'P2' THEN o.frac_raw END), 0.0) AS p2_raw,
            COALESCE(MAX(CASE WHEN o.classe = 'P1' THEN o.frac_raw END), 0.0) AS p1_raw
        FROM assets a LEFT JOIN ispra_overlaps o ON a.asset_id = o.asset_id
        GROUP BY a.asset_id
    ),
    ispra_final AS (
        SELECT asset_id,
            LEAST(1.0, p3) AS pct_p3,
            GREATEST(0.0, LEAST(1.0, p2_raw) - LEAST(1.0, p3)) AS pct_p2,
            GREATEST(0.0, LEAST(1.0, p1_raw) - GREATEST(LEAST(1.0, p2_raw), LEAST(1.0, p3))) AS pct_p1
        FROM ispra_net
    ),
    classe AS (
        SELECT asset_id,
            CASE
                WHEN pct_p3 > 0 THEN 'P3'
                WHEN pct_p2 > 0 THEN 'P2'
                WHEN pct_p1 > 0 THEN 'P1'
                ELSE 'FUORI_FASCIA'
            END AS classe_ispra
        FROM ispra_final
    )
    SELECT
        a.asset_id,
        a.nome,
        a.asset_class,
        a.area_m2,
        c.classe_ispra,
        ROUND(f.pct_p3 * 100, 1) AS pct_p3,
        ROUND(f.pct_p2 * 100, 1) AS pct_p2,
        ROUND(f.pct_p1 * 100, 1) AS pct_p1,
        aq.pfaf_id,
        COALESCE(aq.bws_score, 0.0) AS bws_score,
        COALESCE(aq.drr_score, 0.0) AS drr_score,
        COALESCE(aq.gtd_score, 0.0) AS gtd_score
    FROM assets a
    JOIN classe c ON a.asset_id = c.asset_id
    JOIN ispra_final f ON a.asset_id = f.asset_id
    LEFT JOIN aqueduct aq ON ST_Intersects(ST_Centroid(a.geom), aq.geom)
    """
    df = con.execute(query).df()

    if ems_geojson and Path(ems_geojson).exists():
        df = attach_ems_observations(df, ems_geojson, crs_metric, con)
    else:
        df["sar_flood_events_10y"] = 0

    df["vulnerabilita"] = 1.0
    df["asset_value_eur"] = (df["area_m2"].fillna(1000.0) * 2500.0).round(2)  # proxy EUR/m2 ISTAT
    df["soil_beta"] = 0.25
    df["water_intensity_m3_per_kEUR"] = df["asset_class"].map(
        {"industrial": 30.0, "warehouse": 5.0, "commercial": 1.5}
    ).fillna(30.0)
    df["classe_ispra"] = df["classe_ispra"].map(lambda c: c if c in ISPRA_H_SCORES else "FUORI_FASCIA")
    return df


def attach_ems_observations(df: pd.DataFrame, ems_geojson: str, crs_metric: str, con) -> pd.DataFrame:
    """Conta le sovrapposizioni asset x impronta EMS (likelihood Bayesiana)."""
    con.execute(
        f"""
        CREATE OR REPLACE TABLE ems AS
        SELECT ST_MakeValid(ST_Transform(geom, 'EPSG:4326', '{crs_metric}', always_xy := true)) AS geom
        FROM ST_Read('{ems_geojson}');
        """
    )
    hits = con.execute(
        """
        SELECT a.asset_id, COUNT(e.geom) AS sar_flood_events_10y
        FROM assets a JOIN ems e ON ST_Intersects(a.geom, e.geom)
        GROUP BY a.asset_id
        """
    ).df()
    out = df.merge(hits, on="asset_id", how="left")
    out["sar_flood_events_10y"] = out["sar_flood_events_10y"].fillna(0).astype(int)
    return out
