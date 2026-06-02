"""
Import real-world customer datasets into platform schema.

Supported formats:
  1. Standard multi-file CSVs in data/raw/ (customers.csv, subscriptions.csv, ...)
  2. Single wide CSV (e.g. Telco Customer Churn) via data/import/customer_churn.csv
  3. Excel workbook with sheets matching table names
"""
import os
import pandas as pd
import numpy as np
from config.settings import get_settings

settings = get_settings()

# Column aliases for auto-mapping wide files
COLUMN_ALIASES = {
    "customer_id": ["customer_id", "customerid", "customer id", "customerID", "id", "account_id"],
    "age": ["age", "customer_age"],
    "gender": ["gender", "sex"],
    "geography": ["geography", "region", "state", "location", "country"],
    "tenure_months": ["tenure_months", "tenure", "months_tenure"],
    "plan_type": ["plan_type", "plan", "internet_service", "product"],
    "contract_type": ["contract_type", "contract", "agreement"],
    "monthly_charges": ["monthly_charges", "monthlycharges", "monthlycharge", "monthly charge", "monthly_fee"],
    "total_charges": ["total_charges", "totalcharges", "total charge", "lifetime_revenue"],
    "churn": ["churn", "churned", "is_churned", "churn_label", "attrition"],
}


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Map common column names to platform schema."""
    col_map = {}
    lower_cols = {c.lower().strip(): c for c in df.columns}
    for target, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias.lower() in lower_cols:
                col_map[lower_cols[alias.lower()]] = target
                break
    return df.rename(columns=col_map)


def load_telco_wide_csv(path: str) -> dict[str, pd.DataFrame]:
    """
    Convert single-file Telco-style churn dataset to platform tables.
    Compatible with IBM Telco Customer Churn and similar exports.
    """
    df = pd.read_csv(path)
    df = _normalize_columns(df)

    if "customer_id" not in df.columns:
        df["customer_id"] = [f"CUST_{i:06d}" for i in range(1, len(df) + 1)]

    today = pd.Timestamp.now().normalize()

    # Parse churn label
    churn_col = None
    for c in ["churn", "churned", "is_churned", "churn_label"]:
        if c in df.columns:
            churn_col = c
            break
    if churn_col:
        df["is_churned"] = df[churn_col].astype(str).str.lower().isin(
            ["yes", "true", "1", "churned", "y"]
        )
    else:
        df["is_churned"] = False

    df["is_active"] = ~df["is_churned"]
    def _col(name, default):
        if name in df.columns:
            return df[name]
        return pd.Series([default] * len(df))

    df["tenure_months"] = pd.to_numeric(_col("tenure_months", 12), errors="coerce").fillna(12).astype(int)
    df["monthly_charges"] = pd.to_numeric(_col("monthly_charges", 50), errors="coerce").fillna(50)
    df["age"] = pd.to_numeric(_col("age", 35), errors="coerce").fillna(35).astype(int)
    df["gender"] = _col("gender", "Unknown").fillna("Unknown")
    df["geography"] = _col("geography", "Unknown").fillna("Unknown")
    df["plan_type"] = _col("plan_type", "Standard").fillna("Standard")
    df["contract_type"] = _col("contract_type", "Month-to-month").fillna("Month-to-month")
    df["signup_date"] = today - pd.to_timedelta(df["tenure_months"] * 30, unit="D")

    customers = df[["customer_id", "age", "gender", "geography", "tenure_months", "signup_date", "is_active"]].copy()

    subscriptions = df[["customer_id", "plan_type", "contract_type", "monthly_charges"]].copy()
    subscriptions["start_date"] = customers["signup_date"]
    subscriptions["end_date"] = None
    subscriptions["is_current"] = df["is_active"]

    # Build transactions from tenure × monthly charges
    transactions = []
    for _, row in df.iterrows():
        months = max(1, int(row["tenure_months"]))
        for m in range(months):
            transactions.append({
                "customer_id": row["customer_id"],
                "transaction_date": row["signup_date"] + pd.Timedelta(days=30 * m),
                "amount": row["monthly_charges"],
                "payment_status": "Paid",
                "payment_method": "Auto-Debit",
            })
    transactions = pd.DataFrame(transactions)

    # Synthetic support from complaint proxies if present
    support = []
    complaint_cols = [c for c in df.columns if "complaint" in c.lower() or "service" in c.lower()]
    for _, row in df.iterrows():
        n_tickets = 2 if row.get("is_churned") else np.random.poisson(0.8)
        for _ in range(n_tickets):
            support.append({
                "customer_id": row["customer_id"],
                "ticket_date": row["signup_date"] + pd.Timedelta(days=np.random.randint(30, max(60, row["tenure_months"] * 30))),
                "category": "Service",
                "priority": "High" if row.get("is_churned") else "Low",
                "resolution_hours": 24.0,
                "satisfaction_score": 2.5 if row.get("is_churned") else 4.2,
                "is_complaint": bool(row.get("is_churned")),
            })
    support = pd.DataFrame(support) if support else pd.DataFrame(columns=[
        "customer_id", "ticket_date", "category", "priority", "resolution_hours", "satisfaction_score", "is_complaint"
    ])

    churn_events = df[df["is_churned"]][["customer_id"]].copy()
    if len(churn_events):
        days_ago = [int(x) for x in np.random.randint(1, 60, len(churn_events))]
        churn_events["churn_date"] = [today - pd.Timedelta(days=d) for d in days_ago]
        churn_events["churn_reason"] = "Attrition"
        churn_lookup = df.set_index("customer_id")["monthly_charges"]
        churn_events["revenue_lost"] = churn_events["customer_id"].map(churn_lookup) * 3

    campaigns = pd.DataFrame([{
        "campaign_id": 1, "campaign_name": "Imported Campaign",
        "campaign_type": "Email", "offer_type": "Discount",
        "offer_cost": 200.0, "start_date": today - pd.Timedelta(days=90),
        "end_date": today - pd.Timedelta(days=30),
        "target_segment": "All", "budget_allocated": 100000.0,
    }])

    responses = pd.DataFrame([{
        "customer_id": cid, "campaign_id": 1,
        "response_date": today - pd.Timedelta(days=30),
        "responded": False, "accepted_offer": False, "revenue_generated": 0,
    } for cid in df["customer_id"].sample(min(500, len(df)), random_state=42)])

    return {
        "customers": customers,
        "subscriptions": subscriptions,
        "transactions": transactions,
        "support_tickets": support,
        "marketing_campaigns": campaigns,
        "customer_responses": responses,
        "churn_events": churn_events if len(churn_events) else pd.DataFrame(columns=["customer_id", "churn_date", "churn_reason", "revenue_lost"]),
    }


def load_from_excel(path: str) -> dict[str, pd.DataFrame]:
    """Load multi-sheet Excel workbook."""
    xl = pd.ExcelFile(path)
    mapping = {
        "customers": ["customers", "customer", "cust"],
        "subscriptions": ["subscriptions", "subscription", "subs"],
        "transactions": ["transactions", "transaction", "payments"],
        "support_tickets": ["support_tickets", "support", "tickets"],
        "marketing_campaigns": ["marketing_campaigns", "campaigns"],
        "customer_responses": ["customer_responses", "responses"],
        "churn_events": ["churn_events", "churn"],
    }
    datasets = {}
    sheet_names_lower = {s.lower(): s for s in xl.sheet_names}
    for table, aliases in mapping.items():
        for alias in aliases:
            if alias in sheet_names_lower:
                datasets[table] = pd.read_excel(path, sheet_name=sheet_names_lower[alias])
                break
    return datasets


def import_real_dataset(
    source_path: str | None = None,
    output_dir: str | None = None,
) -> dict[str, pd.DataFrame]:
    """
    Import real data and save as standard raw CSVs for ETL.
    Returns datasets dict.
    """
    output_dir = output_dir or settings.raw_data_dir
    os.makedirs(output_dir, exist_ok=True)
    import_dir = os.path.join(settings.data_dir, "import")
    os.makedirs(import_dir, exist_ok=True)

    # Auto-detect source
    if source_path is None:
        for candidate in [
            os.path.join(import_dir, "customer_churn.csv"),
            os.path.join(import_dir, "telco_churn.csv"),
            os.path.join(import_dir, "customers_wide.csv"),
            os.path.join(settings.data_dir, "customer_churn.csv"),
        ]:
            if os.path.exists(candidate):
                source_path = candidate
                break

    if source_path is None:
        raise FileNotFoundError(
            f"No real dataset found. Place CSV at {import_dir}/customer_churn.csv "
            "or pass source_path=..."
        )

    print(f"Importing real dataset from: {source_path}")
    ext = os.path.splitext(source_path)[1].lower()

    if ext in (".xlsx", ".xls"):
        datasets = load_from_excel(source_path)
        if "customers" not in datasets:
            raise ValueError("Excel must contain a 'customers' sheet or equivalent.")
    elif ext == ".csv":
        # Try wide format first; fall back to standard single-table customers
        df_test = pd.read_csv(source_path, nrows=5)
        df_test = _normalize_columns(df_test)
        has_churn = any(c in df_test.columns for c in ["churn", "churned", "is_churned"])
        has_subscription = "monthly_charges" in df_test.columns or "plan_type" in df_test.columns
        if has_churn or has_subscription:
            datasets = load_telco_wide_csv(source_path)
        else:
            datasets = {"customers": pd.read_csv(source_path)}
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    for name, df in datasets.items():
        path = os.path.join(output_dir, f"{name}.csv")
        df.to_csv(path, index=False)
        print(f"  -> {path} ({len(df)} rows)")

    return datasets
