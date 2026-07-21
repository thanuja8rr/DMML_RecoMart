"""
Upload the merged customer dataset into the local data lake.

Writes to:
  merged/merged_customer_data/YYYY/MM/DD/
"""

from __future__ import annotations

import os
from datetime import datetime

import pandas as pd
import pytz

from recomart_pkg import attr

build_merged_target_prefix = attr('003_data_preparation.src.runner', 'build_merged_target_prefix')
write_parquet_to_s3 = attr('003_data_preparation.src.transformer', 'write_parquet_to_s3')
DEFAULT_BUCKET = attr('002_storage.local_data_lake', 'DEFAULT_BUCKET')


def _ist_date():
    ist = pytz.timezone("Asia/Kolkata")
    now = datetime.now().astimezone(ist)
    return now.strftime("%Y"), now.strftime("%m"), now.strftime("%d")


def _latest_merged_csv() -> str:
    base = os.path.join(
        os.path.dirname(__file__),
        "data",
        "merged_data",
    )
    if not os.path.isdir(base):
        raise FileNotFoundError(f"No merged data directory at {base}")

    dated_dirs = sorted(
        d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))
    )
    if not dated_dirs:
        raise FileNotFoundError("No dated merged_data folders found.")

    latest = dated_dirs[-1]
    csv_path = os.path.join(base, latest, "merged_customer_data.csv")
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Merged CSV not found: {csv_path}")
    return csv_path


if __name__ == "__main__":
    print("---------upload merged dataset to local data lake---------")
    year, month, day = _ist_date()
    csv_path = _latest_merged_csv()
    print(f"Reading merged CSV: {csv_path}")

    merged_customer_data = pd.read_csv(csv_path)
    target_prefix = build_merged_target_prefix(
        "merged_customer_data", year, month, day
    )
    out = write_parquet_to_s3(
        merged_customer_data,
        bucket=DEFAULT_BUCKET,
        target_prefix=target_prefix,
    )
    print(f"Uploaded merged dataset to {out}")
