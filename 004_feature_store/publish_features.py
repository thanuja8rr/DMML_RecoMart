import os
from datetime import datetime
from pathlib import Path

import pytz

# FEATURE STORE PATHS (absolute to repo, independent of cwd)
BASE_PATH = Path(__file__).resolve().parent
LATEST_PATH = str(BASE_PATH / "latest")
ARCHIVE_PATH = str(BASE_PATH / "archive")

# Core contract + stronger predictors for pricing / propensity models
REQUIRED_COLS = [
    "customer_id",
    "clicks",
    "session_count",
    "avg_session_duration",
    "wishlist_adds",
    "cart_abandon_rate",
    "frequency",
    "recency",
    "days_since_last_purchase",
    "total_spend_x",
    "avg_order_value_x",
    "total_orders",
    "items_purchased",
    "segment_label",
    "churn_flag",
]

OPTIONAL_COLS = [
    "age",
    "membership_type",
    "city",
    "average_rating",
    "discount_applied",
    "satisfaction_level",
    "monetary",
    "pages_viewed",
    "avg_product_price",
    "total_quantity",
    "total_returns",
]


def publish_user_features(df, archive=False):
    """
    Publishes user features to a stable Feature Store.

    - Always updates 004_feature_store/latest/user_features.parquet
    - Optionally archives a dated snapshot if archive=True
    """
    missing = set(REQUIRED_COLS) - set(df.columns)
    assert not missing, f"Missing features in Feature Store publish: {missing}"

    cols = REQUIRED_COLS + [c for c in OPTIONAL_COLS if c in df.columns]
    user_features = df[cols].copy()

    os.makedirs(LATEST_PATH, exist_ok=True)
    latest_file = os.path.join(LATEST_PATH, "user_features.parquet")
    user_features.to_parquet(latest_file, index=False)
    print("Feature Store updated at 004_feature_store/latest/")

    if archive:
        ist = pytz.timezone("Asia/Kolkata")
        now = datetime.now(ist)
        version = f"v{now.strftime('%Y%m%d')}"
        archive_dir = os.path.join(ARCHIVE_PATH, version)
        os.makedirs(archive_dir, exist_ok=True)
        archive_file = os.path.join(archive_dir, "user_features.parquet")
        user_features.to_parquet(archive_file, index=False)
        print(f"Feature Store archived at 004_feature_store/archive/{version}/")

    return {
        "status": "SUCCESS",
        "rows_written": len(user_features),
        "latest_path": latest_file,
        "archived": archive,
        "columns": cols,
    }
