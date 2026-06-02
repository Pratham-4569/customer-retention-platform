"""Data cleaning, feature engineering, and aggregation."""
import numpy as np
import pandas as pd


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["age"] = df["age"].fillna(df["age"].median()).clip(18, 100)
    df["gender"] = df["gender"].fillna("Unknown")
    df["geography"] = df["geography"].fillna("Unknown")
    df["tenure_months"] = df["tenure_months"].fillna(0).astype(int)
    df["is_active"] = df["is_active"].fillna(True).astype(bool)
    return df.drop_duplicates(subset=["customer_id"])


def clean_subscriptions(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["monthly_charges"] = df["monthly_charges"].fillna(df["monthly_charges"].median())
    df["plan_type"] = df["plan_type"].fillna("Standard")
    df["contract_type"] = df["contract_type"].fillna("Month-to-month")
    return df


def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["amount"] = df["amount"].fillna(0).clip(lower=0)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"], errors="coerce")
    return df.dropna(subset=["transaction_date", "customer_id"])


def build_feature_matrix(
    customers: pd.DataFrame,
    subscriptions: pd.DataFrame,
    transactions: pd.DataFrame,
    support: pd.DataFrame,
    responses: pd.DataFrame,
    churn: pd.DataFrame,
) -> pd.DataFrame:
    """Build ML-ready feature matrix per customer."""
    sub = subscriptions.groupby("customer_id").agg(
        monthly_charges=("monthly_charges", "mean"),
        plan_type=("plan_type", "first"),
        contract_type=("contract_type", "first"),
    ).reset_index()

    txn = transactions.groupby("customer_id").agg(
        total_revenue=("amount", "sum"),
        txn_count=("amount", "count"),
        avg_payment=("amount", "mean"),
        late_payments=("payment_status", lambda x: (x == "Late").sum()),
    ).reset_index()

    sup = support.groupby("customer_id").agg(
        ticket_count=("ticket_id", "count") if "ticket_id" in support.columns else ("category", "count"),
        complaint_count=("is_complaint", "sum"),
        avg_satisfaction=("satisfaction_score", "mean"),
    ).reset_index()

    resp = responses.groupby("customer_id").agg(
        campaigns_received=("campaign_id", "count"),
        response_rate=("responded", "mean"),
        acceptance_rate=("accepted_offer", "mean"),
    ).reset_index()

    churned_ids = set(churn["customer_id"].unique()) if len(churn) else set()
    base = customers.merge(sub, on="customer_id", how="left")
    base = base.merge(txn, on="customer_id", how="left")
    base = base.merge(sup, on="customer_id", how="left")
    base = base.merge(resp, on="customer_id", how="left")

    base = base.fillna({
        "total_revenue": 0, "txn_count": 0, "avg_payment": 0, "late_payments": 0,
        "ticket_count": 0, "complaint_count": 0, "avg_satisfaction": 3.5,
        "campaigns_received": 0, "response_rate": 0, "acceptance_rate": 0,
        "monthly_charges": base["monthly_charges"].median() if "monthly_charges" in base else 500,
    })

    base["is_churned"] = base["customer_id"].isin(churned_ids).astype(int)
    base["churn_label"] = (~base["is_active"]).astype(int)

    # RFM
    base["recency"] = base["tenure_months"]
    base["frequency"] = base["txn_count"]
    base["monetary"] = base["total_revenue"]

    # Encode categoricals
    for col in ["gender", "geography", "plan_type", "contract_type"]:
        if col in base.columns:
            dummies = pd.get_dummies(base[col], prefix=col, drop_first=True)
            base = pd.concat([base, dummies], axis=1)

    return base
