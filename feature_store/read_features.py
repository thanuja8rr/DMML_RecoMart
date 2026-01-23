import pandas as pd
import os

BASE_PATH = "feature_store/versions"

def load_user_features(version):
    path = os.path.join(BASE_PATH, version, "user_features.parquet")
    return pd.read_parquet(path)
