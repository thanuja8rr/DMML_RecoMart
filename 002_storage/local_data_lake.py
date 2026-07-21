"""
Local filesystem data lake backing the RecoMart pipeline.

Layout mirrors the S3 bucket structure:
  local_data_lake/recomart-data-lake/<prefix>/...
"""

from __future__ import annotations

import os
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUCKET = "recomart-data-lake"


def get_data_lake_root() -> Path:
    return Path(os.getenv("RECOMART_DATA_LAKE_ROOT", PROJECT_ROOT / "local_data_lake"))


def resolve_path(bucket: str, prefix: str) -> Path:
    prefix = prefix.strip("/").replace("\\", "/")
    return get_data_lake_root() / bucket / prefix


def local_uri(bucket: str, prefix: str) -> str:
    return str(resolve_path(bucket, prefix)).replace("\\", "/")


def read_parquet_prefix(
    bucket: str,
    prefix: str,
    *,
    latest_only: bool = False,
) -> pd.DataFrame:
    """
    Read parquet files under a lake prefix.

    If latest_only=True (useful for immutable raw re-runs on the same day),
    only the most recently modified parquet file is loaded.
    """
    path = resolve_path(bucket, prefix)
    if not path.exists():
        raise ValueError(f"No data found at {path}")

    files = sorted(path.rglob("*.parquet"), key=lambda p: p.stat().st_mtime)
    if not files:
        raise ValueError(f"No Parquet files found at {path}")

    if latest_only:
        files = [files[-1]]

    dfs = [pd.read_parquet(f) for f in files]
    return pd.concat(dfs, ignore_index=True)


def write_parquet(
    df: pd.DataFrame,
    bucket: str,
    prefix: str,
    filename: str | None = None,
) -> Path:
    prefix = prefix.rstrip("/")
    out_dir = resolve_path(bucket, prefix)
    out_dir.mkdir(parents=True, exist_ok=True)

    if filename is None:
        ts = datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"part-{ts}.parquet"

    out_path = out_dir / filename
    df.to_parquet(out_path, engine="pyarrow", index=False)
    print(f"Writing parquet to {out_path}")
    return out_path


def write_file_bytes(content: bytes, bucket: str, key: str) -> Path:
    out_path = resolve_path(bucket, key)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(content)
    return out_path


def write_file_from_path(src: str | Path, bucket: str, key: str) -> Path:
    out_path = resolve_path(bucket, key)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, out_path)
    return out_path
