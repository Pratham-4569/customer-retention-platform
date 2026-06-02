"""Generate realistic synthetic telecom/SaaS customer dataset."""
import os
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
from config.settings import get_settings

settings = get_settings()
np.random.seed(settings.random_seed)

PLANS = ["Basic", "Standard", "Premium", "Enterprise"]
CONTRACTS = ["Month-to-month", "One year", "Two year"]
REGIONS = ["North", "South", "East", "West", "Central"]
GENDERS = ["Male", "Female", "Other"]
OFFER_TYPES = ["Discount", "Loyalty Reward", "Service Upgrade", "Personalized Promo", "No Action"]


def generate_dataset(n_customers: int = 5000) -> dict[str, pd.DataFrame]:
    """Generate full synthetic dataset for demo/production bootstrap."""
    customer_ids = [f"CUST_{i:06d}" for i in range(1, n_customers + 1)]
    today = datetime.now().date()

    customers = []
    subscriptions = []
    transactions = []
    support_tickets = []
    campaigns = []
    responses = []
    churn_events = []

    # Campaign master
    for ci in range(1, 11):
        campaigns.append({
            "campaign_id": ci,
            "campaign_name": f"Retention Campaign {ci}",
            "campaign_type": np.random.choice(["Email", "SMS", "Call", "In-App"]),
            "offer_type": np.random.choice(OFFER_TYPES[:-1]),
            "offer_cost": round(np.random.uniform(50, 500), 2),
            "start_date": today - timedelta(days=np.random.randint(30, 365)),
            "end_date": today - timedelta(days=np.random.randint(0, 29)),
            "target_segment": np.random.choice(["Premium", "At Risk", "Mid Value", "Low Value"]),
            "budget_allocated": round(np.random.uniform(50000, 200000), 2),
        })
    campaigns_df = pd.DataFrame(campaigns)

    for cid in customer_ids:
        tenure = int(np.random.exponential(24)) + 1
        tenure = min(tenure, 72)
        signup = today - timedelta(days=tenure * 30)
        monthly = round(np.random.lognormal(7.5, 0.6), 2)
        monthly = min(max(monthly, 299), 5000)
        plan = np.random.choice(PLANS, p=[0.25, 0.35, 0.25, 0.15])
        contract = np.random.choice(CONTRACTS, p=[0.45, 0.35, 0.20])

        # Churn probability factors
        churn_score = 0.0
        if contract == "Month-to-month":
            churn_score += 0.25
        if tenure < 6:
            churn_score += 0.20
        if monthly > 3000:
            churn_score += 0.10
        complaints = np.random.poisson(0.5)
        if complaints > 2:
            churn_score += 0.25
        churn_score += np.random.uniform(0, 0.3)
        is_churned = churn_score > 0.55
        is_active = not is_churned

        customers.append({
            "customer_id": cid,
            "age": int(np.clip(np.random.normal(38, 12), 18, 75)),
            "gender": np.random.choice(GENDERS, p=[0.48, 0.48, 0.04]),
            "geography": np.random.choice(REGIONS),
            "tenure_months": tenure,
            "signup_date": signup,
            "is_active": is_active,
        })

        subscriptions.append({
            "customer_id": cid,
            "plan_type": plan,
            "contract_type": contract,
            "monthly_charges": monthly,
            "start_date": signup,
            "end_date": None if is_active else today - timedelta(days=np.random.randint(1, 30)),
            "is_current": is_active,
        })

        # Transactions (monthly payments)
        n_txn = tenure if is_active else tenure - np.random.randint(1, 3)
        for m in range(max(1, n_txn)):
            tx_date = signup + timedelta(days=30 * m)
            if tx_date > today:
                break
            late = np.random.random() < 0.08
            transactions.append({
                "customer_id": cid,
                "transaction_date": tx_date,
                "amount": monthly * (0.95 if late else 1.0),
                "payment_status": "Late" if late else "Paid",
                "payment_method": np.random.choice(["UPI", "Card", "Net Banking", "Auto-Debit"]),
            })

        # Support tickets
        n_tickets = np.random.poisson(1.2 + complaints)
        for _ in range(n_tickets):
            t_date = signup + timedelta(days=np.random.randint(0, tenure * 30))
            support_tickets.append({
                "customer_id": cid,
                "ticket_date": datetime.combine(t_date, datetime.min.time()),
                "category": np.random.choice(["Billing", "Technical", "Service", "Complaint"]),
                "priority": np.random.choice(["Low", "Medium", "High"], p=[0.5, 0.35, 0.15]),
                "resolution_hours": round(np.random.exponential(12), 2),
                "satisfaction_score": round(np.random.uniform(2, 5), 2),
                "is_complaint": np.random.random() < 0.3,
            })

        # Campaign responses
        for camp in campaigns_df.sample(min(3, len(campaigns_df))).itertuples():
            responded = np.random.random() < 0.35
            accepted = responded and np.random.random() < 0.5
            responses.append({
                "customer_id": cid,
                "campaign_id": camp.campaign_id,
                "response_date": camp.end_date,
                "responded": responded,
                "accepted_offer": accepted,
                "revenue_generated": monthly * 2 if accepted else 0,
            })

        if is_churned:
            churn_events.append({
                "customer_id": cid,
                "churn_date": today - timedelta(days=np.random.randint(1, 90)),
                "churn_reason": np.random.choice([
                    "Price Increase", "Low Usage", "Poor Service", "Competitor Offer", "Contract End"
                ]),
                "revenue_lost": monthly * np.random.randint(1, 6),
            })

    return {
        "customers": pd.DataFrame(customers),
        "subscriptions": pd.DataFrame(subscriptions),
        "transactions": pd.DataFrame(transactions),
        "support_tickets": pd.DataFrame(support_tickets),
        "marketing_campaigns": campaigns_df,
        "customer_responses": pd.DataFrame(responses),
        "churn_events": pd.DataFrame(churn_events),
    }


def save_raw_csv(datasets: dict[str, pd.DataFrame], output_dir: str | None = None):
    output_dir = output_dir or settings.raw_data_dir
    os.makedirs(output_dir, exist_ok=True)
    for name, df in datasets.items():
        path = os.path.join(output_dir, f"{name}.csv")
        df.to_csv(path, index=False)
        print(f"Saved {path} ({len(df)} rows)")
