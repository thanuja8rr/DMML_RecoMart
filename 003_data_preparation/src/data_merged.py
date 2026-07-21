import sys
from sklearn.compose import ColumnTransformer
from sklearn.discriminant_analysis import StandardScaler
from sklearn.preprocessing import OneHotEncoder
import yaml
import os
from datetime import datetime
from .data_processed import get_dataset
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from .reader import read_parquet_from_s3
from .transformer import (
    write_parquet_to_s3)
from .runner import (
    load_yaml,
    build_source_prefix,
    build_target_prefix,
)
from recomart_pkg import attr

publish_user_features = attr('004_feature_store.publish_features', 'publish_user_features')

if __name__ == "__main__":
    
    year = datetime.now().strftime("%Y")
    month = datetime.now().strftime("%m")
    day = datetime.now().strftime("%d")
    
    # Local test / debug only
    data_customer_details = get_dataset(
        bucket="recomart-data-lake",
        layer="recomart_batch",
        dataset="customer_details",
        year=year,
        month=month,
        day=day,
        prefix="target"
    )
    
    data_transaction = get_dataset(
        bucket="recomart-data-lake",
        layer="recomart_streaming",
        dataset="transactions",
        year=year,
        month=month,
        day=day,
        prefix="target"
    )
    
    data_user_interaction = get_dataset(
        bucket="recomart-data-lake",
        layer="recomart_batch",
        dataset="user_interactions",
        year=year,
        month=month,
        day=day,
        prefix="target"
    )
    
    print("Customer Details Sample:")
    print(data_customer_details.info())
    print("\nTransaction Sample:")
    print(data_transaction.info())
    print("\nUser Interaction Sample:")
    print(data_user_interaction.info())

    # groupby data_transaction on customer_id to get total purchase amount per customer
    
    customer_txn_agg = (data_transaction
    .groupby("customer_id", as_index=False)
    .agg(
        total_orders=("purchase_date", "count"),
        total_quantity=("quantity", "sum"),
        total_spend=("total_purchase_amount", "sum"),
        avg_order_value=("total_purchase_amount", "mean"),
        avg_product_price=("product_price", "mean"),
        total_returns=("returns", "sum"),
        churn_flag=("churn", "max"),
        last_purchase_date=("purchase_date", "max"),
        product_categories=("product_category", lambda x: list(set(x)))
    ))
    
    print("\nAggregated Customer Transaction Data Sample:")
    print(customer_txn_agg.info())
    
    # Merge all 3 datasets on customer_id
    df_merged = data_customer_details.merge(
        customer_txn_agg,
        on="customer_id",
        how="left"
    ).merge(
        data_user_interaction,
        on="customer_id",
        how="left"
    )

    print("\nMerged Dataset Sample:")
    print(df_merged.info())

    # One row per customer (raw re-ingests / multi-part sources can duplicate)
    before = len(df_merged)
    df_merged = df_merged.drop_duplicates(subset=["customer_id"], keep="first")
    print(f"Deduplicated merged rows: {before} -> {len(df_merged)}")

    # Preprocessing on merged dataset
    
    print("\n--- Missing Values in Merged Data ---")
    print(df_merged.isnull().sum())
    
    # Check for duplicates
    print("\n--- Check for duplicates in Merged Data ---")
    df_merged['product_categories'] = df_merged['product_categories'].apply(lambda x: tuple(sorted(x)) if isinstance(x, list) else x)
    print(df_merged.duplicated().sum(), "| Shape:", df_merged.shape)
    
    #Fill missing numerical values with median
    numerical_cols = df_merged.select_dtypes(include=["number"]).columns.tolist()
    for col in numerical_cols:
        median_value = df_merged[col].median()
        # avoid chained-assignment inplace calls (future pandas warning) — assign back
        df_merged[col] = df_merged[col].fillna(median_value)
    # Fill missing categorical values with mode (include pandas StringDtype)
    df_merged['product_categories'] = df_merged['product_categories'].apply(lambda x: tuple(sorted(x)) if isinstance(x, list) else x)
    categorical_cols = df_merged.select_dtypes(include=["object", "string", "category"]).columns.tolist()
    for col in categorical_cols:
        # .mode() can return complex objects (e.g. tuples for product_categories)
        # pandas.fillna requires a scalar value; tuples/lists may be rejected.
        # Handle compound-mode values explicitly.
        modes = df_merged[col].mode()
        if len(modes) == 0:
            mode_value = None
        else:
            mode_value = modes.iloc[0]

        if mode_value is None:
            # nothing to fill
            continue

        # If mode is a non-scalar (tuple/list/dict), use apply to replace nulls
        if isinstance(mode_value, (tuple, list, dict, set)):
            df_merged[col] = df_merged[col].apply(lambda x: mode_value if pd.isnull(x) else x)
        else:
            df_merged[col] = df_merged[col].fillna(mode_value)
        
    print("\n--- Post-Imputation Missing Values in Merged Data ---")
    print(df_merged.isnull().sum())
    
    #Drop last_purchase_date as it's not needed for modeling
    df_merged.drop(columns=["last_purchase_date"], inplace=True)
    
    print("\n--- Final Merged Data Info ---")
    print(df_merged.info())

    #Save merged dataframe as csv under data/
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
    print(f"Project root: {project_root}")
    CSV_PATH = os.path.join(project_root, "data/merged_data", f"{year}_{month}_{day}")
    print(f"Saving merged data to {CSV_PATH}")
    os.makedirs(CSV_PATH, exist_ok=True)
    df_merged.to_csv(os.path.join(CSV_PATH, "merged_customer_data.csv"), index=False)

    # Feature Store publish (latest + dated archive snapshot)
    feature_version = publish_user_features(df_merged, archive=True)
    print(f"Features published to Feature Store: {feature_version}")