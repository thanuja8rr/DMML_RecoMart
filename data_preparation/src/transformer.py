import pandas as pd
from datetime import datetime

def apply_renaming(df, rename_map):
    return df.rename(columns=rename_map)


def drop_columns(df, cols):
    return df.drop(columns=cols, errors="ignore")


def trim_strings(df):
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].str.strip()
    return df


def handle_nulls(df, null_cfg):
    for col in null_cfg.get("drop_if_null", []):
        df = df[df[col].notnull()]

    for col, value in null_cfg.get("fill_if_null", {}).items():
        df[col] = df[col].fillna(value)

    return df


def cast_schema(df, schema):
    for col, dtype in schema.items():
        if dtype == "int":
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

        elif dtype == "float":
            df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)

        elif dtype == "string":
            df[col] = df[col].astype("string")

        elif dtype == "boolean":
            df[col] = df[col].astype(str).str.lower().map(
                {"true": True, "false": False, "1": True, "0": False}
            )

        elif dtype == "timestamp":
            df[col] = pd.to_datetime(df[col], errors="coerce")

    return df

def write_parquet_to_s3_path(df: pd.DataFrame, s3_path: str) -> None:
    """
    Writes a pandas DataFrame to S3 in parquet format.
    """
    df.to_parquet(s3_path, index=False)

def write_parquet_to_s3(df, bucket, target_prefix):
    """
    Writes a parquet FILE to S3 under the given prefix.
    """

    # Normalize prefix (remove trailing slash if any)
    target_prefix = target_prefix.rstrip("/")

    ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")

    s3_path = (
        f"s3://{bucket}/"
        f"{target_prefix}/"
        f"part-{ts}.parquet"
    )

    print(f"Writing parquet to {s3_path}")

    df.to_parquet(
        s3_path,
        engine="pyarrow",
        index=False
    )

