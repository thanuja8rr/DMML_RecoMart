from prefect import flow, task
import subprocess
import sys


# 1. DATA PREPARATION 
@task(retries=2, retry_delay_seconds=60)
def data_preparation():
    subprocess.run(
        [
            sys.executable,
            "-m",
            "data_preparation.src.runner"
        ],
        check=True,
    )


# 2. DATA VALIDATION
@task
def data_validation():
    subprocess.run(
        [
            sys.executable,
            "-m",
            "data_validation.run_local"
        ],
        check=True,
    )

# 3. DATA PROCESSING
@task
def data_processed():
    subprocess.run(
        [
            sys.executable,
            "-m",
            "data_preparation.src.data_processed"
        ],
        check=True,
    )



# 4. DATA MERGE + FEATURE STORE
@task
def data_merged():
    subprocess.run(
        [
            sys.executable,
            "-m",
            "data_preparation.src.data_merged"
        ],
        check=True,
    )



# 5. UPLOAD MERGED DATA
@task
def upload_merged():
    subprocess.run(
        [
            sys.executable,
            "-m",
            "data_preparation.src.upload_merged"
        ],
        check=True,
    )



# 6. ML - PRODUCT RECOMMENDATION
@task
def ml_prod_recom():
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ML_MODEL.ml_prod_recom"
        ],
        check=True,
    )



# 7. ML - OPTIMAL PRICE
@task
def ml_optimal_price():
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ML_MODEL.ml_optimal_price"
        ],
        check=True,
    )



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
