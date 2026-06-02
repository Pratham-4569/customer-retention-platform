"""Load processed data into PostgreSQL."""
import pandas as pd
from sqlalchemy import text
from src.db.connection import engine


def load_dataframe(df: pd.DataFrame, table: str, if_exists: str = "append"):
    """Load DataFrame to PostgreSQL table."""
    if df.empty:
        return 0
    # Truncate for fresh demo runs on core tables
    n = df.to_sql(table, engine, if_exists=if_exists, index=False, method="multi", chunksize=500)
    return len(df) if n is None else n


def truncate_analytical_tables():
    """Clear analytical outputs for re-run."""
    tables = [
        "retention_recommendations", "budget_allocations", "scenario_results",
        "churn_scores", "clv_estimates", "customer_segments",
    ]
    with engine.connect() as conn:
        for t in tables:
            conn.execute(text(f"TRUNCATE TABLE {t} RESTART IDENTITY CASCADE"))
        conn.commit()


def truncate_all_tables():
    """Full reset for demo."""
    tables = [
        "retention_recommendations", "budget_allocations", "scenario_results",
        "churn_scores", "clv_estimates", "customer_segments",
        "customer_responses", "churn_events", "support_tickets",
        "transactions", "subscriptions", "marketing_campaigns", "customers",
    ]
    is_sqlite = str(engine.url).startswith("sqlite")
    with engine.connect() as conn:
        if is_sqlite:
            for t in tables:
                try:
                    conn.execute(text(f"DROP TABLE IF EXISTS {t}"))
                except Exception:
                    pass
        else:
            for t in tables:
                try:
                    conn.execute(text(f"TRUNCATE TABLE {t} RESTART IDENTITY CASCADE"))
                except Exception:
                    pass
        conn.commit()
