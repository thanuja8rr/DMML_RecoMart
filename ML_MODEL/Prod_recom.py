import sys
import os
from datetime import datetime
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
import joblib
import warnings

warnings.filterwarnings("ignore")

# Ensure repository root is on sys.path
_repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

from data_preparation.src.data_processed import get_dataset

if __name__ == "__main__":

    year = datetime.now().strftime("%Y")
    month = datetime.now().strftime("%m")
    day = datetime.now().strftime("%d")

    # Load same dataset used for optimal pricing
    data_customer_details = get_dataset(
        bucket="recomart-data-lake",
        layer="recomart_batch",
        dataset="merged_customer_data",
        year=year,
        month=month,
        day=day,
        prefix="merged"
    )

    print("---------------Dataset Info---------------")
    print(data_customer_details.info())

    print("---------------Sample Data---------------")
    print(data_customer_details.head())

    # ==========================================================
    # STEP 1: Select required columns
    # CHANGE product_id COLUMN NAME IF REQUIRED
    # ==========================================================
    df = data_customer_details[[
        'customer_id',
        'product_id',        # <-- change if column name differs
        'total_spend_x'
    ]].dropna()

    # ==========================================================
    # STEP 2: Create Customer–Product Interaction Matrix
    # ==========================================================
    interaction_matrix = df.pivot_table(
        index='customer_id',
        columns='product_id',
        values='total_spend_x',
        aggfunc='sum',
        fill_value=0
    )

    print("Interaction matrix shape:", interaction_matrix.shape)

    # ==========================================================
    # STEP 3: Compute Customer Similarity
    # ==========================================================
    customer_similarity = cosine_similarity(interaction_matrix)
    customer_similarity_df = pd.DataFrame(
        customer_similarity,
        index=interaction_matrix.index,
        columns=interaction_matrix.index
    )

    # ==========================================================
    # STEP 4: Recommendation Function
    # ==========================================================
    def recommend_products(customer_id, top_n=5):
        """
        Recommend top N products for a given customer
        """
        if customer_id not in interaction_matrix.index:
            return []

        # Similar customers
        similar_customers = customer_similarity_df[customer_id].sort_values(ascending=False)[1:6]

        # Weighted product scores
        weighted_scores = np.zeros(interaction_matrix.shape[1])

        for sim_customer, sim_score in similar_customers.items():
            weighted_scores += sim_score * interaction_matrix.loc[sim_customer].values

        product_scores = pd.Series(
            weighted_scores,
            index=interaction_matrix.columns
        )

        # Remove already purchased products
        purchased_products = interaction_matrix.loc[customer_id]
        product_scores = product_scores[purchased_products == 0]

        return product_scores.sort_values(ascending=False).head(top_n)

    # ==========================================================
    # STEP 5: Example Recommendation
    # ==========================================================
    sample_customer = interaction_matrix.index[0]
    recommendations = recommend_products(sample_customer, top_n=5)

    print(f"\nTop product recommendations for Customer {sample_customer}:")
    print(recommendations)

    # ==========================================================
    # STEP 6: Save Recommendation Artifacts
    # ==========================================================
    model_path = os.path.join(_repo_root, 'models', f"{year}_{month}_{day}")
    os.makedirs(model_path, exist_ok=True)

    joblib.dump(interaction_matrix, os.path.join(model_path, 'interaction_matrix.joblib'))
    joblib.dump(customer_similarity_df, os.path.join(model_path, 'customer_similarity.joblib'))

    print(f"\nRecommendation model saved to: {model_path}")

