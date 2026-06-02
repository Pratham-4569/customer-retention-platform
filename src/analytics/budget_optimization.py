"""Module 5: Marketing Budget Optimization (Linear Programming)."""
import uuid
import numpy as np
import pandas as pd
import pulp
from config.settings import get_settings
from src.etl.load import load_dataframe

settings = get_settings()


def optimize_budget(
    features: pd.DataFrame,
    total_budget: float | None = None,
) -> pd.DataFrame:
    """
    Maximize expected retained revenue subject to budget constraint.
    Decision: allocate budget across segments.
    """
    total_budget = total_budget or settings.retention_budget
    run_id = str(uuid.uuid4())[:8]

    # Aggregate by segment
    targeted = features[features.get("should_target", True) == True].copy() if "should_target" in features else features
    if "segment_name" not in targeted.columns:
        targeted["segment_name"] = "General"

    seg_agg = targeted.groupby("segment_name").agg(
        customer_count=("customer_id", "count"),
        avg_clv=("total_clv", "mean"),
        avg_churn=("churn_probability", "mean"),
        avg_offer_cost=("estimated_offer_cost", "mean"),
        avg_roi=("expected_roi", "mean"),
    ).reset_index()

    segments = seg_agg["segment_name"].tolist()
    n = len(segments)
    if n == 0:
        return pd.DataFrame()

    # Expected retained revenue per rupee spent per segment
    seg_agg["efficiency"] = (
        seg_agg["avg_clv"] * seg_agg["avg_churn"] * seg_agg["avg_roi"].clip(0.1, 5)
    ) / seg_agg["avg_offer_cost"].clip(50, 10000)

    # Linear program
    prob = pulp.LpProblem("BudgetAllocation", pulp.LpMaximize)
    alloc = {s: pulp.LpVariable(f"alloc_{s}", lowBound=0) for s in segments}

    prob += pulp.lpSum(
        alloc[s] * float(seg_agg.loc[seg_agg["segment_name"] == s, "efficiency"].iloc[0])
        for s in segments
    )
    prob += pulp.lpSum(alloc[s] for s in segments) <= total_budget

    # Minimum allocation for high-risk segments
    for s in segments:
        if "At Risk" in s or "Risk" in s:
            prob += alloc[s] >= total_budget * 0.15

    prob.solve(pulp.PULP_CBC_CMD(msg=0))

    allocations = []
    total_allocated = 0
    for s in segments:
        amount = pulp.value(alloc[s]) or 0
        total_allocated += amount
        row = seg_agg[seg_agg["segment_name"] == s].iloc[0]
        allocations.append({
            "segment_name": s,
            "budget_amount": round(amount, 2),
            "budget_percentage": round(100 * amount / total_budget, 2) if total_budget else 0,
            "expected_retained_revenue": round(amount * float(row["efficiency"]), 2),
            "expected_roi": round(float(row["avg_roi"]), 4),
            "customer_count": int(row["customer_count"]),
            "total_run_id": run_id,
        })

    # Normalize percentages if solver didn't use full budget
    if total_allocated > 0 and total_allocated < total_budget * 0.95:
        scale = total_budget / total_allocated
        for a in allocations:
            a["budget_amount"] = round(a["budget_amount"] * scale, 2)
            a["budget_percentage"] = round(100 * a["budget_amount"] / total_budget, 2)

    alloc_df = pd.DataFrame(allocations)
    load_dataframe(alloc_df, "budget_allocations", if_exists="append")

    currency = settings.currency_symbol.encode("ascii", "replace").decode("ascii") or "Rs"
    print("Budget allocation:")
    for _, r in alloc_df.iterrows():
        print(f"  {r['segment_name']}: {r['budget_percentage']:.1f}% ({currency} {r['budget_amount']:,.0f})")

    return alloc_df
