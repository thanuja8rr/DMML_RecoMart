import pandas as pd

from recomart_pkg import attr

read_parquet_prefix = attr("002_storage.local_data_lake", "read_parquet_prefix")


def read_parquet_from_s3_path(path: str) -> pd.DataFrame:
    """Reads parquet data from a local filesystem path."""
    return pd.read_parquet(path)


def read_parquet_from_s3(bucket: str, prefix: str) -> pd.DataFrame:
    """
    Reads parquet under a local data lake prefix.

    For raw partitions, prefer the latest file so re-ingests on the same
    day do not multiply rows. Transformed/merged writers keep a single part.
    """
    latest_only = prefix.startswith("raw/")
    return read_parquet_prefix(bucket, prefix, latest_only=latest_only)
