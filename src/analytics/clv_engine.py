"""Module 3: Customer Lifetime Value Engine."""
import numpy as np
import pandas as pd
from src.etl.load import load_dataframe

DEFAULT_MARGIN = 0.35
DEFAULT_DISCOUNT_RATE = 0.10 / 12  # monthly


def estimate_clv(features: pd.DataFrame, horizon_months: int = 36) -> pd.DataFrame:
    """
    CLV = (Monthly Revenue × Margin × Retention Probability × Expected Months) - Acquisition Cost
    Uses survival-style decay based on churn probability.
    """
    features = features.copy()
    monthly_rev = features.get("monthly_charges", features.get("avg_payment", pd.Series(500)))
    churn_p = features.get("churn_probability", 0.3)

    # Historical value
    features["historical_value"] = features.get("total_revenue", monthly_rev * features.get("tenure_months", 1))

    # Retention probability per month
    retention_monthly = 1 - churn_p * 0.8
    retention_monthly = retention_monthly.clip(0.3, 0.99)

    # Expected remaining months (geometric series approximation)
    expected_months = retention_monthly / (1 - retention_monthly + 1e-6)
    expected_months = expected_months.clip(1, horizon_months)

    # Predicted future value
    features["predicted_value"] = (
        monthly_rev * DEFAULT_MARGIN * expected_months * (1 - DEFAULT_DISCOUNT_RATE) ** (expected_months / 2)
    ).round(2)

    features["total_clv"] = (features["historical_value"] + features["predicted_value"]).round(2)
    features["expected_lifetime_months"] = expected_months.round(1)

    clv_df = features[["customer_id", "historical_value", "predicted_value", "total_clv", "expected_lifetime_months"]].copy()
    load_dataframe(clv_df, "clv_estimates", if_exists="append")

    print(f"CLV stats: mean={features['total_clv'].mean():,.0f}, max={features['total_clv'].max():,.0f}")
    return features
