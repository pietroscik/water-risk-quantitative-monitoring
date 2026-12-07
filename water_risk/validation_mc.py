"""Fase 1 del ciclo di validazione statistica: stabilita' Monte Carlo nazionale.

Per ogni (seed, n_sim) sul portafoglio nazionale reale (7.516 comuni):
AAL, VaR 99,5%, TVaR 99,5% + intervallo di confidenza del quantile basato su
statistiche d'ordine (binomiale esatta sulla coda 0,5%).

Separa la variabilita' NUMERICA (tra seed / al crescere di N) da quella
parametrica e di specificazione (affrontate nelle fasi 3 e 5).

Uso: python -m water_risk.validation_mc --seeds 42 137 ... --n-sims 20000 50000 100000
  -> output_national/validation_mc_stability.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom

from water_risk.aal import compute_portfolio_aal
from water_risk.montecarlo import build_ep_losses_matrix, factorize_basins, run_portfolio_mc

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "output_national" / "validation_mc_stability.csv"
DEFAULT_SEEDS = [42, 137, 2024, 7, 99, 11, 23, 31, 555, 777]


def tail_freq_binomial_interval(n: int, p: float = 0.995, alpha: float = 0.05) -> tuple[float, float]:
    """Intervallo centrale binomiale sulla FREQUENZA di coda (1-p), NON un IC del VaR:
    estremi dei conteggi attesi di superamenti sotto Binomiale(n, p), in frequenze."""
    lo_p = binom.ppf(alpha / 2, n, p) / n
    hi_p = binom.ppf(1 - alpha / 2, n, p) / n
    return float(1 - hi_p), float(1 - lo_p)


def var995_order_statistic_ci(losses: np.ndarray, p: float = 0.995, alpha: float = 0.05) -> tuple[float, float]:
    """IC 95% del VaR in EURO via statistiche d'ordine: se B~Binomiale(N,p),
    gli indici estremi sono i quantili binomiali di B (convenzione 1-based)."""
    x = np.sort(np.asarray(losses, dtype=np.float64))
    n = x.shape[0]
    j = max(int(binom.ppf(alpha / 2, n, p)), 1)      # estremo inferiore (1-based)
    k = min(int(binom.ppf(1 - alpha / 2, n, p)), n)  # estremo superiore
    return float(x[j - 1]), float(x[k - 1])


def es_tail(losses: np.ndarray, p: float = 0.995) -> tuple[float, int]:
    """TVaR/ES empirico al livello p con massa di coda ESATTAMENTE 1-p:
    peso frazionario sull'osservazione di confine. Ritorna (ES, n_oss_coda_eff)."""
    x = np.sort(np.asarray(losses, dtype=np.float64))
    n = x.shape[0]
    k = int(np.floor(p * n))               # numero di oss. oltre il quantile (parte intera)
    frac = p * n - k                       # peso frazionario sul confine
    tail_sum = float(x[k:].sum()) + frac * float(x[k - 1]) if k < n else float(x[k:].sum())
    es = tail_sum / ((1 - p) * n)
    return float(es), int(round((1 - p) * n))


def run_mc_stability(
    parquet: Path | str = REPO_ROOT / "data/national/italy_municipal_water_risk.parquet",
    seeds: list[int] | None = None,
    n_sims_list: list[int] | None = None,
    batch_size: int = 500,
) -> pd.DataFrame:
    seeds = seeds or DEFAULT_SEEDS
    n_sims_list = n_sims_list or [20_000, 50_000, 100_000]
    df = pd.read_parquet(parquet)
    emp = df.copy()
    if "asset_value_empirical_eur" in emp.columns:
        emp["asset_value_eur"] = emp["asset_value_empirical_eur"].astype(float)
        emp["vulnerabilita"] = emp["vulnerabilita_settoriale"].astype(float)
    gdf = compute_portfolio_aal(emp)
    ep = build_ep_losses_matrix(gdf)
    bc, uniq = factorize_basins(gdf)
    rows = []
    for n in n_sims_list:
        lo_exc, hi_exc = tail_freq_binomial_interval(n)
        for seed in seeds:
            losses = run_portfolio_mc(ep, bc, len(uniq), n_sim=n, batch_size=batch_size, seed=seed)
            var = float(np.percentile(losses, 99.5))
            ci_lo, ci_hi = var995_order_statistic_ci(losses)
            tvar, n_tail_eff = es_tail(losses)
            n_tail_actual = int((losses >= var).sum())
            rows.append({
                "n_sim": n, "seed": seed,
                "aal_mc_eur": round(float(np.mean(losses)), 2),
                "pml_var995_eur": round(var, 2),
                "var995_ci95_lo_eur": round(ci_lo, 2),
                "var995_ci95_hi_eur": round(ci_hi, 2),
                "tvar995_eur": round(tvar, 2),
                "tail_count_actual": n_tail_actual,
                "tail_probability_actual": round(n_tail_actual / n, 6),
                "n_oss_in_coda_attese": int(0.005 * n),
                "tail_freq_binomial_lo": round(lo_exc, 6),   # intervallo su FREQUENZA di coda,
                "tail_freq_binomial_hi": round(hi_exc, 6),   # NON un IC del VaR
            })
            print(f"n={n} seed={seed} VaR={var/1e9:.2f} [{ci_lo/1e9:.2f}-{ci_hi/1e9:.2f}] TVaR={tvar/1e9:.2f} Mld", flush=True)
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Riepilogo per n_sim: media/std/min/max del VaR tra seed + CI coda."""
    g = df.groupby("n_sim")["pml_var995_eur"]
    out = pd.DataFrame({
        "n_sim": g.size().index,
        "n_seed": g.size().values,
        "var995_mean_eur": g.mean().round(2).values,
        "var995_std_eur": g.std().round(2).values,
        "var995_min_eur": g.min().round(2).values,
        "var995_max_eur": g.max().round(2).values,
        "var995_cv_pct": (g.std() / g.mean() * 100).round(3).values,
        "tvar995_mean_eur": df.groupby("n_sim")["tvar995_eur"].mean().round(2).values,
    })
    return out


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description="Stabilita' Monte Carlo nazionale (Fase 1)")
    parser.add_argument("--parquet", type=Path, default=REPO_ROOT / "data/national/italy_municipal_water_risk.parquet")
    parser.add_argument("--seeds", type=int, nargs="+", default=DEFAULT_SEEDS)
    parser.add_argument("--n-sims", type=int, nargs="+", default=[20_000, 50_000, 100_000])
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    df = run_mc_stability(args.parquet, args.seeds, args.n_sims, args.batch_size)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    summ = summarize(df)
    summ_path = args.out.with_name("validation_mc_stability_summary.csv")
    summ.to_csv(summ_path, index=False)
    print(f"scritto: {args.out}\n{summ.to_string(index=False)}")
    return args.out


if __name__ == "__main__":
    main()
