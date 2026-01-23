import boto3
import pandas as pd
from io import BytesIO

s3 = boto3.client("s3")


def read_raw_partition(contract, year, month, day):
    """
    Reads RAW Parquet data from:
    s3://bucket/source.prefix/yyyy/mm/dd/*.parquet
    """
    bucket = contract["source"]["bucket"]
    prefix = contract["source"]["prefix"].rstrip("/")
    partition_prefix = f"{prefix}/{year}/{month}/{day}/"

    paginator = s3.get_paginator("list_objects_v2")
    pages = paginator.paginate(Bucket=bucket, Prefix=partition_prefix)

    dfs = []

    for page in pages:
        for obj in page.get("Contents", []):
            if obj["Key"].endswith(".parquet"):
                response = s3.get_object(Bucket=bucket, Key=obj["Key"])
                df = pd.read_parquet(BytesIO(response["Body"].read()))
                dfs.append(df)

    if not dfs:
        raise ValueError(
            f"No Parquet files found at s3://{bucket}/{partition_prefix}"
        )

    return pd.concat(dfs, ignore_index=True)

def read_transformed_partition(contract, year, month, day):
    bucket = contract["target"]["bucket"]
    prefix = contract["target"]["prefix"].rstrip("/")
    partition_prefix = f"{prefix}/{year}/{month}/{day}/"

    paginator = s3.get_paginator("list_objects_v2")
    pages = paginator.paginate(Bucket=bucket, Prefix=partition_prefix)

    dfs = []

    for page in pages:
        for obj in page.get("Contents", []):
            if obj["Key"].endswith(".parquet"):
                response = s3.get_object(Bucket=bucket, Key=obj["Key"])
                dfs.append(pd.read_parquet(BytesIO(response["Body"].read())))

    if not dfs:
        raise ValueError(f"No transformed data found at s3://{bucket}/{partition_prefix}")

    return pd.concat(dfs, ignore_index=True)

