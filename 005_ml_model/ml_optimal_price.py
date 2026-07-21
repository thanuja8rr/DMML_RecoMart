"""
Optimal pricing / spend prediction from Feature Store features.

Improvements vs. baseline:
- richer feature set (demographics + engagement + transactional)
- drop near-constant columns
- HistGradientBoostingRegressor (stronger tabular regressor)
- log-target transform for skewed spend
"""

from __future__ import annotations

import os
import sys
import warnings
from datetime import datetime
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import RandomizedSearchCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

warnings.filterwarnings("ignore")

_repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

from recomart_pkg import attr

load_user_features = attr('004_feature_store.read_features', 'load_user_features')

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MLFLOW_DIR = PROJECT_ROOT / "005_mlruns"
MLFLOW_DIR.mkdir(parents=True, exist_ok=True)
mlflow.set_tracking_uri(MLFLOW_DIR.resolve().as_uri())
mlflow.set_experiment("Optimal_Price_Prediction")


def _drop_near_constant(X: pd.DataFrame, threshold: float = 0.99) -> pd.DataFrame:
    keep = []
    for col in X.columns:
        series = X[col]
        if series.nunique(dropna=True) <= 1:
            print(f"Dropping constant feature: {col}")
            continue
        # high dominance of a single value
        top_frac = series.value_counts(normalize=True, dropna=True).iloc[0]
        if top_frac >= threshold:
            print(f"Dropping near-constant feature: {col} (top={top_frac:.2%})")
            continue
        keep.append(col)
    return X[keep]


