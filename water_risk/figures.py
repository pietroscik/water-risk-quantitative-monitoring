"""Tavole grafiche del working paper (300 DPI) in docs/figures/.

Legge i CSV definitivi in output_national/ e il Parquet nazionale in
data/national/ e genera 4 figure:
- fig1_glm_relativities_lorenz.png
- fig2_tail_ep_and_ppp_layering.png
- fig3_basin_euler_concentration.png
- fig4_tornado_sensitivity.png

Palette Okabe-Ito (colorblind-safe), griglie leggere, 300 DPI.
Uso: python -m water_risk.figures [--outdir docs/figures]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_NATIONAL = REPO_ROOT / "output_national"
NATIONAL_PARQUET = REPO_ROOT / "data" / "national" / "italy_municipal_water_risk.parquet"
DEFAULT_FIGDIR = REPO_ROOT / "docs" / "figures"

DPI = 300
MLD = 1e9

# Palette Okabe-Ito (colorblind-safe)
C_BLUE = "#0072B2"
C_ORANGE = "#E69F00"
C_GREEN = "#009E73"
C_RED = "#D55E00"
C_PURPLE = "#CC79A7"
C_SKY = "#56B4E9"
C_GREY = "#666666"

TERM_LABELS = {
    "pct_p3": "Quota P3 (ISPRA, acuto)",
    "pct_p2": "Quota P2 (ISPRA, medio)",
    "pct_p1": "Quota P1 (ISPRA, raro)",
    "bws_score": "Aqueduct BWS (stress idrico)",
    "drr_score": "Aqueduct DRR (rischio alluvione)",
    "gtd_score": "Aqueduct GTD (rischio totale)",
}

RETENTION_EUR = 2.0e9
CAT_XL_LIMIT_EUR = 15.0e9


def lorenz_curve(y: np.ndarray, w: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, float]:
    """Curva di Lorenz (x, y) e indice di Gini, eventualmente ponderata."""
    y = np.asarray(y, dtype=float)
    w = np.ones_like(y) if w is None else np.asarray(w, dtype=float)
    order = np.argsort(y)
    y, w = y[order], w[order]
    cw = np.cumsum(w)
    cy = np.cumsum(y * w)
    if cy[-1] <= 0:
        x = cw / cw[-1]
        return x, np.zeros_like(x), 0.0
    x = cw / cw[-1]
    lor = cy / cy[-1]
    gini = float(1.0 - 2.0 * np.trapezoid(lor, x))
    return x, lor, gini


def ppp_var_layers(var995_eur: float, retention: float = RETENTION_EUR,
                   cat_xl_limit: float = CAT_XL_LIMIT_EUR) -> tuple[float, float, float]:
    """VaR 99.5% assorbito dai 3 layer PPP a soglie fisse in EUR."""
    r = min(var995_eur, retention)
    c = min(var995_eur, retention + cat_xl_limit) - r
    b = max(var995_eur - retention - cat_xl_limit, 0.0)
    return r, c, b


def _load_inputs(outdir_national: Path = OUT_NATIONAL) -> dict[str, pd.DataFrame]:
    return {
        "confronto": pd.read_csv(outdir_national / "confronto_esposizione.csv", index_col=0),
        "ep_base": pd.read_csv(outdir_national / "curva_ep_aggregata_baseline.csv"),
        "ep_emp": pd.read_csv(outdir_national / "curva_ep_aggregata_empirica.csv"),
        "euler": pd.read_csv(outdir_national / "euler_allocation_bacini_empirica.csv"),
        "glm_rel": pd.read_csv(outdir_national / "glm_tweedie_relativita.csv", index_col=0),
        "glm_diag": pd.read_csv(outdir_national / "glm_diagnostiche.csv"),
        "ppp": pd.read_csv(outdir_national / "risk_layering_ppp.csv"),
        "stress": pd.read_csv(outdir_national / "stress_test_compound.csv"),
        "copula": pd.read_csv(outdir_national / "sensitivity_copula_t_vs_gaussiana.csv"),
        "cv": pd.read_csv(outdir_national / "sensitivity_eterogeneita_cv.csv"),
    }


def _style(ax: plt.Axes) -> None:
    ax.grid(True, which="both", color="#DDDDDD", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def fig1_glm_relativities_lorenz(data: dict[str, pd.DataFrame], parquet: Path, outdir: Path) -> Path:
    rel = data["glm_rel"].drop(index="const", errors="ignore")
    diag = data["glm_diag"].iloc[0]
    gini_ann = float(diag["gini_index"])
    d2_ann = float(diag["deviance_explained"])

    df = pd.read_parquet(parquet)
    coefs = data["glm_rel"]["coef"]
    cols = [c for c in coefs.index if c != "const"]
    X = np.column_stack([np.ones(len(df))] + [df[c].astype(float).to_numpy() for c in cols])
    prem_puro = np.exp(X @ coefs.to_numpy(float))
    exposure = df["asset_value_empirical_eur"].astype(float).to_numpy()
    x, lor, _ = lorenz_curve(prem_puro, exposure)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2))
    labels = [TERM_LABELS.get(t, t) for t in rel.index]
    ypos = np.arange(len(rel))[::-1]
    ax1.errorbar(rel["relativity"], ypos,
                 xerr=[rel["relativity"] - rel["ci_low"], rel["ci_high"] - rel["relativity"]],
                 fmt="o", color=C_BLUE, ecolor=C_SKY, elinewidth=2, capsize=4, markersize=7, zorder=3)
    ax1.axvline(1.0, color=C_RED, linestyle="--", linewidth=1.2, zorder=2)
    ax1.text(1.001, len(rel) - 0.4, "parità (1,00)", color=C_RED, fontsize=9, va="top")
    ax1.set_yticks(ypos)
    ax1.set_yticklabels(labels, fontsize=9.5)
    ax1.set_xlabel("Relatività tariffaria $\\exp(\\hat{\\beta})$ con IC 95%")
    ax1.set_title("(a) Forest plot — relatività GLM Tweedie", fontsize=11)
    _style(ax1)

    ax2.plot([0, 1], [0, 1], color=C_GREY, linestyle="--", linewidth=1.1, label="uguaglianza perfetta")
    ax2.plot(x, lor, color=C_BLUE, linewidth=2.2, label="curva di Lorenz (premio puro, pesata per esposizione)")
    ax2.fill_between(x, lor, x, color=C_SKY, alpha=0.35)
    ax2.set_xlabel("Quota cumulata di esposizione (%)")
    ax2.set_ylabel("Quota cumulata di perdita attesa (%)")
    ax2.set_xlim(0, 1)
    ax2.set_ylim(0, 1)
    ax2.text(0.32, 0.72, f"Gini = {gini_ann:.3f}\n$D^2$ = {d2_ann:.3f}", fontsize=11,
             bbox=dict(boxstyle="round,pad=0.4", facecolor="white", edgecolor=C_GREY, alpha=0.9))
    ax2.legend(loc="lower right", fontsize=9)
    ax2.set_title("(b) Curva di Lorenz ponderata — concentrazione del rischio", fontsize=11)
    _style(ax2)

    fig.tight_layout()
    path = outdir / "fig1_glm_relativities_lorenz.png"
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig2_tail_ep_and_ppp_layering(data: dict[str, pd.DataFrame], outdir: Path) -> Path:
    ep_emp = data["ep_emp"]
    ep_base = data["ep_base"]
    confronto = data["confronto"]
    stress = data["stress"]
    copula = data["copula"]

    var_emp = float(confronto.loc["VaR99.5_EUR", "empirica_ISTAT_OMI_CATASTO"]) / MLD
    var_base = float(confronto.loc["VaR99.5_EUR", "baseline_450k"]) / MLD
    var_ssp585 = float(stress.loc[stress["scenario"].str.contains("SSP585"), "pml_var995_eur"].iloc[0]) / MLD
    var_gauss = float(copula.loc[copula["copula"] == "gaussian", "pml_var995_eur"].iloc[0]) / MLD

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2))
    ax1.plot(ep_emp["return_period_years"], ep_emp["pml_eur"] / MLD, "o-", color=C_BLUE,
             linewidth=2, markersize=5, label="Empirica (ISTAT+OMI+Catasto)", zorder=3)
    ax1.plot(ep_base["return_period_years"], ep_base["pml_eur"] / MLD, "s--", color=C_GREY,
             linewidth=1.5, markersize=4, label="Proxy 450k €/UL", zorder=3)
    ax1.plot(200, var_emp, "*", color=C_RED, markersize=16, zorder=4)
    ax1.annotate(f"VaR$_{{99,5\\%}}$ = {var_emp:.2f} Mld €\n(Solvency II, $T_r$=200)",
                 xy=(200, var_emp), xytext=(95, var_emp + 6.5), fontsize=9.5, color=C_RED,
                 arrowprops=dict(arrowstyle="->", color=C_RED))
    ax1.plot(200, var_gauss, "X", color=C_PURPLE, markersize=10, zorder=4)
    ax1.annotate(f"Copula Gaussiana (CRN):\n{var_gauss:.2f} Mld € (gap −45%)",
                 xy=(200, var_gauss), xytext=(230, var_gauss - 9.5), fontsize=9, color=C_PURPLE,
                 arrowprops=dict(arrowstyle="->", color=C_PURPLE))
    ax1.set_xscale("log")
    ax1.set_xticks([10, 20, 50, 100, 200, 500])
    ax1.set_xticklabels(["10", "20", "50", "100", "200", "500"])
    ax1.set_xlabel("Tempo di ritorno $T_r$ (anni, scala log)")
    ax1.set_ylabel("PML aggregata (Mld €)")
    ax1.set_title("(a) Curve di eccedenza aggregate ($T_r$ = 10…500 anni)", fontsize=11)
    ax1.legend(fontsize=9, loc="upper left")
    _style(ax1)

    scenarios = ["Proxy 450k €/UL", "Empirico\n(ISTAT+OMI+Catasto)", "SSP5-8.5\n+ compound"]
    vars_mld = [var_base, var_emp, var_ssp585]
    layers = np.array([ppp_var_layers(v * MLD) for v in vars_mld]) / MLD
    xpos = np.arange(len(scenarios))
    bottom = np.zeros(len(scenarios))
    for i, (name, color) in enumerate([("1. Ritenzione Impresa (0–2 Mld €)", C_GREEN),
                                        ("2. Cat XL Assicuratore (2–17 Mld €)", C_ORANGE),
                                        ("3. Backstop Stato (>17 Mld €)", C_RED)]):
        ax2.bar(xpos, layers[:, i], bottom=bottom, width=0.55, color=color, label=name, zorder=3)
        for j in range(len(scenarios)):
            if layers[j, i] > 1.2:
                ax2.text(xpos[j], bottom[j] + layers[j, i] / 2, f"{layers[j, i]:.1f}\n({layers[j, i]/vars_mld[j]*100:.0f}%)",
                         ha="center", va="center", fontsize=8.5, color="white", fontweight="bold")
        bottom += layers[:, i]
    ax2.set_xticks(xpos)
    ax2.set_xticklabels(scenarios, fontsize=9.5)
    ax2.set_ylabel("VaR 99,5% assorbito (Mld €)")
    ax2.set_title("(b) Risk layering PPP — VaR 99,5% per layer (soglie 2/15 Mld €)", fontsize=11)
    ax2.legend(fontsize=8.5, loc="upper left")
    _style(ax2)

    fig.tight_layout()
    path = outdir / "fig2_tail_ep_and_ppp_layering.png"
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig3_basin_euler_concentration(data: dict[str, pd.DataFrame], outdir: Path) -> Path:
    euler = data["euler"].copy()
    euler["share_value_pct"] = euler["total_value_eur"] / euler["total_value_eur"].sum() * 100
    top = euler.nlargest(12, "euler_tvar995_eur").iloc[::-1]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.6))
    ypos = np.arange(len(top))
    ax1.barh(ypos, top["euler_tvar995_eur"] / MLD, color=C_BLUE, height=0.62, zorder=3,
             label="Euler TVaR 99,5% (Mld €)")
    ax1.set_yticks(ypos)
    ax1.set_yticklabels([str(b) for b in top["pfaf_id"]], fontsize=9)
    ax1.set_xlabel("Contributo di coda (Mld €)")
    ax1b = ax1.twiny()
    ax1b.plot(top["share_value_pct"], ypos, "D", color=C_ORANGE, markersize=6, zorder=4,
              label="Quota di esposizione (%)")
    ax1b.set_xlabel("Quota di esposizione (%)", color=C_ORANGE)
    ax1b.tick_params(axis="x", colors=C_ORANGE)
    ax1b.set_xlim(0, max(top["share_value_pct"].max() * 1.25, 1.0))
    ax1.set_title("(a) Top 12 bacini per Euler TVaR vs quota di esposizione", fontsize=11)
    _style(ax1)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1b.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, fontsize=8.5, loc="lower right")

    ax2.scatter(euler["share_aal_pct"], euler["share_tvar_pct"], s=42, color=C_BLUE,
                alpha=0.75, zorder=3, label="44 bacini")
    lim = max(euler["share_aal_pct"].max(), euler["share_tvar_pct"].max()) * 1.12
    ax2.plot([0, lim], [0, lim], color=C_GREY, linestyle="--", linewidth=1.2, label="TCI = 1 (bisettrice)")
    lab = euler[euler["tail_concentration_idx"] >= 1.05].copy()
    pts = lab[["share_aal_pct", "share_tvar_pct"]].to_numpy(float).copy()
    txt = [f"{int(r['pfaf_id'])}\nTCI={r['tail_concentration_idx']:.2f}" for _, r in lab.iterrows()]
    # repulsione semplice delle etichette (in coordinate dati)
    for _ in range(60):
        moved = False
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                d = pts[j] - pts[i]
                dist = np.hypot(d[0], d[1])
                if dist < 2.2:
                    push = (2.2 - dist) / 2 + 0.05
                    direction = d / dist if dist > 1e-9 else np.array([0.3, 0.3])
                    pts[i] -= direction * push
                    pts[j] += direction * push
                    moved = True
        if not moved:
            break
    for (px, py), t, (ox, oy) in zip(pts, txt, lab[["share_aal_pct", "share_tvar_pct"]].to_numpy(float)):
        ax2.annotate(t, xy=(ox, oy), xytext=(px, py), fontsize=8,
                     arrowprops=dict(arrowstyle="-", color=C_GREY, linewidth=0.6))
    ax2.set_xlabel("Quota AAL (%)")
    ax2.set_ylabel("Quota TVaR 99,5% (%)")
    ax2.set_xlim(0, lim)
    ax2.set_ylim(0, lim)
    ax2.set_title("(b) Quota AAL vs quota TVaR 99,5% — TCI", fontsize=11)
    ax2.legend(fontsize=9, loc="upper left")
    _style(ax2)

    fig.tight_layout()
    path = outdir / "fig3_basin_euler_concentration.png"
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig4_tornado_sensitivity(data: dict[str, pd.DataFrame], outdir: Path) -> Path:
    confronto = data["confronto"]
    stress = data["stress"]
    copula = data["copula"]
    cv = data["cv"]

    baseline = float(confronto.loc["VaR99.5_EUR", "empirica_ISTAT_OMI_CATASTO"]) / MLD
    var_gauss = float(copula.loc[copula["copula"] == "gaussian", "pml_var995_eur"].iloc[0]) / MLD
    var_proxy = float(confronto.loc["VaR99.5_EUR", "baseline_450k"]) / MLD
    var_cv2 = float(cv.loc[cv["cv"] == 2.0, "pml_var995_eur"].iloc[0]) / MLD
    ssp245 = float(stress.loc[stress["scenario"] == "2_SSP245_Solo_NonStaz", "pml_var995_eur"].iloc[0]) / MLD
    ssp245c = float(stress.loc[stress["scenario"] == "3_SSP245_NonStaz_Compound", "pml_var995_eur"].iloc[0]) / MLD
    ssp585c = float(stress.loc[stress["scenario"] == "4_SSP585_NonStaz_Compound", "pml_var995_eur"].iloc[0]) / MLD

    drivers = [
        ("SSP5-8.5 non-stazionario + compound", ssp585c),
        ("SSP2-4.5 non-stazionario + compound", ssp245c),
        ("SSP2-4.5 solo non-stazionario", ssp245),
        ("Eterogeneità intra-comunale CV = 2,0 (lognormale)", var_cv2),
        ("Proxy uniforme 450k €/UL (vs calibrazione empirica)", var_proxy),
        ("Copula Gaussiana λ_U = 0 (model risk, CRN)", var_gauss),
    ]
    drivers.sort(key=lambda d: d[1] - baseline)
    labels = [d[0] for d in drivers]
    delta_pct = np.array([(d[1] / baseline - 1.0) * 100.0 for d in drivers])
    delta_mld = np.array([d[1] - baseline for d in drivers])

    fig, ax = plt.subplots(figsize=(11.5, 5.6))
    ypos = np.arange(len(drivers))
    colors = [C_RED if v >= 0 else C_BLUE for v in delta_pct]
    ax.barh(ypos, delta_pct, color=colors, height=0.6, zorder=3)
    ax.axvline(0.0, color="black", linewidth=1.1)
    for y, dp, dm in zip(ypos, delta_pct, delta_mld):
        if dp >= 0:
            ax.text(dp + 0.8, y, f"+{dp:.1f}%  (+{dm:.2f} Mld €)", va="center", fontsize=9.5, color=C_RED)
        else:
            ax.text(dp - 0.8, y, f"{dp:.1f}%  ({dm:.2f} Mld €)", va="center", ha="right", fontsize=9.5, color=C_BLUE)
    ax.set_yticks(ypos)
    ax.set_yticklabels(labels, fontsize=9.5)
    ax.set_xlabel(f"Scostamento del VaR 99,5% rispetto alla baseline empirica ({baseline:.2f} Mld €) — % e Mld €")
    ax.set_title("Tornado — sensitività del VaR 99,5% nazionale (copula, esposizione, clima)", fontsize=11.5)
    _style(ax)
    fig.tight_layout()
    path = outdir / "fig4_tornado_sensitivity.png"
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig5_model_risk_decomposition(outdir_national: Path, outdir: Path) -> Path:
    from water_risk.model_risk_decomposition import build_model_risk_decomposition

    dec = build_model_risk_decomposition(outdir_national)
    baseline = float(dec["baseline_var995_eur"].iloc[0]) / MLD
    type_colors = {
        "specification": C_RED,
        "scenario": C_ORANGE,
        "dependence": C_PURPLE,
        "exposure": C_BLUE,
        "numerical": C_GREY,
    }
    fig, ax = plt.subplots(figsize=(11.5, 5.8))
    ypos = np.arange(len(dec))[::-1]
    for y, (_, r) in zip(ypos, dec.iterrows()):
        lo, hi = r["min_var995_eur"] / MLD, r["max_var995_eur"] / MLD
        c = type_colors.get(r["uncertainty_type"], C_BLUE)
        ax.plot([lo, hi], [y, y], color=c, linewidth=6, solid_capstyle="round", alpha=0.85, zorder=3)
        ax.plot([lo, hi], [y, y], "o", color=c, markersize=7, zorder=4)
        ax.text(lo, y + 0.28, f"{lo:.2f}", ha="center", fontsize=9, color=c)
        ax.text(hi, y + 0.28, f"{hi:.2f}", ha="center", fontsize=9, color=c)
        ax.text(hi + 0.6, y, f"spread {r['relative_spread_pct']:.1f}%", va="center", fontsize=9, color=c, style="italic")
    ax.axvline(baseline, color="black", linestyle="--", linewidth=1.3, zorder=2)
    ax.text(baseline, len(dec) - 0.35, f" baseline VaR$_{{99,5\\%}}$ = {baseline:.2f} Mld €", fontsize=9.5, fontweight="bold")
    ax.set_yticks(ypos)
    ax.set_yticklabels([f"{r['dimension']}\n[{r['uncertainty_type']}]" for _, r in dec.iterrows()], fontsize=9)
    ax.set_xlabel("VaR 99,5% model-implied (Mld €) — intervallo [min, max] per dimensione di incertezza")
    ax.set_title("Model risk decomposition — relative VaR spread vs baseline (structural vs numerical)", fontsize=11.5)
    handles = [plt.Line2D([0], [0], color=c, linewidth=5, label=t) for t, c in type_colors.items()]
    ax.legend(handles=handles, fontsize=8.5, loc="lower right", title="uncertainty_type")
    _style(ax)
    fig.tight_layout()
    path = outdir / "fig5_model_risk_decomposition.png"
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def main(argv: list[str] | None = None) -> list[Path]:
    parser = argparse.ArgumentParser(description="Genera le 4 tavole in docs/figures/")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_FIGDIR)
    parser.add_argument("--output-national", type=Path, default=OUT_NATIONAL)
    parser.add_argument("--parquet", type=Path, default=NATIONAL_PARQUET)
    args = parser.parse_args(argv)

    args.outdir.mkdir(parents=True, exist_ok=True)
    data = _load_inputs(args.output_national)
    paths = [
        fig1_glm_relativities_lorenz(data, args.parquet, args.outdir),
        fig2_tail_ep_and_ppp_layering(data, args.outdir),
        fig3_basin_euler_concentration(data, args.outdir),
        fig4_tornado_sensitivity(data, args.outdir),
        fig5_model_risk_decomposition(args.output_national, args.outdir),
    ]
    for p in paths:
        print(f"scritto: {p} ({p.stat().st_size / 1024:.0f} KB)")
    return paths


if __name__ == "__main__":
    main()
