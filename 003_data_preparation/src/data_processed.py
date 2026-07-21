import sys
import os
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler

_repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)
    
from .reader import read_parquet_from_s3
from .runner import (
    load_yaml,
    build_source_prefix,
    build_target_prefix,
    build_merged_target_prefix,
)
    
def get_dataset(bucket, layer, dataset, year, month, day, prefix="source"):
    """
    Executes preparation for ONE logical job:
    (layer + dataset + YYYY/MM/DD)

    prefix: one of "source", "target", or "merged". Defaults to "source".
    """

    cfg = load_yaml(dataset)

    source_prefix = build_source_prefix(layer, dataset, year, month, day)
    target_prefix = build_target_prefix(dataset, year, month, day)
    # merged prefix is a simple convention; avoid importing upload_merged to prevent circular imports
    merged_prefix = build_merged_target_prefix(dataset, year, month, day)

    # Read ALL parquet files under the chosen prefix
    if prefix == "source":
        df = read_parquet_from_s3(bucket, source_prefix)
        print(f"Loaded {len(df)} rows from {bucket}/{source_prefix}")
    elif prefix == "target":
        df = read_parquet_from_s3(bucket, target_prefix)
        print(f"Loaded {len(df)} rows from {bucket}/{target_prefix}")
    elif prefix == "merged":
        df = read_parquet_from_s3(bucket, merged_prefix)
        print(f"Loaded {len(df)} rows from {bucket}/{merged_prefix}")
    else:
        raise ValueError("prefix must be one of 'source', 'target', or 'merged'")

    return df

def is_binary(series):
    return len(series.dropna().unique()) == 2

#Standardization using standardScalar
def df_standardize_strings(categorical_cols, numeric_cols):
    preprocessor = ColumnTransformer(
    transformers=[
        ("cat", OneHotEncoder(handle_unknown="ignore"), categorical_cols),
        ("num", StandardScaler(), numeric_cols)
    ]
)

def df_trim_whitespace(df, string_columns):
    for col in string_columns:
        df[col] = df[col].str.strip()
    return df

