"""
Publish user features to the local Feature Store (Step 7 helper).

Normally invoked from 003_data_preparation.src.data_merged; this module
can also be run directly after merged features exist on disk.
"""

from __future__ import annotations

import os
from datetime import datetime

import pandas as pd

from recomart_pkg import attr

publish_user_features = attr("004_feature_store.publish_features", "publish_user_features")


def _latest_merged_csv() -> str:
    base = os.path.join("003_data_preparation", "src", "data", "merged_data")
    if not os.path.isdir(base):
        raise FileNotFoundError(f"No merged data directory at {base}")

    dated_dirs = sorted(
        d for d in os.listdir(base)
        if os.path.isdir(os.path.join(base, d))
    )
    if not dated_dirs:
        raise FileNotFoundError("No dated merged_data folders found.")

    latest = dated_dirs[-1]
    csv_path = os.path.join(base, latest, "merged_customer_data.csv")
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Merged CSV not found: {csv_path}")
    return csv_path


if __name__ == "__main__":
    csv_path = _latest_merged_csv()
    print(f"Publishing features from {csv_path}")
    df = pd.read_csv(csv_path)
    result = publish_user_features(df, archive=True)
    print(result)
