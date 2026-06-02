"""End-to-end ETL pipeline."""
import os
import pandas as pd
from config.settings import get_settings
from src.data.synthetic_generator import generate_dataset, save_raw_csv
from src.data.real_dataset_loader import import_real_dataset
from src.etl.transform import (
    clean_customers, clean_subscriptions, clean_transactions, build_feature_matrix,
)
from src.etl.load import load_dataframe, truncate_all_tables

settings = get_settings()


def extract_from_csv(data_dir: str | None = None) -> dict[str, pd.DataFrame]:
    data_dir = data_dir or settings.raw_data_dir
    datasets = {}
    for name in ["customers", "subscriptions", "transactions", "support_tickets",
                 "marketing_campaigns", "customer_responses", "churn_events"]:
        path = os.path.join(data_dir, f"{name}.csv")
        if os.path.exists(path):
            date_cols = {
                "customers": ["signup_date"],
                "subscriptions": ["start_date", "end_date"],
                "transactions": ["transaction_date"],
                "support_tickets": ["ticket_date"],
                "customer_responses": ["response_date"],
                "churn_events": ["churn_date"],
                "marketing_campaigns": ["start_date", "end_date"],
            }.get(name, [])
            datasets[name] = pd.read_csv(path, parse_dates=date_cols if date_cols else None)
    return datasets


def run_etl(
    n_customers: int = 5000,
    generate: bool = True,
    reset_db: bool = True,
    real_data_path: str | None = None,
    use_real_data: bool = False,
) -> pd.DataFrame:
    """Run full ETL: extract → transform → load. Returns feature matrix."""
    if use_real_data or real_data_path:
        print("Importing real dataset...")
        import_real_dataset(source_path=real_data_path)
        datasets = extract_from_csv()
    elif generate:
        print(f"Generating {n_customers} synthetic customers...")
        datasets = generate_dataset(n_customers)
        save_raw_csv(datasets)
    else:
        datasets = extract_from_csv()
        if not datasets:
            datasets = generate_dataset(n_customers)
            save_raw_csv(datasets)

    if reset_db:
        print("Resetting database tables...")
        truncate_all_tables()

    # Transform
    customers = clean_customers(datasets["customers"])
    subscriptions = clean_subscriptions(datasets["subscriptions"])
    transactions = clean_transactions(datasets["transactions"])
    support = datasets.get("support_tickets", pd.DataFrame())
    responses = datasets.get("customer_responses", pd.DataFrame())
    churn = datasets.get("churn_events", pd.DataFrame())
    campaigns = datasets.get("marketing_campaigns", pd.DataFrame())

    # Load raw → warehouse
    print("Loading to PostgreSQL...")
    load_dataframe(customers, "customers", if_exists="append")
    load_dataframe(subscriptions, "subscriptions", if_exists="append")
    load_dataframe(transactions, "transactions", if_exists="append")
    if not support.empty:
        load_dataframe(support, "support_tickets", if_exists="append")
    if not campaigns.empty:
        load_dataframe(campaigns, "marketing_campaigns", if_exists="append")
    if not responses.empty:
        load_dataframe(responses, "customer_responses", if_exists="append")
    if not churn.empty:
        load_dataframe(churn, "churn_events", if_exists="append")

    features = build_feature_matrix(customers, subscriptions, transactions, support, responses, churn)
    os.makedirs(settings.processed_data_dir, exist_ok=True)
    features.to_csv(os.path.join(settings.processed_data_dir, "features.csv"), index=False)
    print(f"ETL complete. Features: {len(features)} customers, {features.shape[1]} columns.")
    return features
