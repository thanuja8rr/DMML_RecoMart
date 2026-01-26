import pandas as pd
import os

def load_user_features():
    path = "feature_store/latest/user_features.parquet"
    return pd.read_parquet(path)