"""
Local data validation entrypoint (Step 5).

Validates RAW + TRANSFORMED partitions for today's IST date and writes
an HTML (and optional PDF) quality report into the local data lake.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytz

# Allow `python 002_data_validation/run_local.py` from repo root
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from recomart_pkg import attr  # noqa: E402

lambda_handler = attr("002_data_validation.handler", "lambda_handler")
DEFAULT_BUCKET = attr("002_storage.local_data_lake", "DEFAULT_BUCKET")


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
        "output_bucket": DEFAULT_BUCKET,
        "output_prefix": "data-quality",
    }

    print(f"Running data validation for {year}-{month}-{day}")

    response = lambda_handler(event, None)
    print("Validation response:", response)

    if response.get("overall_status") == "FAIL":
        raise RuntimeError("Data validation FAILED")


if __name__ == "__main__":
    main()
