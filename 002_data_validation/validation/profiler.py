import pandas as pd

def profile_raw(df):
    return {
        "row_count": len(df),
        "column_count": len(df.columns),
        "nulls": {
            col: int(df[col].isna().sum())
            for col in df.columns
        }
    }

def profile_dataframe(df: pd.DataFrame) -> dict:
    profile = {
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns": {}
    }

    for col in df.columns:
        stats = {
            "dtype": str(df[col].dtype),
            "null_count": int(df[col].isna().sum()),
            "null_pct": float(df[col].isna().mean() * 100),
            "unique_count": int(df[col].nunique())
        }

        if pd.api.types.is_numeric_dtype(df[col]):
            stats.update({
                "min": float(df[col].min()),
                "max": float(df[col].max()),
                "mean": float(df[col].mean())
            })

        profile["columns"][col] = stats

    return profile
