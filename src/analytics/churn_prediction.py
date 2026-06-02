"""Module 2: Churn Prediction Engine — XGBoost + SHAP explainability."""
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score
from xgboost import XGBClassifier
from src.etl.load import load_dataframe
from config.settings import get_settings

settings = get_settings()

DRIVER_LABELS = {
    "tenure_months": "Short Tenure",
    "monthly_charges": "Price Increase",
    "total_revenue": "Low Revenue Contribution",
    "late_payments": "Payment Issues",
    "complaint_count": "Poor Service Experience",
    "ticket_count": "High Support Volume",
    "avg_satisfaction": "Low Satisfaction",
    "response_rate": "Low Marketing Engagement",
    "acceptance_rate": "Offer Rejection",
    "txn_count": "Low Usage",
    "recency": "Low Recent Activity",
    "frequency": "Low Purchase Frequency",
    "monetary": "Low Monetary Value",
}


def _get_feature_cols(df: pd.DataFrame) -> list[str]:
    exclude = {
        "customer_id", "is_churned", "churn_label", "is_active", "signup_date",
        "segment_name", "cluster_id", "rfm_score", "churn_probability", "risk_level",
        "top_driver_1", "top_driver_2", "top_driver_3",
    }
    return [c for c in df.select_dtypes(include=[np.number]).columns if c not in exclude]


def _build_shap_explainer(model, X: pd.DataFrame):
    """Build SHAP TreeExplainer (lazy import)."""
    try:
        import shap
        return shap.TreeExplainer(model)
    except ImportError:
        return None


def _explain_drivers_shap(explainer, X: pd.DataFrame, feature_cols: list[str], row_idx: int) -> list[str]:
    """Top 3 churn drivers via SHAP values for one customer."""
    import shap
    row = X.iloc[[row_idx]]
    shap_values = explainer.shap_values(row)
    if isinstance(shap_values, list):
        shap_values = shap_values[1]  # positive class
    sv = shap_values[0]
    pairs = sorted(zip(feature_cols, sv), key=lambda x: -abs(x[1]))
    drivers = []
    for feat, val in pairs:
        if abs(val) < 0.01:
            continue
        label = DRIVER_LABELS.get(feat, feat.replace("_", " ").title())
        drivers.append(label)
        if len(drivers) >= 3:
            break
    return drivers or ["Multiple Factors"]


def _explain_drivers_fallback(model, X: pd.DataFrame, feature_cols: list[str], row_idx: int) -> list[str]:
    """Fallback using XGBoost feature importances."""
    importances = model.feature_importances_
    feat_imp = sorted(zip(feature_cols, importances), key=lambda x: -x[1])
    drivers = []
    row = X.iloc[row_idx]
    for feat, imp in feat_imp[:5]:
        if imp < 0.02:
            continue
        label = DRIVER_LABELS.get(feat, feat.replace("_", " ").title())
        if feat in ("late_payments", "complaint_count", "monthly_charges") and row[feat] > X[feat].median():
            drivers.append(label)
        elif feat in ("tenure_months", "avg_satisfaction", "response_rate", "txn_count") and row[feat] < X[feat].median():
            drivers.append(label)
        elif imp > 0.03:
            drivers.append(label)
        if len(drivers) >= 3:
            break
    return drivers[:3] or ["Multiple Factors"]


def run_churn_prediction(features: pd.DataFrame, use_shap: bool = True) -> pd.DataFrame:
    """Train XGBoost churn model and score all customers with SHAP drivers."""
    os.makedirs(settings.model_dir, exist_ok=True)
    feature_cols = _get_feature_cols(features)
    X = features[feature_cols].fillna(0)
    y = features["churn_label"] if "churn_label" in features else features["is_churned"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=settings.random_seed, stratify=y
    )

    scale = (y_train == 0).sum() / max((y_train == 1).sum(), 1)
    model = XGBClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        scale_pos_weight=scale,
        random_state=settings.random_seed,
        eval_metric="auc",
    )
    model.fit(X_train, y_train, eval_set=[(X_test, y_test)], verbose=False)
    auc = roc_auc_score(y_test, model.predict_proba(X_test)[:, 1])
    print(f"Churn model (XGBoost) AUC: {auc:.4f}")

    explainer = _build_shap_explainer(model, X_train) if use_shap else None
    if explainer:
        print("SHAP explainability enabled.")
    else:
        print("SHAP not available — using feature importance fallback.")

    joblib.dump(
        {"model": model, "features": feature_cols, "auc": auc},
        os.path.join(settings.model_dir, "churn_model.joblib"),
    )

    proba = model.predict_proba(X)[:, 1]
    features = features.copy()
    features["churn_probability"] = proba
    features["risk_level"] = pd.cut(
        proba, bins=[0, 0.3, 0.6, 1.0], labels=["Low", "Medium", "High"]
    ).astype(str)

    explain_fn = (
        (lambda idx: _explain_drivers_shap(explainer, X, feature_cols, idx))
        if explainer
        else (lambda idx: _explain_drivers_fallback(model, X, feature_cols, idx))
    )

    scores = []
    for i, row in features.iterrows():
        idx = features.index.get_loc(i)
        drivers = explain_fn(idx)
        scores.append({
            "customer_id": row["customer_id"],
            "churn_probability": round(float(row["churn_probability"]), 4),
            "risk_level": row["risk_level"],
            "top_driver_1": drivers[0] if len(drivers) > 0 else None,
            "top_driver_2": drivers[1] if len(drivers) > 1 else None,
            "top_driver_3": drivers[2] if len(drivers) > 2 else None,
            "model_version": "xgb_shap_v2.0" if explainer else "xgb_v2.0",
        })

    scores_df = pd.DataFrame(scores)
    load_dataframe(scores_df, "churn_scores", if_exists="append")

    # Save SHAP summary for dashboard (sample for speed)
    if explainer:
        try:
            import shap
            sample = X.sample(min(500, len(X)), random_state=42)
            shap_values = explainer.shap_values(sample)
            if isinstance(shap_values, list):
                shap_values = shap_values[1]
            summary = pd.DataFrame({
                "feature": feature_cols,
                "mean_abs_shap": np.abs(shap_values).mean(axis=0),
            }).sort_values("mean_abs_shap", ascending=False)
            summary["driver_label"] = summary["feature"].map(
                lambda f: DRIVER_LABELS.get(f, f.replace("_", " ").title())
            )
            os.makedirs(settings.processed_data_dir, exist_ok=True)
            summary.to_csv(
                os.path.join(settings.processed_data_dir, "shap_feature_importance.csv"),
                index=False,
            )
        except Exception as e:
            print(f"SHAP summary export skipped: {e}")

    for col in ["churn_probability", "risk_level", "top_driver_1", "top_driver_2", "top_driver_3"]:
        if col in features.columns:
            features = features.drop(columns=[col])
    return features.merge(scores_df, on="customer_id", how="left")
