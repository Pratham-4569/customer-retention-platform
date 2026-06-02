"""Module 6: Scenario Planning Engine."""
import json
import pandas as pd
from config.settings import get_settings
from src.etl.load import load_dataframe
from src.analytics.budget_optimization import optimize_budget

settings = get_settings()

SCENARIOS = [
    {
        "scenario_name": "Retention Budget Increase (+25%)",
        "scenario_type": "budget_increase",
        "budget_multiplier": 1.25,
        "churn_multiplier": 1.0,
    },
    {
        "scenario_name": "Retention Budget Reduction (-25%)",
        "scenario_type": "budget_decrease",
        "budget_multiplier": 0.75,
        "churn_multiplier": 1.0,
    },
    {
        "scenario_name": "Higher Churn Rates (+15%)",
        "scenario_type": "churn_increase",
        "budget_multiplier": 1.0,
        "churn_multiplier": 1.15,
    },
    {
        "scenario_name": "Economic Downturn",
        "scenario_type": "economic_downturn",
        "budget_multiplier": 0.80,
        "churn_multiplier": 1.20,
        "clv_multiplier": 0.85,
    },
    {
        "scenario_name": "Competitor Promotion Campaign",
        "scenario_type": "competitor",
        "budget_multiplier": 1.10,
        "churn_multiplier": 1.25,
    },
]


def run_scenarios(features: pd.DataFrame, base_budget: float | None = None) -> pd.DataFrame:
    """Simulate business scenarios and store impact metrics."""
    base_budget = base_budget or settings.retention_budget
    base_churn = features["churn_probability"].mean()
    base_clv = features["total_clv"].sum()
    base_targeted = features[features.get("should_target", False) == True]
    base_saved = int(len(base_targeted) * (1 - base_churn) * 0.3)
    base_revenue_protected = base_saved * features["total_clv"].mean() * 0.1

    results = []
    for scenario in SCENARIOS:
        df = features.copy()
        budget = base_budget * scenario.get("budget_multiplier", 1.0)
        df["churn_probability"] = (df["churn_probability"] * scenario.get("churn_multiplier", 1.0)).clip(0, 1)
        if "clv_multiplier" in scenario:
            df["total_clv"] = df["total_clv"] * scenario["clv_multiplier"]

        alloc = optimize_budget(df, total_budget=budget)
        new_churn = df["churn_probability"].mean()
        targeted = df[df.get("should_target", False) == True]
        customers_saved = int(len(targeted) * (1 - new_churn) * 0.3 * scenario.get("budget_multiplier", 1.0))
        revenue_impact = customers_saved * df["total_clv"].mean() * 0.1 - base_revenue_protected
        retention_impact = ((base_churn - new_churn) / base_churn * 100) if base_churn else 0
        roi_impact = alloc["expected_roi"].mean() - 1.0 if len(alloc) else 0

        results.append({
            "scenario_name": scenario["scenario_name"],
            "scenario_type": scenario["scenario_type"],
            "parameter_changes": json.dumps({
                "budget_multiplier": scenario.get("budget_multiplier"),
                "churn_multiplier": scenario.get("churn_multiplier"),
            }),
            "retention_impact_pct": round(retention_impact, 4),
            "revenue_impact": round(revenue_impact, 2),
            "roi_impact": round(roi_impact, 4),
            "customers_saved": customers_saved,
        })

    results_df = pd.DataFrame(results)
    load_dataframe(results_df, "scenario_results", if_exists="append")
    print(f"Scenario planning complete: {len(results_df)} scenarios")
    return results_df
