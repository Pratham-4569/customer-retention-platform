"""FastAPI backend for decision intelligence platform."""
import os
import sys
import shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI, Query, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
from src.db.connection import read_sql, engine
from src.db.sql_dialect import round_col, bool_true
from src.pipeline.orchestrator import run_full_pipeline
from src.data.real_dataset_loader import import_real_dataset
from config.settings import get_settings

settings = get_settings()
app = FastAPI(
    title="Customer Retention & Budget Optimization API",
    description="Decision intelligence platform for churn, CLV, retention, and budget optimization",
    version="2.0.0",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class PipelineRequest(BaseModel):
    n_customers: int = 5000
    generate: bool = True
    use_real_data: bool = False
    real_data_path: str | None = None


@app.get("/")
def root():
    return {
        "status": "ok",
        "platform": "Customer Retention & Budget Optimization",
        "model": "XGBoost + SHAP",
        "docs": "/docs",
    }


@app.get("/api/kpis/executive")
def executive_kpis():
    df = read_sql("SELECT * FROM vw_executive_kpis")
    return df.iloc[0].to_dict() if len(df) else {}


@app.get("/api/segments")
def get_segments():
    return read_sql(f"""
        SELECT segment_name, COUNT(*) as customer_count,
               {round_col('AVG(cs.churn_probability)')} as avg_churn
        FROM customer_segments seg
        LEFT JOIN churn_scores cs ON seg.customer_id = cs.customer_id
        GROUP BY segment_name ORDER BY customer_count DESC
    """).to_dict(orient="records")


@app.get("/api/churn/distribution")
def churn_distribution():
    return read_sql(f"""
        SELECT risk_level, COUNT(*) as count,
               {round_col('AVG(churn_probability)')} as avg_probability
        FROM churn_scores
        GROUP BY risk_level ORDER BY avg_probability DESC
    """).to_dict(orient="records")


@app.get("/api/churn/shap")
def shap_importance():
    path = os.path.join(settings.processed_data_dir, "shap_feature_importance.csv")
    if os.path.exists(path):
        return pd.read_csv(path).to_dict(orient="records")
    return read_sql(f"""
        SELECT top_driver_1 as driver_label, COUNT(*) as impact_count
        FROM churn_scores WHERE top_driver_1 IS NOT NULL
        GROUP BY top_driver_1 ORDER BY impact_count DESC LIMIT 10
    """).to_dict(orient="records")


@app.get("/api/clv/summary")
def clv_summary():
    return read_sql(f"""
        SELECT
            {round_col('AVG(historical_value)', 2)} as avg_historical,
            {round_col('AVG(predicted_value)', 2)} as avg_predicted,
            {round_col('AVG(total_clv)', 2)} as avg_clv,
            {round_col('MAX(total_clv)', 2)} as max_clv
        FROM clv_estimates
    """).iloc[0].to_dict()


@app.get("/api/retention/top")
def top_retention_targets(limit: int = Query(50, le=500)):
    return read_sql(f"""
        SELECT customer_id, segment_name, churn_probability, clv,
               recommended_action, offer_type, estimated_offer_cost,
               expected_roi, priority_score
        FROM retention_recommendations
        WHERE should_target = {bool_true()}
        ORDER BY priority_score DESC LIMIT {limit}
    """).to_dict(orient="records")


@app.get("/api/budget/allocation")
def budget_allocation():
    return read_sql("""
        SELECT * FROM budget_allocations
        ORDER BY allocated_at DESC, budget_amount DESC
        LIMIT 20
    """).to_dict(orient="records")


@app.get("/api/scenarios")
def scenarios():
    return read_sql("""
        SELECT scenario_name, scenario_type, retention_impact_pct,
               revenue_impact, roi_impact, customers_saved
        FROM scenario_results
        ORDER BY run_at DESC LIMIT 10
    """).to_dict(orient="records")


@app.get("/api/customers/{customer_id}")
def customer_detail(customer_id: str):
    return read_sql("""
        SELECT c.customer_id, c.age, c.gender, c.geography, c.tenure_months, c.is_active,
               seg.segment_name, cs.churn_probability, cs.risk_level,
               cs.top_driver_1, cs.top_driver_2, cs.top_driver_3,
               clv.historical_value, clv.predicted_value, clv.total_clv,
               rr.recommended_action, rr.offer_type, rr.estimated_offer_cost, rr.expected_roi
        FROM customers c
        LEFT JOIN customer_segments seg ON c.customer_id = seg.customer_id
        LEFT JOIN churn_scores cs ON c.customer_id = cs.customer_id
        LEFT JOIN clv_estimates clv ON c.customer_id = clv.customer_id
        LEFT JOIN retention_recommendations rr ON c.customer_id = rr.customer_id
        WHERE c.customer_id = :cid
        LIMIT 1
    """, {"cid": customer_id}).to_dict(orient="records")


@app.post("/api/pipeline/run")
def run_pipeline(req: PipelineRequest):
    result = run_full_pipeline(
        n_customers=req.n_customers,
        generate=req.generate,
        use_real_data=req.use_real_data,
        real_data_path=req.real_data_path,
    )
    return result["summary"]


@app.post("/api/data/import")
async def import_data(
    file: UploadFile = File(...),
    run_pipeline_after: bool = Form(True),
):
    """Upload real dataset (CSV/Excel) and optionally run full pipeline."""
    import_dir = os.path.join(settings.data_dir, "import")
    os.makedirs(import_dir, exist_ok=True)
    dest = os.path.join(import_dir, file.filename)
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)

    datasets = import_real_dataset(source_path=dest)
    summary = {"files_imported": list(datasets.keys()), "rows": {k: len(v) for k, v in datasets.items()}}

    if run_pipeline_after:
        result = run_full_pipeline(use_real_data=True, generate=False)
        summary["pipeline"] = result["summary"]

    return summary
