import yaml
import os
from datetime import datetime
import pytz

from data_preparation.src.reader import read_parquet_from_s3
from data_preparation.src.transformer import (
    apply_renaming,
    drop_columns,
    trim_strings,
    handle_nulls,
    cast_schema,
    write_parquet_to_s3,
)


def load_yaml(dataset: str) -> dict:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    yaml_path = os.path.join(base_dir, "rules", f"{dataset}.yaml")
    print(f"Loading rules from {yaml_path}")


    with open(yaml_path, "r") as f:
        return yaml.safe_load(f)


def build_source_prefix(layer, dataset, year, month, day):
    return f"raw/{layer}/{dataset}/{year}/{month}/{day}/"


def build_target_prefix(dataset, year, month, day):
    return f"transformed/{dataset}/{year}/{month}/{day}"

def build_merged_target_prefix(dataset, year, month, day):
    return f"merged/{dataset}/{year}/{month}/{day}"

def get_ist_date_from_system():
    ist = pytz.timezone("Asia/Kolkata")
    now_ist = datetime.now().astimezone(ist)

    return (
        now_ist.strftime("%Y"),
        now_ist.strftime("%m"),
        now_ist.strftime("%d"),
    )



def run_job(bucket, layer, dataset, year, month, day):
    """
    Executes preparation for ONE logical job:
    (layer + dataset + YYYY/MM/DD)
    """

    cfg = load_yaml(dataset)

    source_prefix = build_source_prefix(layer, dataset, year, month, day)
    target_prefix = build_target_prefix(dataset, year, month, day)

    # Read ALL parquet files under the date folder
    df = read_parquet_from_s3(bucket, source_prefix)

    # Apply preparation steps (ORDER MATTERS)
    df = apply_renaming(df, cfg.get("rename_columns", {}))
    df = drop_columns(df, cfg.get("drop_columns", []))
    df = trim_strings(df)
    df = cast_schema(df, cfg.get("schema", {}))
    df = handle_nulls(df, cfg.get("null_handling", {}))


    # Write cleaned data back to S3
    write_parquet_to_s3(df, bucket, target_prefix)

    return {
        "dataset": dataset,
        "date": f"{year}/{month}/{day}",
        "rows_written": len(df)
    }

if __name__ == "__main__":
    year, month, day = get_ist_date_from_system()

    jobs = [
        {
            "layer": "recomart_batch",
            "dataset": "customer_details",
        },
        {
            "layer": "recomart_batch",
            "dataset": "user_interactions",
        },
        {
            "layer": "recomart_streaming",
            "dataset": "transactions",
        },
    ]

    results = []

    for job in jobs:
        result = run_job(
            bucket="recomart-data-lake",
            layer=job["layer"],
            dataset=job["dataset"],
            year=year,
            month=month,
            day=day,
        )
        results.append(result)

    print("\n=== RUN SUMMARY ===")
    for r in results:
        print(r)

