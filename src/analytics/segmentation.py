"""Module 1: Customer Segmentation Engine (RFM + K-Means)."""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from src.db.connection import read_sql
from src.etl.load import load_dataframe

SEGMENT_LABELS = {
    0: ("High Value Loyal", "Top revenue, low churn risk, high engagement"),
    1: ("At Risk", "High value but elevated churn signals"),
    2: ("Price Sensitive", "Lower spend, responds to discounts"),
    3: ("Premium", "High monthly charges, long tenure"),
    4: ("Low Engagement", "Minimal usage and support interaction"),
}

# Canonical segments for budget optimization
CANONICAL_SEGMENTS = {
    "High Value Loyal Customers": "High Value Loyal",
    "High Value Loyal": "High Value Loyal",
    "At Risk Customers": "At Risk",
    "At Risk": "At Risk",
    "Price Sensitive Customers": "Price Sensitive",
    "Price Sensitive": "Price Sensitive",
    "Premium Customers": "Premium",
    "Premium": "Premium",
    "Low Engagement Customers": "Low Engagement",
    "Low Engagement": "Low Engagement",
}


def _assign_business_segment(row: pd.Series, cluster: int) -> tuple[str, str]:
    rfm_sum = row.get("recency", 0) + row.get("frequency", 0) / 10 + row.get("monetary", 0) / 10000
    churn_p = row.get("churn_probability", 0) if "churn_probability" in row else 0
    monthly = row.get("monthly_charges", 0)

    if monthly > 2500 and row.get("tenure_months", 0) > 24:
        return "Premium Customers", "High ARPU, loyal long-term subscribers"
    if churn_p > 0.6 or (row.get("complaint_count", 0) > 2 and row.get("late_payments", 0) > 1):
        return "At Risk Customers", "Elevated churn signals, needs proactive retention"
    if rfm_sum > 50 and row.get("acceptance_rate", 0) > 0.3:
        return "High Value Loyal Customers", "Strong RFM, responds well to campaigns"
    if monthly < 800 and row.get("response_rate", 0) > 0.25:
        return "Price Sensitive Customers", "Lower spend, discount-responsive"
    name, desc = SEGMENT_LABELS.get(cluster % 5, ("General", "Standard customer segment"))
    return name, desc


def run_segmentation(features: pd.DataFrame, n_clusters: int = 5) -> pd.DataFrame:
    """Cluster customers and assign business segment labels."""
    feature_cols = ["recency", "frequency", "monetary", "monthly_charges",
                    "tenure_months", "ticket_count", "complaint_count", "response_rate"]
    available = [c for c in feature_cols if c in features.columns]
    X = features[available].fillna(0).values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    features = features.copy()
    features["cluster_id"] = kmeans.fit_predict(X_scaled)

    # RFM score string
    features["rfm_score"] = (
        pd.qcut(features["recency"].rank(method="first"), 5, labels=list("54321"), duplicates="drop").astype(str)
        + pd.qcut(features["frequency"].rank(method="first"), 5, labels=list("54321"), duplicates="drop").astype(str)
        + pd.qcut(features["monetary"].rank(method="first"), 5, labels=list("54321"), duplicates="drop").astype(str)
    )

    segments = []
    for _, row in features.iterrows():
        name, desc = _assign_business_segment(row, int(row["cluster_id"]))
        segments.append({
            "customer_id": row["customer_id"],
            "segment_name": name,
            "segment_description": desc,
            "rfm_score": str(row["rfm_score"]),
            "cluster_id": int(row["cluster_id"]),
        })

    seg_df = pd.DataFrame(segments)
    seg_df["segment_name"] = seg_df["segment_name"].map(
        lambda s: CANONICAL_SEGMENTS.get(s, s)
    )
    load_dataframe(seg_df, "customer_segments", if_exists="append")
    features = features.merge(seg_df[["customer_id", "segment_name"]], on="customer_id", how="left")
    print(f"Segmentation complete: {seg_df['segment_name'].value_counts().to_dict()}")
    return features
