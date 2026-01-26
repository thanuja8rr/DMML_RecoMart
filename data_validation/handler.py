import yaml
import boto3
from pathlib import Path

from .validation.s3_reader import (
    read_raw_partition,
    read_transformed_partition
)
from .validation.pre_transform_validator import validate_pre_transform
from .validation.post_transform_validator import validate_post_transform
from .validation.profiler import profile_raw, profile_dataframe
from .validation.charts import null_chart
from .validation.quality_score import compute_quality_score
from .validation.html_report import generate_html_report, generate_pdf_report



def load_yaml(path):
    with open(path, "r") as f:
        return yaml.safe_load(f)


def lambda_handler(event, context):
    """
    Entry point for both local execution and AWS Lambda.

    Performs:
    - Pre-transform validation on RAW data
    - Post-transform validation on TRANSFORMED data
    - Profiling for both stages
    - Single consolidated HTML report generation
    """

    year = event["year"]
    month = event["month"]
    day = event["day"]

    output_bucket = event["output_bucket"]
    output_prefix = event["output_prefix"].rstrip("/")

    # Load dataset contracts
    from pathlib import Path

    BASE_DIR = Path(__file__).parent

    datasets_cfg = load_yaml(
        BASE_DIR / "config" / "datasets.yaml"
    )["datasets"]


    reports = []

    for dataset_name, contract in datasets_cfg.items():
        # ---------------------------
        # PRE-TRANSFORM (RAW)
        # ---------------------------
        raw_df = read_raw_partition(contract, year, month, day)
        raw_profile = profile_raw(raw_df)
        pre_validations = validate_pre_transform(raw_df, contract)

        # ---------------------------
        # POST-TRANSFORM (TRANSFORMED)
        # ---------------------------
        transformed_df = read_transformed_partition(contract, year, month, day)
        transformed_profile = profile_dataframe(transformed_df)
        post_validations = validate_post_transform(transformed_df, contract)

        # ---------------------------
        # Combine validations
        # ---------------------------
        all_validations = pre_validations + post_validations

        # Overall status: FAIL only if ERROR-level rule fails
        has_error_failure = any(
            (not v["passed"]) and v["severity"] == "ERROR"
            for v in all_validations
        )

        status = "FAIL" if has_error_failure else "PASS"

        # Quality score is informational
        quality_score = compute_quality_score(all_validations)

        reports.append({
            "dataset": dataset_name,
            "date": f"{year}-{month}-{day}",

            "raw": {
                "profile": raw_profile,
                "validations": pre_validations,
                "null_chart": null_chart(raw_profile)
            },

            "transformed": {
                "profile": transformed_profile,
                "validations": post_validations,
                "null_chart": null_chart(transformed_profile)
            },

            "quality_score": quality_score,
            "status": status
        })

    # ---------------------------
    # Generate HTML report
    # ---------------------------
    output_file = "/tmp/data_validation_report.html"
    pdf_file = "/tmp/data_validation_report.pdf"

    generate_html_report(reports, output_file)
    try:
        generate_pdf_report(output_file, pdf_file)
    except Exception as e:
        print(f"PDF generation skipped: {e}")



    # Upload to S3
    s3 = boto3.client("s3")
    output_key = (
        f"{output_prefix}/dt={year}-{month}-{day}/data_validation_report.html"
    )

    with open(output_file, "rb") as f:
        s3.put_object(
            Bucket=output_bucket,
            Key=output_key,
            Body=f,
            ContentType="text/html"
        )

    return {
        "statusCode": 200,
        "datasets_processed": len(reports),
        "overall_status": (
            "FAIL"
            if any(r["status"] == "FAIL" for r in reports)
            else "PASS"
        ),
        "report_s3_path": f"s3://{output_bucket}/{output_key}"
    }
