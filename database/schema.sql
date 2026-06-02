-- Customer Retention & Marketing Budget Optimization Platform
-- PostgreSQL Data Warehouse Schema

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ==================== DIMENSION / MASTER ====================

CREATE TABLE IF NOT EXISTS customers (
    customer_id         VARCHAR(50) PRIMARY KEY,
    age                 INTEGER,
    gender              VARCHAR(20),
    geography           VARCHAR(100),
    tenure_months       INTEGER,
    signup_date         DATE,
    is_active           BOOLEAN DEFAULT TRUE,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS subscriptions (
    subscription_id     SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50) REFERENCES customers(customer_id),
    plan_type           VARCHAR(50),
    contract_type       VARCHAR(50),
    monthly_charges     DECIMAL(12, 2),
    start_date          DATE,
    end_date            DATE,
    is_current          BOOLEAN DEFAULT TRUE,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ==================== FACT TABLES ====================

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id      SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50) REFERENCES customers(customer_id),
    transaction_date    DATE NOT NULL,
    amount              DECIMAL(12, 2) NOT NULL,
    payment_status      VARCHAR(30),
    payment_method      VARCHAR(50),
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS support_tickets (
    ticket_id           SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50) REFERENCES customers(customer_id),
    ticket_date         TIMESTAMP NOT NULL,
    category            VARCHAR(100),
    priority            VARCHAR(20),
    resolution_hours    DECIMAL(8, 2),
    satisfaction_score  DECIMAL(3, 2),
    is_complaint        BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS marketing_campaigns (
    campaign_id         SERIAL PRIMARY KEY,
    campaign_name       VARCHAR(200) NOT NULL,
    campaign_type       VARCHAR(50),
    offer_type          VARCHAR(100),
    offer_cost          DECIMAL(12, 2),
    start_date          DATE,
    end_date            DATE,
    target_segment      VARCHAR(100),
    budget_allocated    DECIMAL(14, 2),
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS customer_responses (
    response_id         SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50) REFERENCES customers(customer_id),
    campaign_id         INTEGER REFERENCES marketing_campaigns(campaign_id),
    response_date       DATE,
    responded           BOOLEAN DEFAULT FALSE,
    accepted_offer      BOOLEAN DEFAULT FALSE,
    revenue_generated   DECIMAL(12, 2) DEFAULT 0,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS churn_events (
    churn_id            SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50) REFERENCES customers(customer_id),
    churn_date          DATE NOT NULL,
    churn_reason        VARCHAR(200),
    revenue_lost        DECIMAL(12, 2),
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ==================== ANALYTICAL / DECISION LAYER ====================

CREATE TABLE IF NOT EXISTS customer_segments (
    segment_id          SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50) REFERENCES customers(customer_id),
    segment_name        VARCHAR(100) NOT NULL,
    segment_description TEXT,
    rfm_score           VARCHAR(20),
    cluster_id          INTEGER,
    assigned_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (customer_id, assigned_at)
);

CREATE TABLE IF NOT EXISTS churn_scores (
    score_id            SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50) REFERENCES customers(customer_id),
    churn_probability   DECIMAL(5, 4) NOT NULL,
    risk_level          VARCHAR(20),
    top_driver_1        VARCHAR(100),
    top_driver_2        VARCHAR(100),
    top_driver_3        VARCHAR(100),
    model_version       VARCHAR(50),
    scored_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS clv_estimates (
    clv_id              SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50) REFERENCES customers(customer_id),
    historical_value    DECIMAL(14, 2),
    predicted_value     DECIMAL(14, 2),
    total_clv           DECIMAL(14, 2),
    expected_lifetime_months DECIMAL(8, 2),
    estimated_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS retention_recommendations (
    recommendation_id   SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50) REFERENCES customers(customer_id),
    churn_probability   DECIMAL(5, 4),
    clv                 DECIMAL(14, 2),
    segment_name        VARCHAR(100),
    recommended_action  VARCHAR(100) NOT NULL,
    offer_type          VARCHAR(100),
    estimated_offer_cost DECIMAL(12, 2),
    expected_roi        DECIMAL(8, 4),
    priority_score      DECIMAL(10, 4),
    should_target       BOOLEAN DEFAULT TRUE,
    recommended_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS budget_allocations (
    allocation_id       SERIAL PRIMARY KEY,
    segment_name        VARCHAR(100) NOT NULL,
    budget_amount       DECIMAL(14, 2),
    budget_percentage   DECIMAL(5, 2),
    expected_retained_revenue DECIMAL(14, 2),
    expected_roi        DECIMAL(8, 4),
    customer_count      INTEGER,
    total_run_id        VARCHAR(50),
    allocated_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS scenario_results (
    scenario_id         SERIAL PRIMARY KEY,
    scenario_name       VARCHAR(200) NOT NULL,
    scenario_type       VARCHAR(100),
    parameter_changes   JSONB,
    retention_impact_pct DECIMAL(8, 4),
    revenue_impact      DECIMAL(14, 2),
    roi_impact          DECIMAL(8, 4),
    customers_saved     INTEGER,
    run_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ==================== STAGING ====================

CREATE TABLE IF NOT EXISTS staging_customers_raw (
    raw_id              SERIAL PRIMARY KEY,
    customer_id         VARCHAR(50),
    payload             JSONB,
    source_file         VARCHAR(255),
    loaded_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ==================== INDEXES ====================

CREATE INDEX IF NOT EXISTS idx_subscriptions_customer ON subscriptions(customer_id);
CREATE INDEX IF NOT EXISTS idx_transactions_customer ON transactions(customer_id);
CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_support_customer ON support_tickets(customer_id);
CREATE INDEX IF NOT EXISTS idx_churn_customer ON churn_events(customer_id);
CREATE INDEX IF NOT EXISTS idx_segments_customer ON customer_segments(customer_id);
CREATE INDEX IF NOT EXISTS idx_churn_scores_customer ON churn_scores(customer_id);
CREATE INDEX IF NOT EXISTS idx_clv_customer ON clv_estimates(customer_id);
CREATE INDEX IF NOT EXISTS idx_retention_customer ON retention_recommendations(customer_id);
CREATE INDEX IF NOT EXISTS idx_retention_priority ON retention_recommendations(priority_score DESC);

-- ==================== KPI VIEWS ====================

CREATE OR REPLACE VIEW vw_executive_kpis AS
SELECT
    (SELECT COUNT(*) FROM customers) AS total_customers,
    (SELECT COUNT(*) FROM customers WHERE is_active = TRUE) AS active_customers,
    (SELECT COUNT(DISTINCT customer_id) FROM churn_events) AS churned_customers,
    ROUND(
        (SELECT COUNT(DISTINCT customer_id)::DECIMAL FROM churn_events) /
        NULLIF((SELECT COUNT(*) FROM customers), 0) * 100, 2
    ) AS churn_rate_pct,
    (SELECT COALESCE(SUM(amount), 0) FROM transactions) AS total_revenue,
    (SELECT COALESCE(AVG(total_clv), 0) FROM clv_estimates) AS avg_clv,
    (SELECT COALESCE(AVG(expected_roi), 0) FROM budget_allocations
     WHERE allocated_at = (SELECT MAX(allocated_at) FROM budget_allocations)) AS avg_campaign_roi;
