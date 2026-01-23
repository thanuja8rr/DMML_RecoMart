def validate_pre_transform(df, contract):
    results = []

    rename_map = contract.get("rename_columns", {})
    nulls = contract.get("null_handling", {})

    # Reverse mapping: final → raw
    reverse_rename = {v: k for k, v in rename_map.items()}

    drop_if_null = nulls.get("drop_if_null", [])
    fill_if_null = nulls.get("fill_if_null", {}).keys()

    # 1. RAW column existence
    for raw_col in rename_map.keys():
        results.append({
            "rule": f"{raw_col}.exists",
            "passed": raw_col in df.columns,
            "severity": "ERROR"
        })

    # 2. NOT NULL checks (mapped back to RAW)
    for final_col in drop_if_null:
        raw_col = reverse_rename.get(final_col, final_col)
        if raw_col in df.columns:
            null_count = int(df[raw_col].isna().sum())
            results.append({
                "rule": f"{raw_col}.not_null",
                "passed": null_count == 0,
                "null_count": null_count,
                "severity": "ERROR"
            })

    # 3. Nullable columns (warn)
    for final_col in fill_if_null:
        raw_col = reverse_rename.get(final_col, final_col)
        if raw_col in df.columns:
            results.append({
                "rule": f"{raw_col}.nullable",
                "passed": True,
                "null_count": int(df[raw_col].isna().sum()),
                "severity": "WARN"
            })

    return results