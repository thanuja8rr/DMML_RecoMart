import pandas as pd
from datetime import datetime
from dateutil import parser


def apply_renaming(df, rename_map):
    return df.rename(columns=rename_map)


def drop_columns(df, cols):
    return df.drop(columns=cols, errors="ignore")


def trim_strings(df):
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].str.strip()
    return df


def handle_nulls(df, null_cfg):
    # Drop rows AFTER schema casting
    for col in null_cfg.get("drop_if_null", []):
        if col in df.columns:
            df = df[df[col].notnull()]

    for col, value in null_cfg.get("fill_if_null", {}).items():
        if col in df.columns:
            df[col] = df[col].fillna(value)

    return df


def cast_schema(df, schema):
    for col, dtype in schema.items():
        if col not in df.columns:
            continue

        if dtype == "int":
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

        elif dtype == "float":
            df[col] = pd.to_numeric(df[col], errors="coerce")

        elif dtype == "string":
            df[col] = df[col].astype("string")

        elif dtype == "boolean":
            df[col] = (
                df[col]
                .astype(str)
                .str.lower()
                .map({"true": True, "false": False, "1": True, "0": False})
            )

        elif dtype == "timestamp":
            df[col] = df[col].apply(_safe_parse_timestamp)

    return df


def _safe_parse_timestamp(value):
    """
    Flexible timestamp parser.
    Preserves valid timestamps, nulls only truly bad values.
    """
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None

    if isinstance(value, pd.Timestamp):
        return value

    val = str(value).strip()
    if val == "" or val.lower() in ("na", "null", "none"):
        return None

    try:
        return parser.parse(val)
    except Exception:
        return None


import shutil

from recomart_pkg import attr

resolve_path = attr('002_storage.local_data_lake', 'resolve_path')
_write_parquet = attr('002_storage.local_data_lake', 'write_parquet')


def write_parquet_to_s3(df, bucket, target_prefix):
    """
    Write a single cleaned partition for the day.

    Clears any prior parts under the same prefix so re-runs do not
    accumulate duplicate rows when readers concat all parquet files.
    """
    target_prefix = target_prefix.rstrip("/")
    out_dir = resolve_path(bucket, target_prefix)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    ts = datetime.now().strftime("%Y%m%d%H%M%S")
    return _write_parquet(df, bucket, target_prefix, filename=f"part-{ts}.parquet")