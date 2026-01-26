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


def write_parquet_to_s3(df, bucket, target_prefix):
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