def data_plots(project_root, dataset, df_original, target):
    print(f"\nTarget: {target}")
    eda_folder = os.path.join(project_root, '..', '..', "artifacts", dataset, "eda")
    print(f"eda_folder: {eda_folder}")
    processed_folder = os.path.join(project_root, "data", dataset, "processed")
    print(f"processed_folder: {processed_folder}")
    os.makedirs(eda_folder, exist_ok=True)
    os.makedirs(processed_folder, exist_ok=True)
    eda_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    plots_dir = os.path.join(eda_folder, f"eda_plots_raw_{eda_timestamp}")
    os.makedirs(plots_dir, exist_ok=True)

    print("\n--- EDA on Raw Data ---")
    summary_stats = df_original.describe(include="all")
    print("\nSummary Statistics: for", dataset)
    print(summary_stats)
    
    summary_stats.to_csv(os.path.join(plots_dir, f"summary_statistics_{eda_timestamp}.csv"))
    # Ensure the target column exists before plotting with hue or as categorical x
    if target not in list(df_original.columns):
        print(f"Target column '{target}' not found in dataframe. Available columns: {list(df_original.columns)}")
        print(f"Skipping plots that require the '{target}' column.")
        return
    
    # Identify numeric columns (assume "SeniorCitizen" is already categorical)
    num_columns = df_original.select_dtypes(include=[np.number]).columns.tolist()
    
    binary_cols = [col for col in num_columns if is_binary(df_original[col])]
    non_binary_cols = [col for col in num_columns if col not in binary_cols]
    
    # Generate plots for non-binary numeric columns
    # Continuous hue targets (e.g. amount) break KDE / boxplots — fall back safely
    target_is_numeric = pd.api.types.is_numeric_dtype(df_original[target])
    high_cardinality_target = (
        target_is_numeric or df_original[target].nunique(dropna=True) > 20
    )

    for col in non_binary_cols:
        if col == target:
            continue
        try:
            plt.figure(figsize=(6, 4))
            if high_cardinality_target:
                sns.histplot(data=df_original, x=col, kde=False)
            else:
                sns.histplot(data=df_original, x=col, hue=target, kde=True)
            plt.title(f"Histogram of {col}" + ("" if high_cardinality_target else f" by {target}"))
            plt.tight_layout()
            plt.savefig(os.path.join(plots_dir, f"hist_{col}.png"))
            plt.close()
        except Exception as e:
            plt.close()
            print(f"Skipping hist plot for {col}: {e}")

        if high_cardinality_target:
            continue

        try:
            plt.figure(figsize=(6, 4))
            sns.boxplot(x=target, y=col, data=df_original)
            plt.title(f"Box Plot of {col} by {target}")
            plt.tight_layout()
            plt.savefig(os.path.join(plots_dir, f"box_{col}.png"))
            plt.close()
        except Exception as e:
            plt.close()
            print(f"Skipping box plot for {col}: {e}")
    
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
        prefix='target'
    )
    print("**********************************")
    print(f"customer_details information is: {data_customer_details.info()}")
    
    data_transaction = get_dataset(
        bucket="recomart-data-lake",
        layer="recomart_streaming",
        dataset="transactions",
        year=year,
        month=month,
        day=day,
        prefix='target'
    )
    print("**********************************")
    print(f"data_transaction information is: {data_transaction.info()}")

    data_user_interaction = get_dataset(
        bucket="recomart-data-lake",
        layer="recomart_batch",
        dataset="user_interactions",
        year=year,
        month=month,
        day=day,
        prefix='target'
    )
    print("**********************************")
    print(f"data_user_interaction information is: {data_user_interaction.info()}")

    df_original_cd = data_customer_details.copy()  # Preserve a copy for EDA comparison
    df_original_trans = data_transaction.copy()
    df_original_ui = data_user_interaction.copy()
    
    
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
    print(f"Project root: {project_root}")
    sys.path.append(project_root)
    current_dir = os.path.dirname(os.path.abspath(__file__))

    # Folder paths for EDA and processed outputs
    data_plots(project_root, "customer_details", df_original_cd, "satisfaction_level")
    data_plots(project_root, "transactions", df_original_trans,"total_purchase_amount")
    data_plots(project_root, "user_interactions", df_original_ui, "campaign_response")
    

    # Data preprocessing steps
    
    # Trim whitespace from string columns
    string_columns = df_original_cd.select_dtypes(include=["object"]).columns.tolist()

    df_original_cd = df_trim_whitespace(df_original_cd, string_columns)
    df_original_trans = df_trim_whitespace(df_original_trans, string_columns)
    df_original_ui = df_trim_whitespace(df_original_ui, string_columns)

    print("\n--- Missing Values in Original Data ---")
    print("Missing values in customer_details is:")
    print(df_original_cd.isnull().sum())
    print("Missing values in transactions is:")
    print(df_original_trans.isnull().sum())
    print("Missing values in user_interactions is:")
    print(df_original_ui.isnull().sum())


    print("\n--- Check for duplicates in Original Data ---")
    print("Duplicates in customer_details:")
    print(df_original_cd.duplicated().sum(), "| Shape:", df_original_cd.shape)
    print("Duplicates in transactions:")
    print(df_original_trans.duplicated().sum(), "| Shape:", df_original_trans.shape)
    print("Duplicates in user_interactions:")
    print(df_original_ui.duplicated().sum(), "| Shape:", df_original_ui.shape)
    
    # Aggregate transaction data per customer & category
    category_pref = (df_original_trans.groupby(["customer_id", "product_category"]).agg(total_spend=("total_purchase_amount", "sum")).reset_index())
    print("\n--- Category Preferences Sample ---")
    print(category_pref.head())
    
    # RFM-style features from transactions
    rfm_txn = (df_original_trans.groupby("customer_id").agg(txn_recency=("purchase_date", lambda x: (df_original_trans["purchase_date"].max() - x.max()).days),txn_frequency=("purchase_date", "count"),txn_monetary=("total_purchase_amount", "sum")).reset_index())
    print("\n--- RFM Transaction Features Sample ---")
    print(rfm_txn.head())

    # Merge all customer-level features
    customer_features = (df_original_cd.merge(df_original_ui, left_on="customer_id", right_on="customer_id").merge(rfm_txn, on="customer_id", how="left"))
    print("\n--- Merged Customer Features Sample ---")
    print(customer_features.head())