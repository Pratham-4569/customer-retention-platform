# Product Requirements Document

## Product Vision
Decision intelligence platform that transforms customer data into actionable retention and budget allocation recommendations.

## Primary Users
- **CMO / Marketing Head** — Budget allocation, campaign ROI
- **Customer Success** — Retention targeting, offer selection
- **CEO / CFO** — Revenue protection, scenario planning

## Success Metrics
| KPI | Target |
|-----|--------|
| Churn model AUC | > 0.75 |
| Retention campaign ROI | > 2.0x |
| Budget utilization | > 95% |
| Time to insight | < 5 min post-ETL |

## Functional Requirements

### FR-1: Data Integration
- Import customer, subscription, transaction, support, marketing data
- Automated cleaning, imputation, feature engineering

### FR-2: Customer Intelligence
- Segment customers into 5+ business-meaningful groups
- Score churn probability with explainable drivers
- Estimate CLV (historical + predicted)

### FR-3: Decision Engines
- Recommend retention action per customer
- Optimize budget across segments via LP
- Simulate 5 business scenarios

### FR-4: Dashboards
- Executive, Intelligence, Retention, Budget, Scenario views

## Non-Functional Requirements
- Process 10K customers in < 2 minutes
- PostgreSQL as system of record
- REST API for integration
- Reproducible pipelines (seeded random)
