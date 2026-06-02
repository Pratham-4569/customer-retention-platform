# Real Dataset Import

Place your customer data here:

| File | Format |
|------|--------|
| `customer_churn.csv` | Single wide CSV (Telco-style: customerID, tenure, MonthlyCharges, Churn, etc.) |
| `telco_churn.csv` | Same as above |
| `workbook.xlsx` | Multi-sheet Excel (customers, subscriptions, transactions, ...) |

## Supported Column Names (auto-mapped)

- `customer_id`, `customerID`, `id`
- `tenure`, `tenure_months`
- `MonthlyCharges`, `monthly_charges`
- `Churn`, `churned`, `is_churned`
- `Contract`, `contract_type`
- `InternetService`, `plan_type`

## Quick Test

```powershell
python scripts/generate_sample_import.py
python scripts/run_full_pipeline.py --real
```

Or upload via Dashboard → **Churn Explainability** → file uploader.
