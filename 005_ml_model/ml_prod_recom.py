"""
Product recommendation via Truncated SVD collaborative filtering.

Uses leave-one-out evaluation on customers with 2+ categories so
Precision@K / Recall@K are meaningful.
"""

from __future__ import annotations

import ast
import os
import sys
import warnings
from datetime import datetime
from pathlib import Path

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD

warnings.filterwarnings("ignore")

_repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

from recomart_pkg import attr

get_dataset = attr('003_data_preparation.src.data_processed', 'get_dataset')

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MLFLOW_DIR = PROJECT_ROOT / "005_mlruns"
MLFLOW_DIR.mkdir(parents=True, exist_ok=True)
mlflow.set_tracking_uri(MLFLOW_DIR.resolve().as_uri())
mlflow.set_experiment("Product_Recommendation_SVD")

TOP_K = 3


def ensure_list(x):
    if isinstance(x, (list, tuple, np.ndarray)):
        return list(x)
    if pd.isna(x):
        return []
    if isinstance(x, str):
        try:
            parsed = ast.literal_eval(x)
            if isinstance(parsed, (list, tuple)):
                return list(parsed)
        except (ValueError, SyntaxError):
            pass
        if x:
            return [x]
    return [x]


def precision_recall_at_k(actual, predicted, k=TOP_K):
    predicted = predicted[:k]
    actual = set(actual)
    predicted_set = set(predicted)
    tp = len(actual & predicted_set)
    precision = tp / k if k > 0 else 0.0
    recall = tp / len(actual) if actual else 0.0
    return precision, recall


def build_matrix(interactions: pd.DataFrame) -> pd.DataFrame:
    return interactions.pivot_table(
        index="customer_id",
        columns="product_categories",
        values="weight",
        aggfunc="sum",
        fill_value=0.0,
    )


def fit_svd(matrix: pd.DataFrame):
    n_items = matrix.shape[1]
    if n_items < 2:
        raise RuntimeError("Need at least 2 product categories for SVD recommendations.")
    n_components = max(1, min(8, n_items - 1))
    svd = TruncatedSVD(n_components=n_components, random_state=42)
    user_factors = svd.fit_transform(matrix)
    reconstructed = pd.DataFrame(
        np.dot(user_factors, svd.components_),
        index=matrix.index,
        columns=matrix.columns,
    )
    return svd, n_components, reconstructed


def recommend(reconstructed, train_matrix, customer_id, top_k=TOP_K):
    if customer_id not in reconstructed.index:
        # cold-start: popularity
        popularity = train_matrix.sum(axis=0).sort_values(ascending=False)
        return popularity.head(top_k).index.tolist()

    scores = reconstructed.loc[customer_id]
    purchased = train_matrix.loc[customer_id] if customer_id in train_matrix.index else None
    if purchased is not None:
        unseen = scores[purchased <= 0]
        if not unseen.empty:
            return unseen.sort_values(ascending=False).head(top_k).index.tolist()
    return scores.sort_values(ascending=False).head(top_k).index.tolist()


if __name__ == "__main__":
    year = datetime.now().strftime("%Y")
    month = datetime.now().strftime("%m")
    day = datetime.now().strftime("%d")

    data = get_dataset(
        bucket="recomart-data-lake",
        layer="recomart_batch",
        dataset="merged_customer_data",
        year=year,
        month=month,
        day=day,
        prefix="merged",
    )

    df = data[["customer_id", "product_categories", "total_spend_x"]].dropna()
    df["product_categories"] = df["product_categories"].apply(ensure_list)
    df = df.explode("product_categories")
    df = df[df["product_categories"].notna() & (df["product_categories"] != "")]
    df["weight"] = pd.to_numeric(df["total_spend_x"], errors="coerce").fillna(1.0).clip(lower=1.0)
    # Prefer binary-ish interactions scaled by log spend for stability
    df["weight"] = 1.0 + np.log1p(df["weight"])

    # Keep customers with enough history for leave-one-out
    counts = df.groupby("customer_id")["product_categories"].nunique()
    eligible = counts[counts >= 2].index
    df = df[df["customer_id"].isin(eligible)].copy()
    print(f"Eligible customers for LOO eval (>=2 categories): {len(eligible)}")

    if df.empty:
        raise RuntimeError(
            "No customers with 2+ product categories. "
            "Re-run streaming ingestion with the enriched sample generator."
        )

    # Leave-one-out: hold out one random category per eligible user
    rng = np.random.default_rng(42)
    holdouts = []
    train_rows = []
    for cid, group in df.groupby("customer_id"):
        items = group["product_categories"].unique().tolist()
        held = items[int(rng.integers(0, len(items)))]
        holdouts.append({"customer_id": cid, "product_categories": held})
        train_rows.append(group[group["product_categories"] != held])

    train_df = pd.concat(train_rows, ignore_index=True)
    holdout_df = pd.DataFrame(holdouts)

    train_matrix = build_matrix(train_df)
    svd, n_components, reconstructed = fit_svd(train_matrix)

    precisions, recalls = [], []
    for _, row in holdout_df.iterrows():
        cid = row["customer_id"]
        actual = [row["product_categories"]]
        predicted = recommend(reconstructed, train_matrix, cid, top_k=TOP_K)
        p, r = precision_recall_at_k(actual, predicted, k=TOP_K)
        precisions.append(p)
        recalls.append(r)

    mean_precision = float(np.mean(precisions)) if precisions else 0.0
    mean_recall = float(np.mean(recalls)) if recalls else 0.0

    print("Model Evaluation Results")
    print("-------------------------")
    print(f"Precision@{TOP_K}: {mean_precision:.4f}")
    print(f"Recall@{TOP_K}:    {mean_recall:.4f}")
    print(f"Eval users: {len(precisions)} | n_components: {n_components}")

    evaluation_matrix_path = os.path.join(
        _repo_root, "evaluation_matrix", "product_recommendation", f"{year}_{month}_{day}"
    )
    os.makedirs(evaluation_matrix_path, exist_ok=True)
    metrics_path = os.path.join(evaluation_matrix_path, "model_metrics.csv")
    pd.DataFrame(
        [{"precision_at_k": mean_precision, "recall_at_k": mean_recall, "k": TOP_K}]
    ).to_csv(metrics_path, index=False)

    # Full model on all interactions for serving sample
    full_matrix = build_matrix(df)
    svd_full, n_components_full, reconstructed_full = fit_svd(full_matrix)

    if mlflow.active_run():
        mlflow.end_run()

    with mlflow.start_run(run_name="SVD_Collaborative_Filtering"):
        mlflow.log_param("model_type", "Matrix Factorization - SVD")
        mlflow.log_param("n_components", n_components_full)
        mlflow.log_param("top_k", TOP_K)
        mlflow.log_param("eval_protocol", "leave_one_out")
        mlflow.log_metric("precision_at_k", mean_precision)
        mlflow.log_metric("recall_at_k", mean_recall)
        mlflow.log_artifact(metrics_path)
        mlflow.sklearn.log_model(svd_full, "svd_model")
        mlflow.log_text(
            f"""Model Performance Report
--------------------------
Model Type: Matrix Factorization (SVD)
Eval: leave-one-out
Precision@{TOP_K}: {mean_precision:.4f}
Recall@{TOP_K}: {mean_recall:.4f}
""",
            artifact_file="product_recommendation_performance_report.txt",
        )

    sample_customer = reconstructed_full.index[0]
    print(f"Sample recommendations for customer {sample_customer}:")
    print(recommend(reconstructed_full, full_matrix, sample_customer, top_k=TOP_K))
