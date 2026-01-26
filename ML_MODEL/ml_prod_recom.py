
import sys
import os
from datetime import datetime
import numpy as np
import pandas as pd
import ast
import warnings
import mlflow
import mlflow.sklearn

from sklearn.metrics.pairwise import cosine_similarity
from sklearn.decomposition import TruncatedSVD
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

# Ensure repository root is on sys.path
_repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

from data_preparation.src.data_processed import get_dataset

from pathlib import Path
import mlflow

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MLFLOW_DIR = PROJECT_ROOT / "mlruns"
MLFLOW_DIR.mkdir(parents=True, exist_ok=True)

mlflow.set_tracking_uri(MLFLOW_DIR.as_uri())
mlflow.set_experiment("Product_Recommendation_SVD")



# -----------------------------
# Utility functions
# -----------------------------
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
    return [x]


def precision_recall_at_k(actual, predicted, k=5):
    predicted = predicted[:k]
    actual = set(actual)
    predicted = set(predicted)

    tp = len(actual & predicted)
    precision = tp / k if k > 0 else 0
    recall = tp / len(actual) if len(actual) > 0 else 0
    return precision, recall


# -----------------------------
# Main Pipeline
# -----------------------------
if __name__ == "__main__":

    year = datetime.now().strftime("%Y")
    month = datetime.now().strftime("%m")
    day = datetime.now().strftime("%d")

    # =========================================================
    # 1. Load Dataset
    # =========================================================
    data_customer_details = get_dataset(
        bucket="recomart-data-lake",
        layer="recomart_batch",
        dataset="merged_customer_data",
        year=year,
        month=month,
        day=day,
        prefix="merged"
    )

    df = data_customer_details[[
        'customer_id',
        'product_categories',
        'total_spend_x'
    ]].dropna()

    df['product_categories'] = df['product_categories'].apply(ensure_list)
    df = df.explode('product_categories')

    # =========================================================
    # 2. Train / Test Split (User-level holdout)
    # =========================================================
    train_df, test_df = train_test_split(
        df, test_size=0.2, random_state=42, shuffle=True
    )

    # =========================================================
    # 3. Interaction Matrix (TRAIN)
    # =========================================================
    interaction_matrix = train_df.pivot_table(
        index='customer_id',
        columns='product_categories',
        values='total_spend_x',
        aggfunc='sum',
        fill_value=0
    )

    # =========================================================
    # 4. Collaborative Filtering - Matrix Factorization (SVD)
    # =========================================================
    n_components = min(20, interaction_matrix.shape[1] - 1)

    svd = TruncatedSVD(
        n_components=n_components,
        random_state=42
    )

    user_factors = svd.fit_transform(interaction_matrix)
    item_factors = svd.components_

    reconstructed_matrix = np.dot(user_factors, item_factors)
    reconstructed_df = pd.DataFrame(
        reconstructed_matrix,
        index=interaction_matrix.index,
        columns=interaction_matrix.columns
    )

    # =========================================================
    # 5. Recommendation Function
    # =========================================================
    def recommend_svd(customer_id, top_k=5):
        if customer_id not in reconstructed_df.index:
            return []

        scores = reconstructed_df.loc[customer_id]
        purchased = interaction_matrix.loc[customer_id]

        # Try recommending unseen items first
        unseen_scores = scores[purchased == 0]

        if unseen_scores.empty:
            # Fallback: recommend top-K items by score
            return scores.sort_values(ascending=False).head(top_k).index.tolist()

        return unseen_scores.sort_values(ascending=False).head(top_k).index.tolist()
    
    # =========================================================
    # 6. Evaluation
    # =========================================================
    precisions, recalls = [], []

    for customer_id, group in test_df.groupby('customer_id'):
        actual_items = group['product_categories'].unique().tolist()
        predicted_items = recommend_svd(customer_id, top_k=5)

        if len(predicted_items) == 0:
            continue

        p, r = precision_recall_at_k(actual_items, predicted_items, k=5)
        precisions.append(p)
        recalls.append(r)

    mean_precision = np.mean(precisions)
    mean_recall = np.mean(recalls)

    print("Model Evaluation Results")
    print("-------------------------")
    print(f"Precision@5: {mean_precision:.4f}")
    print(f"Recall@5:    {mean_recall:.4f}")

    metrics_df = pd.DataFrame([{
    "precision_at_5": mean_precision,
    "recall_at_5": mean_recall
    }])

    evaluation_matrix_path = os.path.join(_repo_root, "evaluation_matrix", "product_recommendation", f"{year}_{month}_{day}")
    os.makedirs(evaluation_matrix_path, exist_ok=True)
    metrics_path = os.path.join(evaluation_matrix_path, "model_metrics.csv")
    metrics_df.to_csv(metrics_path, index=False)

    mlflow.log_artifact(metrics_path)

    # =========================================================
    # 7. MLflow Tracking
    # =========================================================
    mlflow.set_experiment("Product_Recommendation_SVD")

    if mlflow.active_run():
        mlflow.end_run()
    
    with mlflow.start_run(run_name="SVD_Collaborative_Filtering"):

        mlflow.log_param("model_type", "Matrix Factorization - SVD")
        mlflow.log_param("n_components", n_components)
        mlflow.log_param("top_k", 5)

        mlflow.log_metric("precision_at_5", mean_precision)
        mlflow.log_metric("recall_at_5", mean_recall)

        mlflow.sklearn.log_model(svd, "svd_model")

        mlflow.log_text(
            f"""Model Performance Report
            --------------------------
            Model Type: Matrix Factorization (SVD)
            Precision@5: {mean_precision:.4f}
            Recall@5: {mean_recall:.4f}
            """,
            artifact_file="product_recommendation_performance_report.txt"
        )

    # =========================================================
    # 8. Sample Recommendation Output
    # =========================================================
    sample_customer = reconstructed_df.index[0]
    print(f"Sample recommendations for customer {sample_customer}:")
    print(recommend_svd(sample_customer, top_k=5))
