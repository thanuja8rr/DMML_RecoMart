import pandas as pd

def read_parquet_from_s3_path(s3_path: str) -> pd.DataFrame:
    """
    Reads parquet data from S3 into a pandas DataFrame.
    Assumes IAM role / Lambda permissions for S3 access.
    """
    return pd.read_parquet(s3_path)

def read_parquet_from_s3(bucket: str, prefix: str) -> pd.DataFrame:
    """
    Reads ALL parquet files under an S3 prefix.
    """
    s3_path = f"s3://{bucket}/{prefix}"

    df = pd.read_parquet(
        s3_path,
        engine="pyarrow"
    )

    return df

