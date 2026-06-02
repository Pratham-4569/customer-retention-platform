"""Module 4: Retention Strategy Recommendation Engine."""
import numpy as np
import pandas as pd
from src.etl.load import load_dataframe

OFFER_MAP = {
    "Premium Retention Offer": ("Service Upgrade", 800, 0.45),
    "Loyalty Reward": ("Loyalty Reward", 300, 0.55),
    "Discount Offer": ("Discount", 200, 0.40),
    "Personalized Promotion": ("Personalized Promo", 350, 0.38),
    "No Action": ("No Action", 0, 0.0),
}


def _recommend_action(row: pd.Series) -> tuple[str, str, float, float, bool]:
    churn_p = row.get("churn_probability", 0.5)
    clv = row.get("total_clv", 0)
    segment = row.get("segment_name", "")
    monthly = row.get("monthly_charges", 500)

    clv_percentile = clv  # relative scoring done at batch level

    # High CLV + High Risk → Premium offer
    if churn_p > 0.6 and clv > 50000:
        action, (offer, cost, resp_rate) = "Premium Retention Offer", OFFER_MAP["Premium Retention Offer"]
    elif churn_p > 0.5 and clv > 20000:
        action, (offer, cost, resp_rate) = "Loyalty Reward", OFFER_MAP["Loyalty Reward"]
    elif churn_p > 0.4 and monthly < 1000:
        action, (offer, cost, resp_rate) = "Discount Offer", OFFER_MAP["Discount Offer"]
    elif churn_p > 0.35:
        action, (offer, cost, resp_rate) = "Personalized Promotion", OFFER_MAP["Personalized Promotion"]
    elif churn_p < 0.25 and clv < 10000:
        action, (offer, cost, resp_rate) = "No Action", OFFER_MAP["No Action"]
    else:
        action, (offer, cost, resp_rate) = "Personalized Promotion", OFFER_MAP["Personalized Promotion"]

    # Don't target very low value, low risk
    should_target = not (churn_p < 0.2 and clv < 8000) and action != "No Action"

    # Expected ROI = (CLV saved × response rate - cost) / cost
    clv_at_risk = clv * churn_p * 0.5
    expected_roi = ((clv_at_risk * resp_rate - cost) / max(cost, 1)) if cost > 0 else 0.0

    priority = churn_p * np.log1p(clv) * (1 + resp_rate)
    return action, offer, cost, expected_roi, should_target, priority


def run_retention_recommendations(features: pd.DataFrame) -> pd.DataFrame:
    """Generate per-customer retention recommendations."""
    recs = []
    for _, row in features.iterrows():
        action, offer, cost, roi, target, priority = _recommend_action(row)
        recs.append({
            "customer_id": row["customer_id"],
            "churn_probability": round(float(row.get("churn_probability", 0)), 4),
            "clv": round(float(row.get("total_clv", 0)), 2),
            "segment_name": row.get("segment_name", "Unknown"),
            "recommended_action": action,
            "offer_type": offer,
            "estimated_offer_cost": cost,
            "expected_roi": round(roi, 4),
            "priority_score": round(priority, 4),
            "should_target": target,
        })

    rec_df = pd.DataFrame(recs)
    rec_df = rec_df.sort_values("priority_score", ascending=False)
    load_dataframe(rec_df, "retention_recommendations", if_exists="append")

    targeted = rec_df[rec_df["should_target"]]
    print(f"Recommendations: {len(targeted)} customers to target, {len(rec_df) - len(targeted)} no-action")
    return features.merge(rec_df, on="customer_id", how="left", suffixes=("", "_rec"))