if __name__ == "__main__":
    year = datetime.now().strftime("%Y")
    month = datetime.now().strftime("%m")
    day = datetime.now().strftime("%d")

    data = load_user_features()
    PLOT_PATH = os.path.join(_repo_root, "005_ml_model", "plots", f"{year}_{month}_{day}")
    os.makedirs(PLOT_PATH, exist_ok=True)

    print("---------------Feature Store Data Info---------------")
    print(data.info())
    print(data.head())

    plt.figure(figsize=(10, 6))
    sns.histplot(data["total_spend_x"], bins=30, kde=True)
    plt.title("Total Spend Distribution")
    plt.xlabel("Total Spend")
    plt.ylabel("Frequency")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_PATH, "price_distribution.png"))
    plt.close()

    # Target: customer profile spend; drop id + target leakage cols
    y = data["total_spend_x"].astype(float)
    X = data.drop(columns=["customer_id", "total_spend_x", "total_spend_y"], errors="ignore")
    X = _drop_near_constant(X)

    # Engineered ratios that often help spend models
    if {"clicks", "session_count"}.issubset(X.columns):
        X["clicks_per_session"] = X["clicks"] / X["session_count"].replace(0, np.nan)
    if {"wishlist_adds", "session_count"}.issubset(X.columns):
        X["wishlist_per_session"] = X["wishlist_adds"] / X["session_count"].replace(0, np.nan)
    if {"monetary", "frequency"}.issubset(X.columns):
        X["monetary_per_freq"] = X["monetary"] / X["frequency"].replace(0, np.nan)

    baseline_rmse = float(np.sqrt(mean_squared_error(y, np.full(len(y), y.mean()))))
    print(f"Baseline (predict mean) RMSE: {baseline_rmse:.4f}")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    num_cols = X_train.select_dtypes(include=[np.number, "bool"]).columns.tolist()
    cat_cols = X_train.select_dtypes(include=["object", "category", "string"]).columns.tolist()
    print(f"Numeric cols: {num_cols}")
    print(f"Categorical cols: {cat_cols}")

    # HistGradientBoosting supports native categorical via ordinal encoding
    num_pipe = Pipeline([("imputer", SimpleImputer(strategy="median"))])
    cat_pipe = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "ord",
                OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
            ),
        ]
    )

    pre = ColumnTransformer(
        [
            ("num", num_pipe, num_cols),
            ("cat", cat_pipe, cat_cols),
        ],
        remainder="drop",
    )

    hgb = HistGradientBoostingRegressor(
        random_state=42,
        early_stopping=True,
        validation_fraction=0.1,
    )
    model = Pipeline([("pre", pre), ("model", hgb)])
    ttr = TransformedTargetRegressor(
        regressor=model, func=np.log1p, inverse_func=np.expm1
    )

    param_dist = {
        "regressor__model__max_depth": [3, 5, 8, None],
        "regressor__model__learning_rate": [0.03, 0.05, 0.1],
        "regressor__model__max_iter": [150, 250, 400],
        "regressor__model__min_samples_leaf": [10, 20, 40],
        "regressor__model__l2_regularization": [0.0, 0.1, 1.0],
    }

    search = RandomizedSearchCV(
        ttr,
        param_distributions=param_dist,
        n_iter=12,
        scoring="neg_mean_squared_error",
        cv=3,
        random_state=42,
        n_jobs=-1,
        verbose=1,
    )
    search.fit(X_train, y_train)
    best = search.best_estimator_
    print("Best params:", search.best_params_)

    y_pred = best.predict(X_test) # type: ignore
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    mae = float(mean_absolute_error(y_test, y_pred))
    r2 = float(r2_score(y_test, y_pred))
    print(f"Test RMSE: {rmse:.4f}")
    print(f"Test MAE: {mae:.4f}")
    print(f"Test R^2: {r2:.4f}")
    print(f"Baseline RMSE: {baseline_rmse:.4f}")

    eval_dir = os.path.join(
        _repo_root, "evaluation_matrix", "optimal_price", f"{year}_{month}_{day}"
    )
    os.makedirs(eval_dir, exist_ok=True)
    evaluation_df = pd.DataFrame({"y_true": y_test, "y_pred": y_pred})
    evaluation_df["error"] = evaluation_df["y_true"] - evaluation_df["y_pred"]
    evaluation_df["abs_error"] = evaluation_df["error"].abs()
    evaluation_df.to_csv(os.path.join(eval_dir, "model_evaluation.csv"), index=False)

    if mlflow.active_run():
        mlflow.end_run()

    with mlflow.start_run(run_name="Price_Regression_Model"):
        mlflow.log_param("model_type", "HistGradientBoostingRegressor")
        for param, value in search.best_params_.items():
            mlflow.log_param(param, value)
        mlflow.log_metric("test_rmse", rmse)
        mlflow.log_metric("test_mae", mae)
        mlflow.log_metric("test_r2", r2)
        mlflow.log_metric("baseline_rmse", baseline_rmse)
        mlflow.sklearn.log_model(best, "optimal_price_model")
        mlflow.log_text(
            f"""Model Performance Report
--------------------------
Model Type: HistGradientBoostingRegressor
Test RMSE: {rmse:.4f}
Test MAE:  {mae:.4f}
Test R^2:  {r2:.4f}
Baseline RMSE: {baseline_rmse:.4f}
""",
            artifact_file="optimal_price_performance_report.txt",
        )

    plt.figure(figsize=(6, 6))
    plt.scatter(y_test, y_pred, alpha=0.3)
    mn, mx = min(y_test.min(), y_pred.min()), max(y_test.max(), y_pred.max())
    plt.plot([mn, mx], [mn, mx], "r--")
    plt.xlabel("y_true")
    plt.ylabel("y_pred")
    plt.title("Predicted vs True")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_PATH, "pred_vs_true.png"))
    plt.close()

    plt.figure(figsize=(6, 4))
    plt.hist(y_test - y_pred, bins=50)
    plt.title("Residuals")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_PATH, "residuals.png"))
    plt.close()

    model_dir = os.path.join(_repo_root, "models", f"{year}_{month}_{day}")
    os.makedirs(model_dir, exist_ok=True)
    joblib.dump(best, os.path.join(model_dir, "best_price_model.joblib"))
    print(f"Saved best model to models/{year}_{month}_{day}/best_price_model.joblib")

    sample_input = X_test.iloc[0:1]
    print(f"Predicted optimal price for sample input:\n{best.predict(sample_input)}") #type: ignore
