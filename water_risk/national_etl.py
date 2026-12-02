"""Livello 1 Nazionale: ~7.900 comuni italiani da dataset ufficiali statici.

Fonde 3 fonti pubbliche (zero API live fragili):
- ISPRA IdroGEO, indicatori comunali mosaicatura idraulica (CSV, chiave PRO_COM_T)
- ISTAT, limiti amministrativi comunali + unita' locali (GPKG, chiave PRO_COM_T)
- WRI Aqueduct 4.0, HydroBASINS (GPKG, spatial join su centroide)

Output: Parquet con esattamente le colonne attese dalla CLI del motore
(asset_id, pfaf_id, asset_class, asset_value_eur, vulnerabilita,
pct_p3/p2/p1, bws/drr/gtd_score) + DATA_PROVENANCE.json con SHA-256.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from water_risk.fetch_real_data import sha256_of

DEFAULT_VALUE_PER_LOCAL_UNIT_EUR = 450_000.0

NATIONAL_SOURCES = {
    "ispra_idrogeo_comunale": {
        "url": "https://idrogeo.isprambiente.it/",
        "licenza": "CC-BY 4.0 (ISPRA IdroGEO, D.Lgs. 49/2010)",
        "file_atteso": "CSV indicatori comunali mosaicatura idraulica (PRO_COM_T, imprese/superficie in P1/P2/P3)",
    },
    "istat_confini_comunali": {
        "url": "https://www.istat.it/it/archivio/222527",
        "licenza": "CC-BY 4.0 (ISTAT Limiti Amministrativi Comunali)",
        "file_atteso": "GPKG/Shapefile limiti comunali (PRO_COM_T, COMUNE, COD_REG, geometria EPSG:32632)",
    },
    "wri_aqueduct_40": {
        "url": "https://www.wri.org/aqueduct",
        "licenza": "CC-BY 4.0 (WRI Aqueduct 4.0)",
        "file_atteso": "GPKG HydroBASINS liv. 6 Italia (pfaf_id, bws_score, drr_score, gtd_score)",
    },
}


def build_national_dataset(
    ispra_csv: str,
    istat_comuni_gpkg: str,
    aqueduct_gpkg: str,
    out_parquet: str,
    value_per_local_unit_eur: float = DEFAULT_VALUE_PER_LOCAL_UNIT_EUR,
) -> pd.DataFrame:
    """Fonde i 3 dataset ufficiali nel formato standard del motore water_risk."""
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")

    con.execute(
        f"""
        CREATE OR REPLACE TABLE ispra_comuni AS
        SELECT
            LPAD(CAST(pro_com AS VARCHAR), 6, '0') AS pro_com_t,
            CAST(imp_tot AS DOUBLE) AS n_imprese_tot,
            CAST(imp_p3 AS DOUBLE)  AS n_imprese_p3,
            CAST(imp_p2 AS DOUBLE)  AS n_imprese_p2,
            CAST(imp_p1 AS DOUBLE)  AS n_imprese_p1
        FROM read_csv_auto('{ispra_csv}');
        """
    )

    con.execute(
        f"""
        CREATE OR REPLACE TABLE istat_comuni AS
        SELECT
            LPAD(CAST(PRO_COM_T AS VARCHAR), 6, '0') AS pro_com_t,
            COMUNE AS comune_nome,
            COD_REG AS cod_reg,
            ST_Centroid(ST_Transform(geom, 'EPSG:32632', 'EPSG:4326', always_xy := true)) AS centroid_4326
        FROM ST_Read('{istat_comuni_gpkg}');
        """
    )

    con.execute(
        f"""
        CREATE OR REPLACE TABLE aqueduct AS
        SELECT
            CAST(pfaf_id AS VARCHAR) AS pfaf_id,
            COALESCE(NULLIF(bws_score, -9999), 0.0) AS bws_score,
            COALESCE(NULLIF(drr_score, -9999), 0.0) AS drr_score,
            COALESCE(NULLIF(gtd_score, -9999), 0.0) AS gtd_score,
            geom
        FROM ST_Read('{aqueduct_gpkg}');
        """
    )

    query = f"""
    WITH joined AS (
        SELECT
            c.pro_com_t AS asset_id,
            c.comune_nome,
            c.cod_reg,
            COALESCE(aq.pfaf_id, 'UNMAPPED') AS pfaf_id,
            COALESCE(i.n_imprese_tot, 0.0) AS n_imprese_tot,
            CASE WHEN i.n_imprese_tot > 0 THEN LEAST(1.0, i.n_imprese_p3 / i.n_imprese_tot) ELSE 0.0 END AS r_p3,
            CASE WHEN i.n_imprese_tot > 0 THEN LEAST(1.0, i.n_imprese_p2 / i.n_imprese_tot) ELSE 0.0 END AS r_p2,
            CASE WHEN i.n_imprese_tot > 0 THEN LEAST(1.0, i.n_imprese_p1 / i.n_imprese_tot) ELSE 0.0 END AS r_p1,
            COALESCE(aq.bws_score, 0.0) AS bws_score,
            COALESCE(aq.drr_score, 0.0) AS drr_score,
            COALESCE(aq.gtd_score, 0.0) AS gtd_score
        FROM istat_comuni c
        LEFT JOIN ispra_comuni i ON c.pro_com_t = i.pro_com_t
        LEFT JOIN aqueduct aq ON ST_Intersects(c.centroid_4326, aq.geom)
    )
    SELECT
        asset_id,
        comune_nome,
        cod_reg,
        pfaf_id,
        'industrial' AS asset_class,
        ROUND(n_imprese_tot * {value_per_local_unit_eur}, 2) AS asset_value_eur,
        1.0 AS vulnerabilita,
        ROUND(r_p3 * 100.0, 2) AS pct_p3,
        ROUND(GREATEST(0.0, r_p2 - r_p3) * 100.0, 2) AS pct_p2,
        ROUND(GREATEST(0.0, r_p1 - GREATEST(r_p2, r_p3)) * 100.0, 2) AS pct_p1,
        ROUND(bws_score, 2) AS bws_score,
        ROUND(drr_score, 2) AS drr_score,
        ROUND(gtd_score, 2) AS gtd_score
    FROM joined
    WHERE n_imprese_tot > 0;
    """

    df = con.execute(query).df()
    out = Path(out_parquet)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)

    provenance = {
        "level": "national_L1",
        "n_comuni": int(len(df)),
        "value_per_local_unit_eur": value_per_local_unit_eur,
        "sources": NATIONAL_SOURCES,
        "inputs": {
            "ispra_csv": {"path": str(ispra_csv), "sha256": sha256_of(ispra_csv)},
            "istat_comuni_gpkg": {"path": str(istat_comuni_gpkg), "sha256": sha256_of(istat_comuni_gpkg)},
            "aqueduct_gpkg": {"path": str(aqueduct_gpkg), "sha256": sha256_of(aqueduct_gpkg)},
        },
        "output": {"path": str(out), "sha256": sha256_of(out)},
    }
    with open(out.parent / "DATA_PROVENANCE.json", "w", encoding="utf-8") as fh:
        json.dump(provenance, fh, indent=2, ensure_ascii=False)
    return df
