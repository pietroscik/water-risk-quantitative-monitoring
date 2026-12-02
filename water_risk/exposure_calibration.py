"""Calibrazione empirica dell'esposizione comunale e vulnerabilita' settoriale.

Fonti pubbliche ufficiali (parser puliti):
(a) ISTAT ASIA: unita' locali e addetti per comune (pro_com_t), macro-branca
    ATECO e classe dimensionale;
(b) OMI Agenzia delle Entrate: EUR/m2 comunali per capannoni/laboratori/negozi,
    usato come modulatore locale del fattore fabbricati (OMI_i / mean OMI);
(c) Catasto Gruppo D (opifici/grandi impianti): indicatore opzionale di
    concentrazione industriale.

Senza file esterni: fallback trasparente su 450.000 EUR/UL (config.yaml),
la pipeline offline non si rompe.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from water_risk.settings import load_config

ATECO_MAP = {
    "A": "A_agricoltura",
    "B": "B_E_industria", "C": "B_E_industria", "D": "B_E_industria", "E": "B_E_industria",
    "F": "F_costruzioni",
    "G": "G_I_commercio_trasporti", "H": "G_I_commercio_trasporti", "I": "G_I_commercio_trasporti",
    "J": "J_S_servizi", "K": "J_S_servizi", "L": "J_S_servizi", "M": "J_S_servizi",
    "N": "J_S_servizi", "O": "J_S_servizi", "P": "J_S_servizi", "Q": "J_S_servizi",
    "R": "J_S_servizi", "S": "J_S_servizi",
}


def _cfg() -> dict:
    return load_config().get("exposure_calibration", {})


def parse_asia_csv(path: str) -> pd.DataFrame:
    """Parser ISTAT ASIA: pro_com_t, branca ATECO (lettera), unita_locali, addetti, classe_dim."""
    df = pd.read_csv(path)
    col_map = {c.lower(): c for c in df.columns}
    def pick(*names):
        for n in names:
            if n in col_map:
                return col_map[n]
        raise KeyError(f"Colonna ASIA non trovata tra {names} (presenti: {list(df.columns)})")
    out = pd.DataFrame({
        "pro_com_t": df[pick("pro_com_t", "pro_com", "cod_com")].astype(str).str.zfill(6),
        "branca": df[pick("ateco_1", "branca", "lettera_ateco")].astype(str).str.upper().str[0],
        "unita_locali": pd.to_numeric(df[pick("unita_locali", "ul", "n_ul")], errors="coerce").fillna(0.0),
        "addetti": pd.to_numeric(df[pick("addetti", "n_addetti")], errors="coerce").fillna(0.0),
    })
    if any(c in col_map for c in ("classe_dim", "classe_addetti", "dimensione")):
        dim_col = col_map[[c for c in ("classe_dim", "classe_addetti", "dimensione") if c in col_map][0]]
        out["classe_dim"] = df[dim_col].astype(str)
    else:
        out["classe_dim"] = ""
    return out


def parse_omi_csv(path: str) -> pd.DataFrame:
    """Parser OMI: pro_com_t -> EUR/m2 medio (capannoni/laboratori/negozi)."""
    df = pd.read_csv(path)
    col_map = {c.lower(): c for c in df.columns}
    def pick(*names):
        for n in names:
            if n in col_map:
                return col_map[n]
        raise KeyError(f"Colonna OMI non trovata tra {names}")
    return pd.DataFrame({
        "pro_com_t": df[pick("pro_com_t", "pro_com", "cod_com")].astype(str).str.zfill(6),
        "omi_eur_m2": pd.to_numeric(df[pick("eur_m2", "valore_m2", "omi")], errors="coerce"),
    })


def parse_catasto_d_csv(path: str) -> pd.DataFrame:
    """Parser Catasto Gruppo D: pro_com_t -> consistenza (opifici/grandi impianti)."""
    df = pd.read_csv(path)
    col_map = {c.lower(): c for c in df.columns}
    def pick(*names):
        for n in names:
            if n in col_map:
                return col_map[n]
        raise KeyError(f"Colonna Catasto D non trovata tra {names}")
    return pd.DataFrame({
        "pro_com_t": df[pick("pro_com_t", "pro_com", "cod_com")].astype(str).str.zfill(6),
        "consistenza_d": pd.to_numeric(df[pick("consistenza", "consistenza_d", "valore")], errors="coerce").fillna(0.0),
    })


def _branca_key(lettera: str) -> str:
    return ATECO_MAP.get(str(lettera).upper()[:1], "J_S_servizi")


def compute_empirical_exposure(
    df_comuni: pd.DataFrame,
    asia_df: pd.DataFrame | None = None,
    omi_df: pd.DataFrame | None = None,
    catasto_d_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Calcola asset_value_empirical_eur e vulnerabilita_settoriale per comune.

    Senza input esterni: fallback trasparente su fallback_value_per_unit_eur
    (450.000 EUR/UL) e vulnerabilita' = 1.0.
    """
    cfg = _cfg()
    fallback = float(cfg.get("fallback_value_per_unit_eur", 450_000.0))
    stock = cfg.get("ateco_capital_stock_eur", {})
    vuln_mult = cfg.get("vulnerability_multiplier", {})
    large_threshold = float(cfg.get("large_firm_addetti_threshold", 250))
    omi_mean = float(cfg.get("omi_italia_mean_eur_m2", 1500.0))

    out = df_comuni.copy()
    asset_id_col = "asset_id" if "asset_id" in out.columns else "pro_com_t"
    out[asset_id_col] = out[asset_id_col].astype(str).str.zfill(6)

    if asia_df is None:
        out["asset_value_empirical_eur"] = fallback * out.get("n_imprese_tot", 1.0)
        out["vulnerabilita_settoriale"] = 1.0
        out["quota_manifattura_pct"] = 0.0
        out["calibration_source"] = "fallback_uniform_450k"
        return out

    asia = asia_df.copy()
    asia["pro_com_t"] = asia["pro_com_t"].astype(str).str.zfill(6)
    asia["branca_key"] = asia["branca"].map(_branca_key)
    agg = asia.groupby(["pro_com_t", "branca_key"]).agg(
        unita_locali=("unita_locali", "sum"), addit=("addetti", "sum")
    ).reset_index()

    def capital_for(row) -> float:
        s = stock.get(row["branca_key"], stock.get("J_S_servizi", {"fabbricati": 260000, "impianti": 240000}))
        return float(s.get("fabbricati", 0)) + float(s.get("impianti", 0))

    agg["capital_eur"] = agg.apply(capital_for, axis=1)
    agg["vuln"] = agg["branca_key"].map(lambda b: float(vuln_mult.get(b, 1.0)))

    per_comune = agg.groupby("pro_com_t").apply(
        lambda g: pd.Series({
            "asset_value_empirical_eur": float((g["unita_locali"] * g["capital_eur"]).sum()),
            "vulnerabilita_settoriale": float((g["vuln"] * g["unita_locali"]).sum() / g["unita_locali"].sum()) if g["unita_locali"].sum() > 0 else 1.0,
            "quota_manifattura_pct": float(100.0 * g.loc[g["branca_key"] == "B_E_industria", "unita_locali"].sum() / g["unita_locali"].sum()) if g["unita_locali"].sum() > 0 else 0.0,
            "large_firm_share": float((g.loc[g["addit"] >= large_threshold, "unita_locali"].sum() / g["unita_locali"].sum()) * 100.0) if g["unita_locali"].sum() > 0 else 0.0,
        }),
        include_groups=False,
    ).reset_index().rename(columns={"pro_com_t": asset_id_col})

    out = out.merge(per_comune, on=asset_id_col, how="left")

    if omi_df is not None:
        omi = omi_df.rename(columns={"pro_com_t": asset_id_col})
        omi[asset_id_col] = omi[asset_id_col].astype(str).str.zfill(6)
        out = out.merge(omi, on=asset_id_col, how="left")
        omi_ratio = (out["omi_eur_m2"] / omi_mean).fillna(1.0).clip(0.5, 2.0)
        # il fattore fabbricati (60% del capitale) scala con il rapporto OMI locale/nazionale
        out["asset_value_empirical_eur"] = out["asset_value_empirical_eur"] * (0.4 + 0.6 * omi_ratio)
        out = out.drop(columns=["omi_eur_m2"])

    if catasto_d_df is not None:
        cat = catasto_d_df.rename(columns={"pro_com_t": asset_id_col})
        cat[asset_id_col] = cat[asset_id_col].astype(str).str.zfill(6)
        out = out.merge(cat, on=asset_id_col, how="left")
        # concentrazione industriale: boost di vulnerabilita' proporzionale alla consistenza D
        out["vulnerabilita_settoriale"] = out["vulnerabilita_settoriale"] * (1.0 + 0.1 * np.minimum(out["consistenza_d"].fillna(0.0) / 100.0, 1.0))
        out = out.drop(columns=["consistenza_d"])

    out["asset_value_empirical_eur"] = out["asset_value_empirical_eur"].fillna(out.get("n_imprese_tot", 1.0) * fallback)
    out["vulnerabilita_settoriale"] = out["vulnerabilita_settoriale"].fillna(1.0)
    out["quota_manifattura_pct"] = out["quota_manifattura_pct"].fillna(0.0)
    out["calibration_source"] = "empirical_istat_asia" + ("+omi" if omi_df is not None else "") + ("+catastoD" if catasto_d_df is not None else "")
    return out
