"""Master pipeline orchestrator - runs full decision intelligence workflow."""
import time
from src.etl.pipeline import run_etl
from src.analytics.segmentation import run_segmentation
from src.analytics.churn_prediction import run_churn_prediction
from src.analytics.clv_engine import estimate_clv
from src.analytics.retention_recommendation import run_retention_recommendations
from src.analytics.budget_optimization import optimize_budget
from src.analytics.scenario_planning import run_scenarios
from config.settings import get_settings
from src.db.init_views import create_kpi_view

settings = get_settings()


def run_full_pipeline(
    n_customers: int = 5000,
    generate: bool = True,
    use_real_data: bool = False,
    real_data_path: str | None = None,
) -> dict:
    """Execute end-to-end: ETL → Analytics → Optimization → Scenarios."""
    start = time.time()
    print("=" * 60)
    print("CUSTOMER RETENTION & BUDGET OPTIMIZATION PLATFORM")
    print("=" * 60)

    # Layer 1: Data Engineering
    print("\n[1/6] ETL Pipeline...")
    features = run_etl(
        n_customers=n_customers,
        generate=generate and not use_real_data,
        reset_db=True,
        use_real_data=use_real_data,
        real_data_path=real_data_path,
    )

    # Layer 2: Customer Segmentation
    print("\n[2/6] Customer Segmentation...")
    features = run_segmentation(features)

    # Layer 3: Churn Prediction
    print("\n[3/6] Churn Prediction...")
    features = run_churn_prediction(features)

    # Layer 4: CLV Estimation
    print("\n[4/6] Customer Lifetime Value...")
    features = estimate_clv(features)

    # Layer 5: Retention Recommendations
    print("\n[5/6] Retention Recommendations...")
    features = run_retention_recommendations(features)

    # Layer 6: Budget Optimization
    print("\n[6/6] Budget Optimization & Scenarios...")
    budget = optimize_budget(features)
    scenarios = run_scenarios(features)
    create_kpi_view()

    elapsed = time.time() - start
    summary = {
        "customers_processed": len(features),
        "segments": features["segment_name"].nunique() if "segment_name" in features else 0,
        "avg_churn_probability": round(features["churn_probability"].mean(), 4),
        "avg_clv": round(features["total_clv"].mean(), 2),
        "customers_to_target": int(features["should_target"].sum()) if "should_target" in features else 0,
        "total_budget": settings.retention_budget,
        "elapsed_seconds": round(elapsed, 2),
    }

    print("\n" + "=" * 60)
    print("PIPELINE COMPLETE")
    print("=" * 60)
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print(f"\nTotal time: {elapsed:.1f}s")
    return {"features": features, "budget": budget, "scenarios": scenarios, "summary": summary}
