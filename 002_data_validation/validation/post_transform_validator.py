import pandas as pd


def is_dtype_compatible(series, expected_type):
    """
    Checks logical compatibility between pandas dtype and expected schema type.
    """

    if expected_type == "string":
        return pd.api.types.is_object_dtype(series)

    if expected_type == "int":
        # ints may be float64 due to nulls
        return (
                pd.api.types.is_integer_dtype(series)
                or pd.api.types.is_float_dtype(series)
        )

    if expected_type == "float":
        return pd.api.types.is_float_dtype(series)

    if expected_type == "boolean":
        return (
                pd.api.types.is_bool_dtype(series)
                or pd.api.types.is_object_dtype(series)
        )

    if expected_type == "timestamp":
        return pd.api.types.is_datetime64_any_dtype(series)

    return False


def validate_post_transform(df, contract):
    results = []

    schema = contract.get("schema", {})
    nulls = contract.get("null_handling", {})

    drop_if_null = set(nulls.get("drop_if_null", []))

    # 1. Column existence (ERROR)
    for col in schema:
        results.append({
            "rule": f"{col}.exists",
            "passed": col in df.columns,
            "severity": "ERROR"
        })

    # 2. Datatype compatibility (WARN ONLY)
    for col, expected_type in schema.items():
        if col not in df.columns:
            continue

        compatible = is_dtype_compatible(df[col], expected_type)

        results.append({
            "rule": f"{col}.dtype",
            "passed": compatible,
            "expected": expected_type,
            "actual": str(df[col].dtype),
            "severity": "WARN"   # 👈 IMPORTANT
        })

    # 3. NOT NULL enforcement (ERROR)
    for col in drop_if_null:
        if col in df.columns:
            null_count = int(df[col].isna().sum())
            results.append({
                "rule": f"{col}.not_null",
                "passed": null_count == 0,
                "null_count": null_count,
                "severity": "ERROR"
            })

    return results
