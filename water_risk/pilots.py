"""Distretti pilota reali per il caso studio su dati pubblici verificabili.

- Emilia-Romagna (primario): bacino Po orientale / Romagna, evento
  Copernicus EMSR664 (alluvione maggio 2023).
- Campania (confronto): bacini Volturno / Sarno, alta densita' manifatturiera
  + stress idrico cronico elevato.
"""

from __future__ import annotations

PILOT_DISTRICTS = {
    "emilia_romagna": {
        "nome": "Emilia-Romagna (Po orientale / Romagna)",
        "bbox_wgs84": (11.0, 43.7, 12.8, 44.7),  # min_lon, min_lat, max_lon, max_lat
        "crs_metric": "EPSG:32632",
        "copernicus_ems_event": "EMSR664",
        "ems_date": "2023-05",
        "descrizione": "Alluvione maggio 2023; caso principale del paper (stabilimenti Fuori fascia allagati davvero).",
    },
    "campania": {
        "nome": "Campania (Volturno / Sarno)",
        "bbox_wgs84": (14.0, 40.4, 15.3, 41.5),
        "crs_metric": "EPSG:32632",
        "copernicus_ems_event": None,
        "ems_date": None,
        "descrizione": "Confronto: alto bws_score Aqueduct + pericolosita' idraulica acuta (stock + water utilization).",
    },
}

# Fonti pubbliche ufficiali (URL documentati; il download avviene via
# fetch_real_data.py, non in CI — il sandbox non accede a rete esterna).
DATA_SOURCES = {
    "ispra_idrogeo": {
        "url": "https://idrogeo.isprambiente.it/",
        "wfs": "https://idrogeo.isprambiente.it/geoserver/ows?service=WFS&request=GetCapabilities",
        "licenza": "CC-BY 4.0 (ISPRA IdroGEO, D.Lgs. 49/2010)",
        "ruolo": "Pericolosita' idraulica P1/P2/P3 (layer acuto)",
    },
    "wri_aqueduct_40": {
        "url": "https://www.wri.org/aqueduct",
        "licenza": "CC-BY 4.0 (WRI Aqueduct 4.0)",
        "ruolo": "HydroBASINS liv.6: bws_score, drr_score, gtd_score + scenari SSP",
    },
    "copernicus_ems": {
        "url": "https://emergency.copernicus.eu/mapping/ems-rapid-mapping-activations",
        "licenza": "Copernicus EMS terms (open)",
        "ruolo": "Impronte SAR di allagamento osservato (likelihood Bayesiana)",
    },
    "osm_overpass": {
        "url": "https://overpass-api.de/api/interpreter",
        "licenza": "ODbL (OpenStreetMap contributors)",
        "ruolo": "Poligoni reali building=industrial/warehouse/commercial",
    },
    "tinitaly": {
        "url": "https://tinitaly.pi.ingv.it/",
        "licenza": "CC-BY 4.0 (INGV TINITALY 10m)",
        "ruolo": "DTM 10 m per TWI pluviale",
    },
}
