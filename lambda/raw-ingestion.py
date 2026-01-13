import boto3
from datetime import datetime
from zoneinfo import ZoneInfo
import time

# IAM role attached to your Redshift Serverless workgroup
REDSHIFT_IAM_ROLE_ARN = "arn:aws:iam::674624359132:role/service-role/AmazonRedshift-CommandsAccessRole-20260112T225750"

# Base paths for tables (without date)
TABLE_S3_MAPPING = {
    "staging.customer_transactions": "s3://recomart-data-lake/raw/recomart_streaming/transactions/",
    "staging.customer_details": "s3://recomart-data-lake/raw/recomart_batch/customer_details/",
    "staging.user_interactions": "s3://recomart-data-lake/raw/recomart_batch/user_interactions/"
}

def lambda_handler(event, context):
    client = boto3.client("redshift-data", region_name="ap-south-1")
    results = []

    # ✅ IST date instead of UTC
    today = datetime.now(ZoneInfo("Asia/Kolkata"))
    yyyy = today.year
    mm = f"{today.month:02d}"
    dd = f"{today.day:02d}"

    for table, base_path in TABLE_S3_MAPPING.items():
        # Append date partition to S3 path
        s3_path = f"{base_path}{yyyy}/{mm}/{dd}/"

        # Build COPY SQL
        sql = f"""
        COPY {table}
        FROM '{s3_path}'
        IAM_ROLE '{REDSHIFT_IAM_ROLE_ARN}'
        FORMAT AS PARQUET;
        """

        try:
            response = client.execute_statement(
                WorkgroupName="default-workgroup",
                Database="recomart",
                Sql=sql
            )
            statement_id = response["Id"]

            # Poll until finished
            while True:
                desc = client.describe_statement(Id=statement_id)
                status = desc["Status"]
                if status in ["FINISHED", "FAILED", "ABORTED"]:
                    break
                time.sleep(2)

            if status == "FINISHED":
                results.append({
                    "table": table,
                    "statement_id": statement_id,
                    "status": status,
                    "message": f"COPY completed successfully from {s3_path}"
                })
            else:
                results.append({
                    "table": table,
                    "statement_id": statement_id,
                    "status": status,
                    "error": desc.get("Error", "Unknown error")
                })

        except Exception as e:
            results.append({
                "table": table,
                "status": "FAILED",
                "error": str(e)
            })

    return {
        "date": f"{yyyy}-{mm}-{dd}",
        "timezone": "Asia/Kolkata",
        "results": results
    }
