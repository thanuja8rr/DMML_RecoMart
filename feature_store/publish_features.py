import os
from datetime import datetime

BASE_PATH = "feature_store/versions"

def publish_user_features(df, version=None):
    if not version:
        version = f"v{datetime.now().strftime('%Y%m%d')}"

    path = os.path.join(BASE_PATH, version)
    os.makedirs(path, exist_ok=True)

    user_features = df[[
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
        "churn_flag"
    ]]

    user_features.to_parquet(
        f"{path}/user_features.parquet",
        index=False
    )

    print(f"Published user features to version {version}")
    return version
