"""Livello 1 Nazionale: comuni italiani da dataset ufficiali statici.

Fonde 3 fonti pubbliche (zero API live fragili):
- ISPRA IdroGEO, indicatori comunali mosaicatura idraulica (CSV; colonne reali:
  pro_com, im_tot, im_idr_p3, im_idr_p2, im_idr_p1; -1 = dato mancante -> 0.0)
- ISTAT, limiti amministrativi comunali (GPKG, PRO_COM_T)
- WRI Aqueduct 4.0 (File Geodatabase .gdb, layer 'baseline_annual', bbox Italia)

Output: Parquet con le colonne attese dalla CLI del motore + classe_ispra
derivata + water_intensity + DATA_PROVENANCE.json con SHA-256.
Fallback nearest-basin entro 0.25 gradi per i comuni costieri/lagunari
(es. Venezia 027042) che resterebbero UNMAPPED.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from water_risk.fetch_real_data import sha256_of

DEFAULT_VALUE_PER_LOCAL_UNIT_EUR = 450_000.0
NATIONAL_WATER_INTENSITY_M3_PER_KEUR = 12.0
NEAREST_BASIN_MAX_DEG = 0.25

NATIONAL_SOURCES = {
    "ispra_idrogeo_comunale": {
        "url": "https://idrogeo.isprambiente.it/",
        "licenza": "CC-BY 4.0 (ISPRA IdroGEO, D.Lgs. 49/2010)",
        "file_atteso": "CSV indicatori comunali (pro_com, im_tot, im_idr_p3/p2/p1)",
    },
    "istat_confini_comunali": {
        "url": "https://www.istat.it/it/archivio/222527",
        "licenza": "CC-BY 4.0 (ISTAT Limiti Amministrativi Comunali)",
        "file_atteso": "GPKG/Shapefile limiti comunali (PRO_COM_T, COMUNE, COD_REG)",
    },
    "wri_aqueduct_40": {
        "url": "https://www.wri.org/aqueduct",
        "licenza": "CC-BY 4.0 (WRI Aqueduct 4.0)",
        "file_atteso": "File Geodatabase .gdb, layer baseline_annual, bbox Italia 6.0,35.0,19.0,47.5",
    },
}


def _st_read(path: str, layer: str | None) -> str:
    """ST_Read con layer solo per File Geodatabase (.gdb); GPKG/GeoJSON senza layer."""
    if path.lower().endswith(".gdb") and layer:
        return f"ST_Read('{path}', layer='{layer}')"
    return f"ST_Read('{path}')"


def _detect_geometry_column(con, path: str, layer: str | None = "baseline_annual") -> str:
    """Rileva automaticamente la colonna GEOMETRY (layer baseline_annual nel .gdb Aqueduct)."""
    cols = con.execute(f"DESCRIBE SELECT * FROM {_st_read(path, layer)}").fetchall()
    for name, dtype, *_ in cols:
        if dtype and "GEOMETRY" in str(dtype).upper():
            return name
    for name, *_ in cols:
        if name.lower() in {"geom", "geometry", "wkb_geometry", "shape"}:
            return name
    raise ValueError(f"Nessuna colonna geometry trovata in {path}")


def build_national_dataset(
    ispra_csv: str,
    istat_comuni_gpkg: str,
    aqueduct_gdb: str,
    out_parquet: str,
    value_per_local_unit_eur: float = DEFAULT_VALUE_PER_LOCAL_UNIT_EUR,
    aqueduct_layer: str = "baseline_annual",
    asia_csv: str | None = None,
    asia_size_csv: str | None = None,
    omi_csv: str | None = None,
    catasto_path: str | None = None,
) -> pd.DataFrame:
    """Fonde i 3 dataset ufficiali nel formato standard del motore water_risk.

    Arricchimento empirico opzionale (schemi reali ufficiali):
    asia_csv / asia_size_csv (ISTAT ASIA SDMX ASIAULP_2 / ASIAULP_1),
    omi_csv (QI_20261_VALORI.csv), catasto_path (Tabelle2025.zip o cartella).
    Il Parquet mantiene asset_value_eur (baseline 450k €/UL) e aggiunge
    asset_value_empirical_eur, omi_eur_m2, vulnerabilita_settoriale,
    catasto_d_intensity, cv_empirical.
    """
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")

    con.execute(
        f"""
        CREATE OR REPLACE TABLE ispra_comuni AS
        SELECT
            LPAD(CAST(pro_com AS VARCHAR), 6, '0') AS pro_com_t,
            CAST(im_tot AS DOUBLE) AS n_imprese_tot,
            GREATEST(0.0, COALESCE(NULLIF(CAST(im_idr_p3 AS DOUBLE), -1), 0.0)) AS n_imprese_p3,
            GREATEST(0.0, COALESCE(NULLIF(CAST(im_idr_p2 AS DOUBLE), -1), 0.0)) AS n_imprese_p2,
            GREATEST(0.0, COALESCE(NULLIF(CAST(im_idr_p1 AS DOUBLE), -1), 0.0)) AS n_imprese_p1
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

    geom_col = _detect_geometry_column(con, aqueduct_gdb, aqueduct_layer)
    con.execute(
        f"""
        CREATE OR REPLACE TABLE aqueduct AS
        SELECT
            CAST(pfaf_id AS VARCHAR) AS pfaf_id,
            COALESCE(NULLIF(bws_score, -9999), 0.0) AS bws_score,
            COALESCE(NULLIF(drr_score, -9999), 0.0) AS drr_score,
            COALESCE(NULLIF(gtd_score, -9999), 0.0) AS gtd_score,
            {geom_col} AS geom
        FROM {_st_read(aqueduct_gdb, aqueduct_layer)};
        """
    )

    query = f"""
    WITH base AS (
        SELECT
            c.pro_com_t AS asset_id,
            c.comune_nome,
            c.cod_reg,
            c.centroid_4326,
            aq.pfaf_id AS pfaf_id,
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
    ),
    nearest AS (
        SELECT b.asset_id, aq.pfaf_id, aq.bws_score, aq.drr_score, aq.gtd_score,
               ST_Distance(b.centroid_4326, aq.geom) AS d
        FROM base b JOIN aqueduct aq
          ON ST_Distance(b.centroid_4326, aq.geom) <= {NEAREST_BASIN_MAX_DEG}
        WHERE b.pfaf_id IS NULL
        QUALIFY ROW_NUMBER() OVER (PARTITION BY b.asset_id ORDER BY d) = 1
    ),
    final AS (
        SELECT
            b.asset_id,
            b.comune_nome,
            b.cod_reg,
            COALESCE(b.pfaf_id, n.pfaf_id, 'UNMAPPED') AS pfaf_id,
            b.n_imprese_tot,
            b.r_p3, b.r_p2, b.r_p1,
            COALESCE(b.bws_score, n.bws_score, 0.0) AS bws_score,
            COALESCE(b.drr_score, n.drr_score, 0.0) AS drr_score,
            COALESCE(b.gtd_score, n.gtd_score, 0.0) AS gtd_score
        FROM base b LEFT JOIN nearest n ON b.asset_id = n.asset_id
    )
    SELECT
        asset_id,
        comune_nome,
        cod_reg,
        pfaf_id,
        n_imprese_tot,
        CASE
            WHEN r_p3 > 0 THEN 'P3'
            WHEN r_p2 > r_p3 THEN 'P2'
            WHEN r_p1 > GREATEST(r_p2, r_p3) THEN 'P1'
            ELSE 'FUORI_FASCIA'
        END AS classe_ispra,
        'industrial' AS asset_class,
        ROUND(n_imprese_tot * {value_per_local_unit_eur}, 2) AS asset_value_eur,
        1.0 AS vulnerabilita,
        ROUND(r_p3 * 100.0, 2) AS pct_p3,
        ROUND(GREATEST(0.0, r_p2 - r_p3) * 100.0, 2) AS pct_p2,
        ROUND(GREATEST(0.0, r_p1 - GREATEST(r_p2, r_p3)) * 100.0, 2) AS pct_p1,
        ROUND(bws_score, 2) AS bws_score,
        ROUND(drr_score, 2) AS drr_score,
        ROUND(gtd_score, 2) AS gtd_score,
        {NATIONAL_WATER_INTENSITY_M3_PER_KEUR} AS water_intensity_m3_per_kEUR
    FROM final
    WHERE n_imprese_tot > 0;
    """

    df = con.execute(query).df()

    if asia_csv or omi_csv or catasto_path:
        from water_risk.exposure_calibration import (
            compute_empirical_exposure,
            parse_catasto_2025,
            parse_istat_asia_sdmx,
            parse_omi_csv,
        )

        asia_df = parse_istat_asia_sdmx(asia_csv, asia_size_csv) if asia_csv else None
        omi_df = parse_omi_csv(omi_csv) if omi_csv else None
        cat_df = parse_catasto_2025(catasto_path) if catasto_path else None
        df = compute_empirical_exposure(df, omi_df=omi_df, catasto_df=cat_df, asia_df=asia_df)

    out = Path(out_parquet)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)

    provenance = {
        "level": "national_L1",
        "n_comuni": int(len(df)),
        "value_per_local_unit_eur": value_per_local_unit_eur,
        "aqueduct_layer": aqueduct_layer,
        "aqueduct_geometry_column": geom_col,
        "nearest_basin_max_deg": NEAREST_BASIN_MAX_DEG,
        "sources": NATIONAL_SOURCES,
        "inputs": {
            "ispra_csv": {"path": str(ispra_csv), "sha256": sha256_of(ispra_csv)},
            "istat_comuni_gpkg": {"path": str(istat_comuni_gpkg), "sha256": sha256_of(istat_comuni_gpkg)},
            "aqueduct_gdb": {"path": str(aqueduct_gdb), "sha256": sha256_of(aqueduct_gdb)},
        },
        "output": {"path": str(out), "sha256": sha256_of(out)},
    }
    with open(out.parent / "DATA_PROVENANCE.json", "w", encoding="utf-8") as fh:
        json.dump(provenance, fh, indent=2, ensure_ascii=False)
    return df
