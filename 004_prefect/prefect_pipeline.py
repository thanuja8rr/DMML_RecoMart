from pathlib import Path
import subprocess
import sys

from prefect import flow, task

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run_module(module: str) -> None:
    subprocess.run(
        [sys.executable, "-m", module],
        cwd=REPO_ROOT,
        check=True,
    )


# 1. DATA PREPARATION
@task(retries=2, retry_delay_seconds=60)
def data_preparation():
    _run_module("003_data_preparation.src.runner")


# 2. DATA VALIDATION
@task
def data_validation():
    _run_module("002_data_validation.run_local")


# 3. DATA PROCESSING
@task
def data_processed():
    _run_module("003_data_preparation.src.data_processed")


# 4. DATA MERGE + FEATURE STORE
@task
def data_merged():
    _run_module("003_data_preparation.src.data_merged")


# 5. UPLOAD MERGED DATA
@task
def upload_merged():
    _run_module("003_data_preparation.src.upload_merged")


# 6. ML - PRODUCT RECOMMENDATION
@task
def ml_prod_recom():
    _run_module("005_ml_model.ml_prod_recom")


# 7. ML - OPTIMAL PRICE
@task
def ml_optimal_price():
    _run_module("005_ml_model.ml_optimal_price")


# FLOW
@flow(name="recomart_full_pipeline")
def recomart_pipeline():
    data_preparation()
    data_validation()
    data_processed()
    data_merged()
    upload_merged()
    ml_prod_recom()
    ml_optimal_price()


if __name__ == "__main__":
    recomart_pipeline()
