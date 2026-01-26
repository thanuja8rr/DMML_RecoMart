from datetime import datetime
import pytz
from .handler import lambda_handler


def main():
    ist = pytz.timezone("Asia/Kolkata")
    now = datetime.now(ist)

    year = now.strftime("%Y")
    month = now.strftime("%m")
    day = now.strftime("%d")

    event = {
        "year": year,
        "month": month,
        "day": day,
        "output_bucket": "recomart-data-lake",
        "output_prefix": "data-quality"
    }

    print(f"Running data validation for {year}-{month}-{day}")

    response = lambda_handler(event, None)
    print("Validation response:", response)

    # Fail the pipeline if validation failed
    if response.get("overall_status") == "FAIL":
        raise RuntimeError("Data validation FAILED")

if __name__ == "__main__":
    main()
