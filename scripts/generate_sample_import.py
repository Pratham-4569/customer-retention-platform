#!/usr/bin/env python3
"""Generate a Telco-style wide CSV for testing real data import."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from src.data.synthetic_generator import generate_dataset

if __name__ == "__main__":
    data = generate_dataset(2000)
    customers = data["customers"]
    subs = data["subscriptions"]
    churn = data["churn_events"]

    wide = customers.merge(subs, on="customer_id")
    wide["Churn"] = wide["customer_id"].isin(churn["customer_id"]).map({True: "Yes", False: "No"})
    wide = wide.rename(columns={
        "customer_id": "customerID",
        "tenure_months": "tenure",
        "monthly_charges": "MonthlyCharges",
        "contract_type": "Contract",
        "plan_type": "InternetService",
    })
    out = os.path.join("data", "import", "customer_churn.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    wide[["customerID", "gender", "tenure", "MonthlyCharges", "Contract", "InternetService", "Churn"]].to_csv(out, index=False)
    print(f"Sample import file: {out} ({len(wide)} rows)")
