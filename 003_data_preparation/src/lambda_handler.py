from .runner import run_job


def lambda_handler(event, context):
    """
    Invoked by Step Functions.
    Processes one or more preparation jobs.
    """

    bucket = event["bucket"]
    jobs = event["jobs"]

    results = []

    for job in jobs:
        result = run_job(
            bucket=bucket,
            layer=job["layer"],
            dataset=job["dataset"],
            year=job["year"],
            month=job["month"],
            day=job["day"],
        )
        results.append(result)

    return {
        "statusCode": 200,
        "results": results,
    }
