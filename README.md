# Customer Retention & Marketing Budget Optimization Platform

Enterprise-grade **decision intelligence** platform for subscription businesses. Answers:

> *Given a limited budget, which customers should be targeted, what retention strategy should be used, how much to spend, and what business impact to expect?*

## Quick Start

### Prerequisites
- Python 3.10+
- Docker Desktop (for PostgreSQL)

### 1. Setup

```powershell
cd C:\Users\amitj\customer-retention-platform
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

### 2. Start Database

```powershell
docker compose up -d
```

Wait ~10 seconds for PostgreSQL to initialize with schema.

### 3. Run Full Pipeline

```powershell
python scripts/run_full_pipeline.py 5000
```

Processes 5,000 synthetic customers through ETL → Segmentation → Churn → CLV → Retention → Budget → Scenarios.

### 4. Launch Dashboard & API

```powershell
# Terminal 1 - API
uvicorn api.main:app --reload --port 8000

# Terminal 2 - Dashboard
streamlit run dashboard/app.py
```

- **API Docs:** http://localhost:8000/docs
- **Dashboard:** http://localhost:8501

### 5. Import Real Data (Telco-style CSV)

```powershell
# Generate sample file, then run with real data
python scripts/generate_sample_import.py
python scripts/run_full_pipeline.py --real
```

Or upload CSV/Excel in Dashboard → **Churn Explainability** → file uploader.

Place files in `data/import/customer_churn.csv` (supports IBM Telco-style wide format).

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    REPORTING LAYER                          │
│         Streamlit Dashboards  │  FastAPI REST API           │
├─────────────────────────────────────────────────────────────┤
│                 DECISION INTELLIGENCE LAYER                 │
│  Segmentation │ Churn │ CLV │ Retention │ Budget │ Scenario │
├─────────────────────────────────────────────────────────────┤
│                   ANALYTICAL DATA MART                      │
│              PostgreSQL (features, scores, recs)            │
├─────────────────────────────────────────────────────────────┤
│                      ETL PIPELINE                           │
│           Extract → Transform → Load (Pandas/SQLAlchemy)    │
├─────────────────────────────────────────────────────────────┤
│                      RAW DATA LAYER                         │
│              CSV / Synthetic Generator / External APIs      │
└─────────────────────────────────────────────────────────────┘
```

## Analytics Modules

| Module | Engine | Output |
|--------|--------|--------|
| 1. Segmentation | RFM + K-Means | Business segments (High Value Loyal, At Risk, etc.) |
| 2. Churn Prediction | Random Forest | Probability + top 3 drivers |
| 3. CLV | Survival-style decay | Historical + predicted lifetime value |
| 4. Retention | Rule + ROI engine | Action, offer, cost, priority |
| 5. Budget Optimization | Linear Programming (PuLP) | Segment budget allocation |
| 6. Scenario Planning | What-if simulation | 5 business scenarios |

## Database Tables

- **Master:** `customers`, `subscriptions`
- **Facts:** `transactions`, `support_tickets`, `marketing_campaigns`, `customer_responses`, `churn_events`
- **Analytics:** `customer_segments`, `churn_scores`, `clv_estimates`, `retention_recommendations`, `budget_allocations`, `scenario_results`

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/kpis/executive` | Executive KPIs |
| `GET /api/segments` | Segment breakdown |
| `GET /api/churn/distribution` | Churn risk distribution |
| `GET /api/clv/summary` | CLV statistics |
| `GET /api/retention/top` | Top retention targets |
| `GET /api/budget/allocation` | Budget by segment |
| `GET /api/scenarios` | Scenario results |
| `POST /api/pipeline/run` | Re-run full pipeline |

## Configuration

Edit `.env`:

```
RETENTION_BUDGET=1000000    # Total retention budget (₹)
CURRENCY_SYMBOL=₹
DATABASE_URL=postgresql://retention_user:retention_pass@localhost:5432/retention_db
```

## Project Structure

```
customer-retention-platform/
├── api/main.py              # FastAPI backend
├── dashboard/app.py         # Streamlit dashboards
├── database/schema.sql      # PostgreSQL warehouse
├── src/
│   ├── analytics/           # 6 analytics engines
│   ├── etl/                 # ETL pipeline
│   ├── data/                # Synthetic data generator
│   ├── pipeline/            # Orchestrator
│   └── db/                  # Database connection
├── scripts/run_full_pipeline.py
└── docs/                    # PRD, architecture, roadmap
```

## Power BI Integration

Connect Power BI to PostgreSQL:
- Server: `localhost:5432`
- Database: `retention_db`
- Use views: `vw_executive_kpis` and analytical tables

## License

MIT
