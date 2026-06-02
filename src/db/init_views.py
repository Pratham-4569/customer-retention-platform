"""Create KPI view after pipeline (SQLite-compatible)."""
from sqlalchemy import text
from src.db.connection import engine


def create_kpi_view():
    is_sqlite = str(engine.url).startswith("sqlite")
    if not is_sqlite:
        return  # PostgreSQL schema.sql already has the view

    sql = """
    CREATE VIEW IF NOT EXISTS vw_executive_kpis AS
    SELECT
        (SELECT COUNT(*) FROM customers) AS total_customers,
        (SELECT COUNT(*) FROM customers WHERE is_active = 1) AS active_customers,
        (SELECT COUNT(DISTINCT customer_id) FROM churn_events) AS churned_customers,
        ROUND(
            CAST((SELECT COUNT(DISTINCT customer_id) FROM churn_events) AS REAL) /
            NULLIF((SELECT COUNT(*) FROM customers), 0) * 100, 2
        ) AS churn_rate_pct,
        (SELECT COALESCE(SUM(amount), 0) FROM transactions) AS total_revenue,
        (SELECT COALESCE(AVG(total_clv), 0) FROM clv_estimates) AS avg_clv,
        (SELECT COALESCE(AVG(expected_roi), 0) FROM budget_allocations) AS avg_campaign_roi
    """
    with engine.connect() as conn:
        conn.execute(text("DROP VIEW IF EXISTS vw_executive_kpis"))
        conn.execute(text(sql))
        conn.commit()
