"""
RecoMart end-to-end local pipeline (Steps 3–9).

Uses a local filesystem data lake under:
  local_data_lake/recomart-data-lake/

Ingestion (steps 3–4) runs first; Prefect then orchestrates
preparation → validation → processing → merge/features → ML.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent


def _run(label: str, args: list[str]) -> None:
    print(f"\n{'=' * 60}")
    print(f"STEP: {label}")
    print(f"{'=' * 60}")
    subprocess.run(args, cwd=REPO_ROOT, check=True)


def main() -> None:
    py = sys.executable

    # Step 3 – Batch ingestion (customer_details, user_interactions)
    _run("3. Batch Ingestion", [py, "-m", "001_batch_ingestion.run_local_batch"])

    # Step 4 – Streaming ingestion (transactions) without Kafka
    _run("4. Streaming Ingestion", [py, "-m", "001_streaming.run_local_streaming"])

    # Steps 5–9 via Prefect flow (prep → validate → process → merge → upload → ML)
    _run(
        "5-9. Prefect Orchestrated Pipeline",
        [py, str(REPO_ROOT / "004_prefect" / "prefect_pipeline.py")],
    )

    print("\nPipeline complete.")
    print("Step 10 – start MLflow UI with:")
    print("  mlflow ui --backend-store-uri 005_mlruns")
    print("          then open http://localhost:5000")


if __name__ == "__main__":
    main()
