"""Calibrazione empirica dell'esposizione: parser degli schemi reali ufficiali.

Fonti (parser con fallback offline se i file non sono passati):
- OMI Agenzia delle Entrate: QI_20261_VALORI.csv (sep=';', latin-1, skiprows=1,
  decimal=',') -> omi_ind/omi_com/omi_eur_m2 per comune ISTAT (6 cifre).
- Catasto 2025 (Tabelle2025.zip o cartella): Gruppo_D.csv e Gruppo_C.csv
  (sep=';', utf-8-sig, decimal=',') -> superficie media C01-C03, intensita'
  opifici D01/D02/D07/D08, rapporto rendita cap/non-cap.
- ISTAT ASIA SDMX-CSV 1.0 (ASIAULP_1/ASIAULP_2): REF_AREA NUTS-3 -> provincia
  ISTAT 3 cifre (tabella 107 province), TIME_PERIOD 2024, sezioni ATECO B..S;
  ASIAULP_2 (classi W0_9..W_GE250) per il CV intra-comunale empirico.
- Conti Nazionali ISTAT: stock di capitale fisso per addetto per branca ATECO
  (coefficienti in config.yaml, sezione exposure_calibration).
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from water_risk.settings import load_config

# NUTS-3 (NUTS 2021) -> codice provincia ISTAT a 3 cifre (107 province, ed. 2025)
NUTS3_TO_ISTAT = {
    # Nord-Ovest
    "ITC11": "001", "ITC12": "002", "ITC13": "003", "ITC14": "004", "ITC15": "005", "ITC16": "006",
    "ITC20": "007",
    "ITC31": "008", "ITC32": "009", "ITC33": "010", "ITC34": "011",
    "ITC41": "012", "ITC42": "013", "ITC43": "014", "ITC44": "015", "ITC45": "016", "ITC46": "017",
    "ITC47": "018", "ITC48": "019", "ITC49": "020", "ITC4A": "098", "ITC4B": "097", "ITC4C": "108",
    # Nord-Est
    "ITD10": "021", "ITD20": "022", "ITD1": "021", "ITD2": "022",
    "ITD31": "023", "ITD32": "024", "ITD33": "025", "ITD34": "026", "ITD35": "027", "ITD36": "028", "ITD37": "029",
    "ITD41": "093", "ITD42": "032", "ITD43": "031", "ITD44": "030",
    "ITD51": "034", "ITD52": "035", "ITD53": "036", "ITD54": "037", "ITD55": "038", "ITD56": "039",
    "ITD57": "040", "ITD58": "041", "ITD59": "099",
    # Centro
    "ITE11": "048", "ITE12": "046", "ITE13": "047", "ITE14": "049", "ITE15": "050", "ITE16": "051",
    "ITE17": "052", "ITE18": "053", "ITE19": "100", "ITE1A": "101",
    "ITE21": "054", "ITE22": "055",
    "ITE31": "042", "ITE32": "043", "ITE33": "044", "ITE34": "045",
    "ITE41": "056", "ITE42": "057", "ITE43": "058", "ITE44": "059", "ITE45": "060",
    # Sud
    "ITF11": "067", "ITF12": "066", "ITF13": "069", "ITF14": "068",
    "ITF21": "070", "ITF22": "071",
    "ITF31": "063", "ITF32": "062", "ITF33": "064", "ITF34": "065", "ITF35": "066",
    "ITF41": "072", "ITF42": "073", "ITF43": "074", "ITF44": "075", "ITF45": "076",
    "ITF51": "077", "ITF52": "078",
    "ITF61": "079", "ITF62": "080", "ITF63": "081", "ITF64": "082", "ITF65": "083",
    # Isole
    "ITG11": "082", "ITG12": "085", "ITG13": "086", "ITG14": "087", "ITG15": "088", "ITG16": "089",
    "ITG17": "090", "ITG18": "091", "ITG19": "084",
    "ITG25": "092", "ITG26": "095", "ITG27": "111", "ITG28": "109",
    "IT108": "108", "IT109": "109", "IT110": "110", "IT111": "111",
}

# Codice provincia ISTAT (3 cifre) -> sigla (107 province)
COD_PROV_TO_SIGLA = {
    "001": "TO", "002": "VC", "003": "NO", "004": "CN", "005": "AT", "006": "AL", "007": "AO",
    "008": "IM", "009": "SV", "010": "GE", "011": "SP", "012": "VA", "013": "CO", "014": "SO",
    "015": "MI", "016": "BG", "017": "BS", "018": "PV", "019": "CR", "020": "MN", "021": "TN",
    "022": "BZ", "023": "VR", "024": "VI", "025": "BL", "026": "TV", "027": "VE", "028": "PD",
    "029": "RO", "030": "TS", "031": "GO", "032": "UD", "033": "PN", "034": "PR", "035": "PC",
    "036": "MO", "037": "BO", "038": "RE", "039": "FE", "040": "RA", "041": "FC", "042": "AN",
    "043": "MC", "044": "AP", "045": "FM", "046": "PI", "047": "LI", "048": "FI", "049": "LU",
    "050": "PT", "051": "MS", "052": "GR", "053": "SI", "054": "PG", "055": "TR", "056": "VT",
    "057": "RI", "058": "RM", "059": "LT", "060": "FR", "061": "CS", "062": "CZ", "063": "NA",
    "064": "AV", "065": "SA", "066": "BN", "067": "AQ", "068": "CB", "069": "CH", "070": "IS",
    "071": "CB?", "072": "BA", "073": "BT", "074": "BR", "075": "LE", "076": "FG", "077": "TA",
    "078": "PZ", "079": "MT", "080": "CS?", "081": "RC", "082": "PA", "083": "ME", "084": "CT",
    "085": "RG", "086": "SR", "087": "TP", "088": "EN", "089": "CL", "090": "AG", "091": "TP?",
    "092": "CA", "093": "PN?", "094": "OR", "095": "SS", "096": "SU", "097": "LC", "098": "LO",
    "099": "RN", "100": "PO", "101": "AR", "107": "OT", "108": "OT?", "109": "SU?", "110": "NU",
    "111": "SU",
}
# correzioni sigle sicure
COD_PROV_TO_SIGLA.update({
    "071": "CB", "078": "PZ", "080": "VV", "081": "RC", "091": "TP", "093": "PN",
    "108": "SS", "109": "CA", "110": "NU", "111": "SU",
})

# Comuni capoluogo di provincia (asset_id ISTAT 6 cifre) — estratti da Catasto Cap == "cap"
CAPOLUOGHI_ASSET_IDS: set[str] = set()

ATECO_MAP = {
    "A": "A_agricoltura",
    "B": "B_E_industria", "C": "B_E_industria", "D": "B_E_industria", "E": "B_E_industria",
    "F": "F_costruzioni",
    "G": "G_I_commercio_trasporti", "H": "G_I_commercio_trasporti", "I": "G_I_commercio_trasporti",
    "J": "J_S_servizi", "K": "J_S_servizi", "L": "J_S_servizi", "M": "J_S_servizi",
    "N": "J_S_servizi", "O": "J_S_servizi", "P": "J_S_servizi", "Q": "J_S_servizi",
    "R": "J_S_servizi", "S": "J_S_servizi",
}

OMI_TIPI_IND = ["Capannoni industriali", "Capannoni tipici", "Laboratori", "Magazzini"]
OMI_TIPI_COM = ["Negozi", "Uffici", "Uffici strutturati", "Centri commerciali"]
CATASTO_C_COMMERCIALI = ["C01", "C02", "C03"]
CATASTO_D_OPIFICI = ["D01", "D07", "D08", "D02"]


def _to_num(series: pd.Series) -> pd.Series:
    """Converte stringhe italiane ('1.200,5') in float, senza affidarsi a decimal=."""
    return pd.to_numeric(
        series.astype(str).str.replace(".", "", regex=False).str.replace(",", ".", regex=False).str.strip(),
        errors="coerce",
    )


def _cfg() -> dict:
    return load_config().get("exposure_calibration", {})


def parse_omi_csv(path: str) -> pd.DataFrame:
    """QI_20261_VALORI.csv (OMI 2026/1): sep=';', latin-1, dtype=str.

    Salta la riga banner iniziale (senza ';'). asset_id = Comune_ISTAT a 6 cifre
    (zfill(7)[-6:], mai float). Tipologie reali OMI 2026/1:
    industr./magazzini in omi_ind, comm./uffici in omi_com; omi_eur_m2 con fallback
    comunale -> provinciale (cod_prov) -> nazionale.
    """
    df = pd.read_csv(path, sep=";", encoding="latin-1", dtype=str)
    df = df[df.iloc[:, 0].str.contains(";", na=False) == False] if False else df
    # salta righe banner (la prima colonna non contiene ';' nel raw): ricarico robusto
    with open(path, encoding="latin-1") as fh:
        lines = [ln for ln in fh if ";" in ln]
    df = pd.read_csv(io.StringIO("".join(lines)), sep=";", dtype=str)
    cols = {c.strip().lower(): c for c in df.columns}

    def col(*names):
        for n in names:
            if n in cols:
                return cols[n]
        raise KeyError(f"Colonna OMI non trovata tra {names} (presenti: {list(df.columns)})")

    asset_id = df[col("comune_istat")].astype(str).str.strip().str.zfill(7).str[-6:]
    out = pd.DataFrame({
        "asset_id": asset_id,
        "cod_prov": asset_id.str[:3],
        "sigla_prov": df[col("prov")].astype(str).str.strip().str.upper() if col("prov") in df.columns else asset_id.str[:3].map(COD_PROV_TO_SIGLA),
        "tipo": df[col("descr_tipologia", "tipologia", "zona")].astype(str).str.strip(),
        "val_mq": (_to_num(df[col("compr_min", "compra_min")]) + _to_num(df[col("compr_max", "compra_max")])) / 2.0,
    })

    ind = out[out["tipo"].isin(OMI_TIPI_IND)].groupby("asset_id")["val_mq"].mean()
    com = out[out["tipo"].isin(OMI_TIPI_COM)].groupby("asset_id")["val_mq"].mean()
    allm = out.groupby("asset_id")["val_mq"].mean()
    prov_mean = out.groupby("cod_prov")["val_mq"].mean()
    nat_mean = float(out["val_mq"].mean())

    res = pd.DataFrame({"asset_id": sorted(set(allm.index))})
    res["omi_ind_eur_m2"] = res["asset_id"].map(ind)
    res["omi_com_eur_m2"] = res["asset_id"].map(com)
    res["omi_eur_m2"] = res["asset_id"].map(allm)
    res["cod_prov"] = res["asset_id"].str[:3]
    res["omi_eur_m2"] = res.apply(
        lambda r: r["omi_eur_m2"] if pd.notna(r["omi_eur_m2"]) else prov_mean.get(r["cod_prov"], nat_mean), axis=1
    )
    res["omi_ind_eur_m2"] = res["omi_ind_eur_m2"].fillna(res["omi_eur_m2"])
    res["omi_com_eur_m2"] = res["omi_com_eur_m2"].fillna(res["omi_eur_m2"])
    return res


def _read_catasto_member(src: str | Path, member: str) -> pd.DataFrame:
    src = Path(src)
    if src.is_dir():
        f = src / member
        return pd.read_csv(f, sep=";", encoding="utf-8-sig", decimal=",")
    if src.suffix == ".zip":
        with zipfile.ZipFile(src) as z:
            name = next(n for n in z.namelist() if n.endswith(member))
            with z.open(name) as fh:
                return pd.read_csv(io.TextIOWrapper(fh, encoding="utf-8-sig"), sep=";", decimal=",")
    raise FileNotFoundError(f"{src} non e' ne' cartella ne' .zip")


def parse_catasto_2025(catasto_dir_or_zip: str | Path) -> pd.DataFrame:
    """Tabelle2025 (Gruppo_D.csv + Gruppo_C.csv): consistenze reali per comune.

    Produce per asset_id (codice comune 6 cifre da 'Comune' se presente, altrimenti
    da Provincia+Comune): sup_mq_media_commerciale (C01-C03), catasto_d_intensity
    (D01/D02/D07/D08), rapporto rendita cap/non-cap per provincia.
    """
    d = _read_catasto_member(catasto_dir_or_zip, "Gruppo_D.csv")
    c = _read_catasto_member(catasto_dir_or_zip, "Gruppo_C.csv")

    for col in ["Area", "Regione", "Provincia", "Cap", "Categoria"]:
        assert col in d.columns and col in c.columns, f"schema Catasto 2025: manca {col}"
    d["UIU con rend"] = d["UIU con rend"] if "UIU con rend" in d.columns else d.get("Totale_UIU")

    c_comm = c[c["Categoria"].isin(CATASTO_C_COMMERCIALI)].copy()
    c_comm["sup_per_uiu"] = _to_num(c_comm["Totale_Consistenza_MQ"]) / _to_num(c_comm["Totale_UIU"]).replace(0, np.nan)
    sup = c_comm.groupby(["Provincia", "Cap"])["sup_per_uiu"].mean().rename("sup_mq_media_commerciale")

    d["UIU con rend"] = _to_num(d["UIU con rend"])
    d["Totale_Rendita"] = _to_num(d["Totale_Rendita"])
    d_op = d[d["Categoria"].isin(CATASTO_D_OPIFICI)]
    g = d_op.groupby(["Provincia", "Cap"])["UIU con rend"].sum()
    d_int = g.rename("uiu_opifici").reset_index()
    prov_tot = d_int.groupby("Provincia")["uiu_opifici"].transform("sum").replace(0, np.nan)
    d_int["catasto_d_intensity"] = d_int["uiu_opifici"] / prov_tot

    cap = d[d["Cap"] == "cap"].groupby("Provincia")["Totale_Rendita"].sum()
    noncap = d[d["Cap"] == "NonCap"].groupby("Provincia")["Totale_Rendita"].sum()
    ratio = (cap / noncap.replace(0, np.nan)).rename("rendita_cap_noncap_ratio")

    prov = sup.reset_index().merge(d_int[["Provincia", "Cap", "catasto_d_intensity"]], on=["Provincia", "Cap"], how="left")
    prov = prov.merge(ratio.reset_index(), on="Provincia", how="left")
    return prov


def parse_istat_asia_sdmx(asia_urp2_path: str, asia_urp1_path: str | None = None,
                          time_period: str = "2024") -> pd.DataFrame:
    """ASIA SDMX-CSV (ASIAULP_2 e opzionalmente ASIAULP_1): NUTS-3 -> provincia ISTAT.

    Ritorna per (cod_prov, sezione ATECO): peso_unita_locali, dim_media_addetti
    e, se passato ASIAULP_1, cv_empirical dalle classi W0_9..W_GE250.
    """
    df = pd.read_csv(asia_urp2_path, sep=",", dtype=str)
    cols = {c.upper().strip(): c for c in df.columns}

    def col(*names):
        for n in names:
            if n in cols:
                return cols[n]
        raise KeyError(f"Colonna SDMX non trovata tra {names}")

    ref = df[col("REF_AREA")].astype(str).str.strip()
    df["cod_prov"] = ref.map(NUTS3_TO_ISTAT)
    # PROVCAPM/NPROVCAPM: aggregati capoluogo/non-capoluogo -> nessuna provincia specifica
    df = df[(df["cod_prov"].notna()) | (ref.isin(["PROVCAPM", "NPROVCAPM"]))]
    df["cod_prov"] = df["cod_prov"].fillna(ref.map({"PROVCAPM": "CAP", "NPROVCAPM": "NONCAP"}))
    df = df[df[col("TIME_PERIOD")].astype(str).str.strip() == time_period]
    ateco = df[col("ECON_ACTIVITY_NACE_2007")].astype(str).str.strip().str.upper()
    df["sezione"] = ateco.str[0]
    df = df[df["sezione"].isin(list("BCDEFGHIJKLMNOPQRS"))]

    # DATA_TYPE distingue LU (unita' locali) e LUEMPDAA (addetti): usa DATA_TYPE se presente
    dtype_col = col("DATA_TYPE", "DATA_TYPE_FREQ") if "DATA_TYPE" in cols or "DATA_TYPE_FREQ" in cols else None
    if dtype_col is not None:
        is_lu = df[dtype_col].astype(str).str.contains("LU", case=False, na=False) & ~df[dtype_col].astype(str).str.contains("EMP", case=False, na=False)
        is_emp = df[dtype_col].astype(str).str.contains("EMP", case=False, na=False)
    else:
        is_lu = pd.Series(True, index=df.index)
        is_emp = pd.Series(False, index=df.index)

    lu_by = _to_num(df[is_lu].groupby(["cod_prov", "sezione"])["OBS_VALUE"].apply(lambda s: s.astype(str)).sum()) if False else df[is_lu].assign(v=_to_num(df[is_lu]["OBS_VALUE"])).groupby(["cod_prov", "sezione"])["v"].sum()
    emp_by = df[is_emp].assign(v=_to_num(df[is_emp]["OBS_VALUE"])).groupby(["cod_prov", "sezione"])["v"].sum()

    out = lu_by.rename("unita_locali").reset_index()
    out["addetti"] = out.set_index(["cod_prov", "sezione"]).index.map(emp_by)
    out["dim_media_addetti"] = out["addetti"] / out["unita_locali"].replace(0, np.nan)
    tot = out.groupby("cod_prov")["unita_locali"].transform("sum")
    out["peso_ul"] = out["unita_locali"] / tot.replace(0, np.nan)

    if asia_urp1_path:
        df1 = pd.read_csv(asia_urp1_path, sep=",", dtype=str)
        c1 = {c.upper().strip(): c for c in df1.columns}
        ref1 = df1[c1["REF_AREA"]].astype(str).str.strip()
        df1["cod_prov"] = ref1.map(NUTS3_TO_ISTAT)
        df1 = df1[(df1["cod_prov"].notna()) | (ref1.isin(["PROVCAPM", "NPROVCAPM"]))]
        df1["cod_prov"] = df1["cod_prov"].fillna(ref1.map({"PROVCAPM": "CAP", "NPROVCAPM": "NONCAP"}))
        if "TIME_PERIOD" in c1:
            df1 = df1[df1[c1["TIME_PERIOD"]].astype(str).str.strip() == time_period]
        size_cls = df1[c1.get("PERS_EMPL_SIZE_CLASS", "PERS_EMPL_SIZE_CLASS")].astype(str).str.strip()
        vals = _to_num(df1[c1["OBS_VALUE"]])
        w = pd.DataFrame({"cod_prov": df1["cod_prov"].astype(str), "cls": size_cls, "v": _to_num(vals)})
        w = w[w["cls"].isin(["W0_9", "W10_49", "W50_249", "W_GE250"])]
        mid = {"W0_9": 4.5, "W10_49": 25.0, "W50_249": 100.0, "W_GE250": 500.0}
        w = pd.DataFrame({
            "cod_prov": w["cod_prov"].astype(str).to_numpy(),
            "cls": w["cls"].astype(str).to_numpy(),
            "v": w["v"].astype("float64").to_numpy(),
            "mid": w["cls"].map(mid).astype("float64").to_numpy(),
        })
        g = w.groupby("cod_prov")["v"].sum()
        w["share"] = (w["v"] / w["cod_prov"].map(g)).astype("float64")
        w["contrib"] = w["share"] * w["mid"]
        mean_add = w.groupby("cod_prov")["contrib"].sum()
        w["mean_row"] = w["cod_prov"].map(mean_add)
        w["var_contrib"] = w["share"] * (w["mid"] - w["mean_row"]) ** 2
        var_add = w.groupby("cod_prov")["var_contrib"].sum()
        cv = pd.DataFrame({"cod_prov": mean_add.index, "cv_empirical": np.sqrt(var_add.values) / mean_add.replace(0, np.nan).values})
        out = out.merge(cv, on="cod_prov", how="left")
    return out


def compute_empirical_exposure(
    df: pd.DataFrame,
    omi_df: pd.DataFrame | None = None,
    catasto_df: pd.DataFrame | None = None,
    asia_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Incrocia OMI + Catasto + ASIA su asset_id/cod_prov.

    Ancora il totale delle unita' locali a n_imprese_tot (derivato da
    asset_value_eur / 450.000 se mancante). Produce asset_value_empirical_eur,
    omi_eur_m2, vulnerabilita_settoriale, catasto_d_intensity, cv_empirical.
    Senza input: fallback 450k €/UL, vulnerabilita' 1.0.
    """
    cfg = _cfg()
    fallback = float(cfg.get("fallback_value_per_unit_eur", 450_000.0))
    stock = cfg.get("ateco_capital_stock_eur", {})
    vuln_mult = cfg.get("vulnerability_multiplier", {})
    omi_mean = float(cfg.get("omi_italia_mean_eur_m2", 1500.0))

    out = df.copy()
    asset_id_col = "asset_id" if "asset_id" in out.columns else "pro_com_t"
    out[asset_id_col] = out[asset_id_col].astype(str).str.zfill(6)
    if "n_imprese_tot" not in out.columns:
        out["n_imprese_tot"] = out["asset_value_eur"] / fallback
    out["cod_prov"] = out[asset_id_col].str[:3]

    if omi_df is None and catasto_df is None and asia_df is None:
        out["asset_value_empirical_eur"] = out["n_imprese_tot"] * fallback
        out["vulnerabilita_settoriale"] = 1.0
        out["calibration_source"] = "fallback_uniform_450k"
        return out

    if omi_df is not None:
        omi = omi_df.copy()
        omi["asset_id"] = omi["asset_id"].astype(str).str.zfill(6)
        omi_cols = ["asset_id"] + [c for c in ["omi_eur_m2", "omi_ind_eur_m2", "omi_com_eur_m2"] if c in omi.columns]
        out = out.merge(omi[omi_cols],
                        left_on=asset_id_col, right_on="asset_id", how="left", suffixes=("", "_omi"))
        out["omi_eur_m2"] = out["omi_eur_m2"].fillna(omi_mean)
    else:
        out["omi_eur_m2"] = omi_mean

    if catasto_df is not None:
        cat = catasto_df.copy()
        if "Provincia" in cat.columns:
            cat = cat.rename(columns={"Provincia": "cod_prov"})
        out = out.merge(cat, on="cod_prov", how="left")
        if "catasto_d_intensity" in out.columns:
            out["catasto_d_intensity"] = out["catasto_d_intensity"].fillna(0.0)
        else:
            out["catasto_d_intensity"] = 0.0
    else:
        out["catasto_d_intensity"] = 0.0

    if asia_df is not None:
        asia = asia_df.copy()
        asia["branca_key"] = asia["sezione"].map(ATECO_MAP)
        default_stock = stock.get("J_S_servizi", {"fabbricati": 260000, "impianti": 240000})

        def capital_of(branca):
            st = stock.get(branca, default_stock)
            return float(st.get("fabbricati", 0)) + float(st.get("impianti", 0))

        asia["cap_per_ul"] = asia["branca_key"].map(capital_of)
        asia["vuln"] = asia["branca_key"].map(lambda b: float(vuln_mult.get(b, 1.0)))
        asia["w_cap"] = asia["peso_ul"] * asia["cap_per_ul"]
        asia["w_vuln"] = asia["peso_ul"] * asia["vuln"]
        cap_prov = asia.groupby("cod_prov")["w_cap"].sum()
        vuln_prov = asia.groupby("cod_prov")["w_vuln"].sum()
        out["asset_value_empirical_eur"] = out["n_imprese_tot"] * out["cod_prov"].map(cap_prov).fillna(fallback)
        out["vulnerabilita_settoriale"] = out["cod_prov"].map(vuln_prov).fillna(1.0)
        if "cv_empirical" in asia.columns:
            cv_map = asia.drop_duplicates("cod_prov").set_index("cod_prov")["cv_empirical"]
            out["cv_empirical"] = out["cod_prov"].map(cv_map).fillna(0.0)
        else:
            out["cv_empirical"] = 0.0
    else:
        out["asset_value_empirical_eur"] = out["n_imprese_tot"] * fallback
        out["vulnerabilita_settoriale"] = 1.0
        out["cv_empirical"] = 0.0

    # OMI modula la componente fabbricati (60% del capitale)
    omi_ratio = (out["omi_eur_m2"] / omi_mean).clip(0.5, 2.0)
    out["asset_value_empirical_eur"] = out["asset_value_empirical_eur"] * (0.4 + 0.6 * omi_ratio)
    # Catasto D: concentrazione industriale -> vulnerabilita' extra
    out["vulnerabilita_settoriale"] = out["vulnerabilita_settoriale"] * (1.0 + 0.1 * out["catasto_d_intensity"].clip(0, 1))
    out["calibration_source"] = "empirical" + ("+omi" if omi_df is not None else "") + ("+catasto" if catasto_df is not None else "") + ("+asia" if asia_df is not None else "")
    return out
