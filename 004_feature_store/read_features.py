from pathlib import Path

import pandas as pd

_FEATURE_PATH = Path(__file__).resolve().parent / "latest" / "user_features.parquet"


def load_user_features():
    return pd.read_parquet(_FEATURE_PATH)


if __name__ == "__main__":
    df = load_user_features()
    print(f"Loaded {len(df)} rows from feature store")
    print(df.head())
