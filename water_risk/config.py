"""Parametri di calibrazione della pipeline (guida water risk, sez. 2-6)."""

import numpy as np

# Pesi del modello di scoring composito non compensativo
W_ACUTO = 0.55
W_CRONICO = 0.45
FLOOR_ALPHA = 0.80

# Pesi degli indicatori cronici WRI Aqueduct (bws, drr, gtd)
CRONIC_WEIGHTS = {"bws": 0.50, "drr": 0.30, "gtd": 0.20}

# Mapping classi di pericolosita' idraulica ISPRA -> score normalizzato [0,5]
ISPRA_H_SCORES = {"P3": 5.0, "P2": 3.5, "P1": 1.5, "FUORI_FASCIA": 0.0}

# Tempi di ritorno proxy per classe ISPRA (anni)
RETURN_PERIODS = {"P3": 35.0, "P2": 150.0, "P1": 400.0}

# Griglia AEP storica (stazionaria), ordinata crescente:
# [Tr=1000 (coda), Tr=400 (P1), Tr=150 (P2), Tr=35 (P3), Tr=10 (soglia innesco)]
AEP_GRID_ASC = np.array([1.0 / 1000.0, 1.0 / 400.0, 1.0 / 150.0, 1.0 / 35.0, 1.0 / 10.0])

# Soglia di innesco danno (Tr = 10 anni, perdita = 0) e coda estrema (Tr = 1000)
TR_INNESCO = 10.0
TR_CODA = 1000.0

# Curve di danno JRC Europa (Huizinga et al., 2017): profondita' (m) -> frazione di danno
DEPTH_GRID = np.array([0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0])
JRC_CURVES_EU = {
    "residential": np.array([0.00, 0.25, 0.40, 0.50, 0.60, 0.75, 0.85, 0.95, 1.00]),
    "commercial": np.array([0.00, 0.15, 0.30, 0.45, 0.55, 0.75, 0.90, 1.00, 1.00]),
    "industrial": np.array([0.00, 0.15, 0.27, 0.40, 0.52, 0.70, 0.85, 1.00, 1.00]),
    "agriculture": np.array([0.00, 0.24, 0.47, 0.74, 0.92, 1.00, 1.00, 1.00, 1.00]),
}
DEFAULT_ASSET_CLASS = "industrial"

# Matrice dei tiranti idrici proxy (metri).
# Righe: scenario di evento (classe ISPRA); colonne: quota di asset allagata.
DEPTH_MATRIX_M = {
    "P3": {"p3": 0.60, "p2": 0.00, "p1": 0.00},
    "P2": {"p3": 1.40, "p2": 0.60, "p1": 0.00},
    "P1": {"p3": 2.20, "p2": 1.30, "p1": 0.50},
}

# Parametri di default della simulazione Monte Carlo (copula Student-t gerarchica)
RHO_MACRO = 0.15
RHO_BASIN = 0.75
DF_T = 5
N_SIM = 100_000
BATCH_SIZE = 10_000
SEED = 42

# Soglia di siccita' severa per l'effetto compound (SPI < -TAU_SPI)
TAU_SPI = 1.50
DEFAULT_SOIL_BETA = 0.25
