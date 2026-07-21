"""
One-shot local batch ingestion (Step 3).

Reads CSV files from 001_batch_ingestion/data/incoming/<dataset>/,
converts to Parquet, and writes to the local data lake under:
  raw/recomart_batch/<dataset>/YYYY/MM/DD/
"""

from __future__ import annotations

import datetime
import os
import shutil
import sys
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from recomart_pkg import attr

DEFAULT_BUCKET = attr('002_storage.local_data_lake', 'DEFAULT_BUCKET')
write_parquet = attr('002_storage.local_data_lake', 'write_parquet')

BASE_DATA_PATH = Path(__file__).resolve().parent / "data"
INCOMING_ROOT = BASE_DATA_PATH / "incoming"
ARCHIVE_ROOT = BASE_DATA_PATH / "archive"
TABLES = ("customer_details", "user_interactions")


def ingest_file(csv_path: Path, table_name: str, bucket: str = DEFAULT_BUCKET) -> Path:
    now = datetime.datetime.now()
    timestamp = now.strftime("%H-%M-%S")
    filename = csv_path.name
    name, _ = os.path.splitext(filename)
    parquet_file = f"{name}_{timestamp}.parquet"

    df = pd.read_csv(csv_path, low_memory=False)
    prefix = (
        f"raw/recomart_batch/{table_name}/"
        f"{now.year}/{now.month:02d}/{now.day:02d}"
    )
    out_path = write_parquet(df, bucket, prefix, filename=parquet_file)

    archive_dir = ARCHIVE_ROOT / table_name
    archive_dir.mkdir(parents=True, exist_ok=True)
    shutil.move(str(csv_path), archive_dir / filename)
    print(f"Archived {filename} -> {archive_dir / filename}")
    return out_path


def seed_incoming_from_archive() -> int:
    """Copy one CSV per dataset from archive into incoming if incoming is empty."""
    copied = 0
    for table in TABLES:
        incoming_dir = INCOMING_ROOT / table
        incoming_dir.mkdir(parents=True, exist_ok=True)
        archive_dir = ARCHIVE_ROOT / table
        if not archive_dir.exists():
            continue
        if any(incoming_dir.glob("*.csv")):
            continue
        archive_files = sorted(archive_dir.glob("*.csv"))
        if archive_files:
            shutil.copy2(archive_files[0], incoming_dir / archive_files[0].name)
            copied += 1
    return copied


def run() -> list[Path]:
    seed_incoming_from_archive()
    written: list[Path] = []

    for table in TABLES:
        incoming_dir = INCOMING_ROOT / table
        incoming_dir.mkdir(parents=True, exist_ok=True)
        for csv_path in sorted(incoming_dir.glob("*.csv")):
            written.append(ingest_file(csv_path, table))

    if not written:
        raise RuntimeError(
            "No CSV files found to ingest. Place files under "
            "001_batch_ingestion/data/incoming/<dataset>/ or archive/."
        )

    print(f"\nBatch ingestion complete: {len(written)} file(s) written to local data lake.")
    return written


if __name__ == "__main__":
    run()
