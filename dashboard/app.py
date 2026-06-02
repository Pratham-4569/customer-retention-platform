"""Streamlit Executive & Operational Dashboards."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from src.db.connection import read_sql
from config.settings import get_settings

settings = get_settings()
st.set_page_config(
    page_title="Retention & Budget Platform",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

CURRENCY = settings.currency_symbol


@st.cache_data(ttl=60)
def load_kpis():
    try:
        return read_sql("SELECT * FROM vw_executive_kpis").iloc[0]
    except Exception:
        return pd.Series({
            "total_customers": 0, "active_customers": 0, "churned_customers": 0,
            "churn_rate_pct": 0, "total_revenue": 0, "avg_clv": 0, "avg_campaign_roi": 0,
        })


@st.cache_data(ttl=60)
def safe_read(query: str) -> pd.DataFrame:
    try:
        return read_sql(query)
    except Exception:
        return pd.DataFrame()


def main():
    st.sidebar.title("Navigation")
    page = st.sidebar.radio(
        "Dashboard",
        ["Executive", "Customer Intelligence", "Churn Explainability", "Retention", "Budget", "Scenarios"],
    )

    kpis = load_kpis()

    if page == "Executive":
        st.title("Executive Dashboard")
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Total Revenue", f"{CURRENCY}{kpis.get('total_revenue', 0):,.0f}")
        c2.metric("Churn Rate", f"{kpis.get('churn_rate_pct', 0):.1f}%")
        c3.metric("Active Customers", f"{kpis.get('active_customers', 0):,}")
        c4.metric("Avg CLV", f"{CURRENCY}{kpis.get('avg_clv', 0):,.0f}")
        c5.metric("Marketing ROI", f"{kpis.get('avg_campaign_roi', 0):.2f}x")

        col1, col2 = st.columns(2)
        churn_df = safe_read("""
            SELECT risk_level, COUNT(*) as count FROM churn_scores GROUP BY risk_level
        """)
        if not churn_df.empty:
            fig = px.pie(churn_df, values="count", names="risk_level", title="Churn Risk Distribution")
            col1.plotly_chart(fig, use_container_width=True)

        seg_df = safe_read("""
            SELECT segment_name, COUNT(*) as customers FROM customer_segments
            GROUP BY segment_name ORDER BY customers DESC
        """)
        if not seg_df.empty:
            fig2 = px.bar(seg_df, x="segment_name", y="customers", title="Customers by Segment")
            col2.plotly_chart(fig2, use_container_width=True)

    elif page == "Customer Intelligence":
        st.title("Customer Intelligence Dashboard")
        c1, c2 = st.columns(2)

        clv_df = safe_read("""
            SELECT total_clv, historical_value, predicted_value FROM clv_estimates
        """)
        if not clv_df.empty:
            fig = px.histogram(clv_df, x="total_clv", nbins=40, title="CLV Distribution")
            c1.plotly_chart(fig, use_container_width=True)

        churn_hist = safe_read("SELECT churn_probability FROM churn_scores")
        if not churn_hist.empty:
            fig2 = px.histogram(churn_hist, x="churn_probability", nbins=30, title="Churn Probability Distribution")
            c2.plotly_chart(fig2, use_container_width=True)

        seg_clv = safe_read("""
            SELECT seg.segment_name, AVG(clv.total_clv) as avg_clv, AVG(cs.churn_probability) as avg_churn
            FROM customer_segments seg
            JOIN clv_estimates clv ON seg.customer_id = clv.customer_id
            JOIN churn_scores cs ON seg.customer_id = cs.customer_id
            GROUP BY seg.segment_name
        """)
        if not seg_clv.empty:
            fig3 = px.scatter(seg_clv, x="avg_churn", y="avg_clv", text="segment_name",
                              size="avg_clv", title="Segment: Churn vs CLV")
            st.plotly_chart(fig3, use_container_width=True)

    elif page == "Churn Explainability":
        st.title("Churn Explainability (XGBoost + SHAP)")
        shap_path = os.path.join(settings.processed_data_dir, "shap_feature_importance.csv")
        if os.path.exists(shap_path):
            shap_df = pd.read_csv(shap_path)
            fig = px.bar(
                shap_df.head(15), x="mean_abs_shap", y="driver_label",
                orientation="h", title="Global SHAP Feature Importance"
            )
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(shap_df, use_container_width=True)
        else:
            drivers = safe_read("""
                SELECT top_driver_1, COUNT(*) as customers
                FROM churn_scores WHERE top_driver_1 IS NOT NULL
                GROUP BY top_driver_1 ORDER BY customers DESC
            """)
            if not drivers.empty:
                fig = px.bar(drivers, x="customers", y="top_driver_1", orientation="h",
                             title="Top Churn Drivers (per customer)")
                st.plotly_chart(fig, use_container_width=True)

        st.subheader("Upload Real Dataset")
        uploaded = st.file_uploader("CSV or Excel (Telco-style wide format)", type=["csv", "xlsx"])
        if uploaded and st.button("Import & Run Pipeline"):
            import_dir = os.path.join(settings.data_dir, "import")
            os.makedirs(import_dir, exist_ok=True)
            dest = os.path.join(import_dir, uploaded.name)
            with open(dest, "wb") as f:
                f.write(uploaded.getbuffer())
            from src.data.real_dataset_loader import import_real_dataset
            from src.pipeline.orchestrator import run_full_pipeline
            with st.spinner("Importing and running pipeline..."):
                import_real_dataset(source_path=dest)
                run_full_pipeline(use_real_data=True, generate=False)
            st.success("Pipeline complete! Refresh to see updated data.")
            st.cache_data.clear()

    elif page == "Retention":
        st.title("Retention Dashboard")
        targets = safe_read("""
            SELECT customer_id, segment_name, churn_probability, clv,
                   recommended_action, offer_type, estimated_offer_cost, expected_roi, priority_score
            FROM retention_recommendations WHERE should_target = TRUE
            ORDER BY priority_score DESC LIMIT 100
        """)
        if not targets.empty:
            action_counts = targets["recommended_action"].value_counts().reset_index()
            action_counts.columns = ["action", "count"]
            fig = px.bar(action_counts, x="action", y="count", title="Recommended Actions")
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(targets, use_container_width=True, height=400)
        else:
            st.info("Run the pipeline first: python scripts/run_full_pipeline.py")

    elif page == "Budget":
        st.title("Budget Dashboard")
        alloc = safe_read("""
            SELECT * FROM budget_allocations
            WHERE allocated_at = (SELECT MAX(allocated_at) FROM budget_allocations)
        """)
        if not alloc.empty:
            c1, c2 = st.columns(2)
            fig = px.pie(alloc, values="budget_amount", names="segment_name",
                         title=f"Budget Allocation ({CURRENCY}{settings.retention_budget:,.0f})")
            c1.plotly_chart(fig, use_container_width=True)
            fig2 = px.bar(alloc, x="segment_name", y="expected_retained_revenue",
                          title="Expected Retained Revenue by Segment")
            c2.plotly_chart(fig2, use_container_width=True)
            st.dataframe(alloc, use_container_width=True)
        else:
            st.info("Run the pipeline to generate budget allocations.")

    elif page == "Scenarios":
        st.title("Scenario Planning Dashboard")
        scenarios = safe_read("""
            SELECT scenario_name, retention_impact_pct, revenue_impact, roi_impact, customers_saved
            FROM scenario_results ORDER BY run_at DESC LIMIT 5
        """)
        if not scenarios.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(name="Revenue Impact", x=scenarios["scenario_name"], y=scenarios["revenue_impact"]))
            fig.add_trace(go.Bar(name="Customers Saved", x=scenarios["scenario_name"], y=scenarios["customers_saved"]))
            fig.update_layout(barmode="group", title="Scenario Comparison")
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(scenarios, use_container_width=True)
        else:
            st.info("Run the pipeline to generate scenario results.")

    st.sidebar.markdown("---")
    st.sidebar.markdown(f"**Budget:** {CURRENCY}{settings.retention_budget:,.0f}")
    if st.sidebar.button("Refresh Data"):
        st.cache_data.clear()
        st.rerun()


if __name__ == "__main__":
    main()
