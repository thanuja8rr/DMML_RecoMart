"""
Local streaming ingestion (Step 4) without Kafka.

Reads transaction CSV files from 001_streaming/data/incoming/,
writes Parquet to the local data lake under:
  raw/recomart_streaming/transactions/YYYY/MM/DD/
"""

from __future__ import annotations

import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytz

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from recomart_pkg import attr

DEFAULT_BUCKET = attr('002_storage.local_data_lake', 'DEFAULT_BUCKET')
write_parquet = attr('002_storage.local_data_lake', 'write_parquet')

BASE_DATA_PATH = Path(__file__).resolve().parent / "data"
INCOMING = BASE_DATA_PATH / "incoming"
ARCHIVE = BASE_DATA_PATH / "archive"
FAILED = BASE_DATA_PATH / "failed"

for folder in (INCOMING, ARCHIVE, FAILED):
    folder.mkdir(parents=True, exist_ok=True)


def generate_sample_transactions(out_path: Path, source_csv: Path | None = None) -> Path:
    """
    Build multi-purchase transactions so collaborative filtering and
    spend models have enough signal (several categories per customer).
    """
    if source_csv is None:
        source_csv = (
            Path(__file__).resolve().parents[1]
            / "001_batch_ingestion/data/archive/customer_details/customer_details_1.csv"
        )

    customers = pd.read_csv(source_csv)
    categories = ["Electronics", "Clothing", "Home", "Sports", "Books"]
    methods = ["Credit Card", "Debit Card", "PayPal", "Cash"]
    rng = np.random.default_rng(42)
    base_date = datetime(2026, 1, 1)

    rows = []
    # Use most customers; 2–5 purchases each across different categories
    for i, row in customers.iterrows():
        cid = row["Customer_ID"]
        n_txns = int(rng.integers(2, 6))
        chosen = rng.choice(categories, size=n_txns, replace=False)
        spend = float(row.get("Total Spend", 100))
        age = int(row.get("Age", 30))
        gender = row.get("Gender", "Unknown")
        city = row.get("City", "Unknown")
        items = int(row.get("Items Purchased", 1))

        for j, cat in enumerate(chosen):
            qty = int(rng.integers(1, 4))
            unit = round(max(10.0, spend / (8 + j) * float(rng.uniform(0.6, 1.4))), 2)
            amount = round(unit * qty, 2)
            day_offset = int(rng.integers(0, 90))
            rows.append(
                {
                    "Customer ID": cid,
                    "Customer Name": f"Customer_{cid}",
                    "Purchase Date": (base_date + timedelta(days=day_offset)).strftime(
                        "%Y-%m-%d"
                    ),
                    "Product Category": cat,
                    "Product Price": unit,
                    "Quantity": qty,
                    "Total Purchase Amount": amount,
                    "Payment Method": methods[int(rng.integers(0, len(methods)))],
                    "Age": age,
                    "Gender": gender,
                    "Churn": int(rng.random() < 0.08),
                    "City": city,
                    "Returns": int(items % 3),
                }
            )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(
        f"Generated sample transactions: {out_path} "
        f"({len(rows)} rows, {customers.shape[0]} customers)"
    )
    return out_path


def ingest_file(csv_path: Path, bucket: str = DEFAULT_BUCKET) -> Path:
    # Use IST so partition dates match batch / prep / validation runners
    ist = pytz.timezone("Asia/Kolkata")
    now = datetime.now(ist)
    df = pd.read_csv(csv_path)
    prefix = (
        f"raw/recomart_streaming/transactions/"
        f"{now.strftime('%Y')}/{now.strftime('%m')}/{now.strftime('%d')}"
    )
    ts = int(now.timestamp())
    return write_parquet(df, bucket, prefix, filename=f"transactions_{ts}.parquet")


def run() -> Path:
    csv_files = list(INCOMING.glob("*.csv"))
    if not csv_files:
        sample = INCOMING / "transactions_sample.csv"
        generate_sample_transactions(sample)
        csv_files = [sample]

    csv_path = csv_files[0]
    processing = BASE_DATA_PATH / "processing" / csv_path.name
    processing.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(csv_path), processing)

    try:
        out = ingest_file(processing)
        shutil.move(str(processing), ARCHIVE / csv_path.name)
        print(f"Streaming ingestion complete: {out}")
        return out
    except Exception:
        if processing.exists():
            shutil.move(str(processing), FAILED / csv_path.name)
        raise


if __name__ == "__main__":
    run()
