"""CLI: esegue la pipeline completa water-risk-quantitative-monitoring."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from water_risk.aal import compute_portfolio_aal
from water_risk.benchmark import generate_benchmark_portfolio
from water_risk.bayesian import bayesian_hazard_update
from water_risk.data import generate_sample_portfolio
from water_risk.loss_engine import total_loss_engine
from water_risk.ppp import risk_layering
from water_risk.settings import load_config
from water_risk.euler import allocation_report, compute_euler_allocation
from water_risk.montecarlo import (
    build_ep_losses_matrix,
    export_ep_curve,
    factorize_basins,
    portfolio_metrics,
    run_portfolio_mc,
    sensitivity_analysis,
)
from water_risk.scenarios import run_climate_stress_test
from water_risk.scoring import score_portfolio


def run_pipeline(
    output_dir: str = "output",
    n_assets: int = 60,
    n_sim: int = 100_000,
    seed: int = 42,
    benchmark: bool = False,
    portfolio: "pd.DataFrame | None" = None,
) -> dict:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    if portfolio is not None:
        pass
    elif benchmark:
        cfg = load_config()
        n_assets = cfg.get("benchmark_portfolio", {}).get("n_assets", 800)
        seed = cfg.get("benchmark_portfolio", {}).get("seed", 42)
        portfolio = generate_benchmark_portfolio(n_assets=n_assets, seed=seed)
    else:
        portfolio = generate_sample_portfolio(n_assets=n_assets, seed=seed)
    bayes = bayesian_hazard_update(portfolio)
    bayes.to_csv(out / "bayesian_hazard_update.csv", index=False)
    scored = score_portfolio(portfolio)
    scored.to_csv(out / "water_risk_scored.csv", index=False)
    losses_bi = total_loss_engine(portfolio)
    losses_bi.to_csv(out / "loss_engine_stock_flow.csv", index=False)

    gdf_aal = compute_portfolio_aal(portfolio)
    gdf_aal.to_csv(out / "portfolio_aal.csv", index=False)

    basin_codes, unique_basins = factorize_basins(gdf_aal)
    ep_matrix = build_ep_losses_matrix(gdf_aal)

    losses = run_portfolio_mc(ep_matrix, basin_codes, len(unique_basins), n_sim=n_sim, seed=seed)
    metrics = portfolio_metrics(losses, ep_matrix, aal_analytical=gdf_aal["aal_eur"].sum())
    metrics.to_csv(out / "portfolio_metrics.csv")

    ep_curve = export_ep_curve(losses)
    ep_curve.to_csv(out / "curva_ep_aggregata.csv", index=False)

    sens = sensitivity_analysis(ep_matrix, basin_codes, len(unique_basins), n_sim=n_sim, seed=seed)
    sens.to_csv(out / "sensitivita_pml_var995.csv", index=False)

    euler_asset, port_metrics = compute_euler_allocation(
        ep_matrix, basin_codes, len(unique_basins), n_sim=n_sim, seed=seed
    )
    df_alloc_asset, df_alloc_basin = allocation_report(gdf_aal, euler_asset, port_metrics)
    df_alloc_asset.to_csv(out / "euler_allocation_asset.csv", index=False)
    df_alloc_basin.to_csv(out / "euler_allocation_bacini.csv", index=False)

    stress = run_climate_stress_test(gdf_aal, basin_codes, len(unique_basins), n_sim=n_sim, seed=seed)
    stress.to_csv(out / "stress_test_nonstaz_compound.csv", index=False)

    layering = risk_layering(losses, retention=5e7, cat_xl_limit=2e8)
    layering.to_csv(out / "risk_layering_ppp.csv", index=False)

    return {
        "scored": scored,
        "aal": gdf_aal,
        "metrics": metrics,
        "ep_curve": ep_curve,
        "sensitivity": sens,
        "allocation_asset": df_alloc_asset,
        "allocation_basin": df_alloc_basin,
        "stress": stress,
        "layering": layering,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Water-risk quantitative monitoring pipeline")
    parser.add_argument("--output-dir", default="output", help="Cartella di output")
    parser.add_argument("--n-assets", type=int, default=60, help="Numero di asset sintetici")
    parser.add_argument("--n-sim", type=int, default=100_000, help="Numero di simulazioni Monte Carlo")
    parser.add_argument("--seed", type=int, default=42, help="Seed per riproducibilita'")
    parser.add_argument("--benchmark", action="store_true", help="Usa il portafoglio benchmark italiano (config.yaml)")
    parser.add_argument("--real-pilot", type=str, default=None, metavar="PATH_PARQUET",
                        help="Usa il dataset reale del distretto pilota (data/pilot/pilot_assets.parquet)")
    parser.add_argument("--national-real", type=str, default=None, metavar="PATH_PARQUET",
                        help="Usa il dataset nazionale L1 (comuni italiani, italy_municipal_water_risk.parquet)")
    args = parser.parse_args()

    from datetime import datetime, timezone
    from water_risk.run_manifest import RUN_ID, capture_run_provenance

    real_path = args.real_pilot or args.national_real
    if real_path:
        # risolvi in assoluto: lettura, hashing e registrazione devono usare lo stesso percorso
        real_path = str(Path(real_path).resolve())
    run_id = RUN_ID if args.national_real else f"cli_run_{args.seed}_{args.n_sim}"
    started = datetime.now(timezone.utc).isoformat()  # PRIMA della simulazione
    status = "success"
    data_sha_at_load = None
    if real_path:
        import hashlib
        data_sha_at_load = hashlib.sha256(Path(real_path).read_bytes()).hexdigest()
    try:
        if real_path:
            portfolio = pd.read_parquet(real_path)
            print(f"Dati reali: {len(portfolio)} unita' da {real_path}")
            results = run_pipeline(output_dir=args.output_dir, n_sim=args.n_sim, seed=args.seed,
                                   portfolio=portfolio)
        else:
            results = run_pipeline(
                output_dir=args.output_dir, n_assets=args.n_assets, n_sim=args.n_sim, seed=args.seed,
                benchmark=args.benchmark,
            )
    except Exception:
        status = "failed"
        raise
    finally:
        # provenance runtime: record distinto, mai sovrascrive quello canonico
        data_sha_after = None
        if real_path:
            import hashlib
            data_sha_after = hashlib.sha256(Path(real_path).read_bytes()).hexdigest()
        rec_path = capture_run_provenance(
            run_id, results if status == "success" else {}, args.output_dir,
            n_sim=args.n_sim, seed=args.seed, started_at_utc=started, status=status,
            params={"benchmark": args.benchmark, "real": bool(real_path)},
            dataset_scope="national" if args.national_real else ("pilot" if args.real_pilot else "synthetic"),
            dataset_path=str(real_path) if real_path else None,
            data_sha256_at_load=data_sha_at_load,
            data_sha256_after_run=data_sha_after,
        )
        print(f"\nProvenance run registrata ({status}): {rec_path}")

    pd.set_option("display.width", 160)
    print("=== Score composito (top 5) ===")
    print(results["scored"][["asset_id", "classe_ispra", "c_wri", "water_risk_score"]].head())
    print("\n=== Metriche di portafoglio (Solvency II) ===")
    print(results["metrics"].to_string())
    print("\n=== Curva EP aggregata ===")
    print(results["ep_curve"].to_string(index=False))
    print("\n=== Stress test climatico (non-stazionarieta' + compound) ===")
    print(results["stress"].to_string(index=False))


if __name__ == "__main__":
    main()
