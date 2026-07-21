import pandas as pd

from recomart_pkg import attr

read_parquet_prefix = attr("002_storage.local_data_lake", "read_parquet_prefix")
local_uri = attr("002_storage.local_data_lake", "local_uri")


def read_raw_partition(contract, year, month, day):
    """
    Reads RAW Parquet data from the local data lake:
    <bucket>/<source.prefix>/yyyy/mm/dd/*.parquet

    Uses the latest file when multiple immutable ingest parts exist.
    """
    bucket = contract["source"]["bucket"]
    prefix = contract["source"]["prefix"].rstrip("/")
    partition_prefix = f"{prefix}/{year}/{month}/{day}/"
    return read_parquet_prefix(bucket, partition_prefix, latest_only=True)


def read_transformed_partition(contract, year, month, day):
    bucket = contract["target"]["bucket"]
    prefix = contract["target"]["prefix"].rstrip("/")
    partition_prefix = f"{prefix}/{year}/{month}/{day}/"
    return read_parquet_prefix(bucket, partition_prefix)
