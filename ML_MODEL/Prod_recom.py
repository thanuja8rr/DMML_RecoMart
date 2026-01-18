import sys
import os
from datetime import datetime
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
import joblib
import warnings
import ast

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

    # STEP 1: Select required columns
    df = data_customer_details[[
        'customer_id',
        'product_categories',        
        'total_spend_x'
    ]].dropna()

    #Drop the 1/2 product names randomly from the product categories for all the customers
    def drop_random_categories(categories):
        if pd.isna(categories):
            return categories
        if isinstance(categories, (list, tuple)):
            categories_list = list(categories)
        elif isinstance(categories, str):
            try:
                parsed = ast.literal_eval(categories)
                if isinstance(parsed, (list, tuple)):
                    categories_list = list(parsed)
                else:
                    categories_list = [categories]
            except (ValueError, SyntaxError):
                categories_list = [categories]
        else:
            return categories

        n_to_drop = len(categories_list) // 2
        if n_to_drop == 0:
            return categories_list

        drop_indices = np.random.choice(len(categories_list), size=n_to_drop, replace=False)
        remaining_categories = [cat for idx, cat in enumerate(categories_list) if idx not in drop_indices]
        return remaining_categories
    
    df['product_categories'] = df['product_categories'].apply(drop_random_categories)
    # STEP 2: Create Customer–Product Interaction Matrix

    # product_categories may be stored as tuples/lists per customer (all categories they've purchased).
    # We need one row per (customer_id, product_category) so explode the category lists first.
    def ensure_list(x):
        # If it's already a list, tuple or array-like, convert to list first
        if isinstance(x, (list, tuple, np.ndarray)):
            return list(x)

        # Handle missing scalars
        if pd.isna(x):
            return []

        # If it's a string representation of a tuple/list, try to parse it (e.g. "('Books','Clothing')")
        if isinstance(x, str):
            s = x.strip()
            if (s.startswith('(') and s.endswith(')')) or (s.startswith('[') and s.endswith(']')):
                try:
                    parsed = ast.literal_eval(s)
                    if isinstance(parsed, (list, tuple)):
                        return list(parsed)
                except (ValueError, SyntaxError):
                    # fall through and treat as single string
                    pass

        # if it's a single string category, keep as single-element list
        return [x]

    df_exploded = df.copy()
    df_exploded['product_categories'] = df_exploded['product_categories'].apply(ensure_list)
    df_exploded = df_exploded.explode('product_categories')

    # Drop rows with no category after explosion
    df_exploded = df_exploded[df_exploded['product_categories'].notna()]

    # Now pivot to get customer x category interaction matrix (sum of spend per category)
    interaction_matrix = df_exploded.pivot_table(
        index='customer_id',
        columns='product_categories',
        values='total_spend_x',
        aggfunc='sum',
        fill_value=0
    )
    print("Interaction matrix shape:", interaction_matrix.shape)

    #weighted score is coming zero in recommend_products function because interaction_matrix is empty
    print("Interaction matrix sample:")
    # show a small sample (head) instead of random sample to avoid errors on small matrices
    print(interaction_matrix.head(5))
    # STEP 3: Compute Customer Similarity
    
    customer_similarity = cosine_similarity(interaction_matrix)
    customer_similarity_df = pd.DataFrame(
        customer_similarity,
        index=interaction_matrix.index,
        columns=interaction_matrix.index
    )

    print("df['product_categories'] sample:")
    print(df['product_categories'].sample(5))
    # STEP 4: Recommendation Function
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
        filtered_scores = product_scores[purchased_products == 0]

        # If the customer has already purchased all categories, return top-N by weighted score anyway
        if filtered_scores.empty:
            # fallback: return top-N categories by weighted score (may be already purchased)
            print(f"Customer {customer_id} has purchases in all categories; returning top {top_n} categories by weighted score as fallback.")
            return product_scores.sort_values(ascending=False).head(top_n)

        return filtered_scores.sort_values(ascending=False).head(top_n)

    # STEP 5: Recommendation
    
    sample_customer = interaction_matrix.index[0]
    recommendations = recommend_products(sample_customer, top_n=5)

    print(f"\nTop product recommendations for Customer {sample_customer}:")
    print(recommendations)

    # STEP 6: Save Recommendation Artifacts

    
    #model_path = os.path.join(_repo_root, 'models', f"{year}_{month}_{day}")
    #os.makedirs(model_path, exist_ok=True)

    #joblib.dump(interaction_matrix, os.path.join(model_path, 'interaction_matrix.joblib'))
   # joblib.dump(customer_similarity_df, os.path.join(model_path, 'customer_similarity.joblib'))

    #print(f"\nRecommendation model saved to: {model_path}")
