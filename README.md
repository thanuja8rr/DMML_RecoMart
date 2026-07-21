# RecoMart – Pipeline Execution Instructions

This document provides **step-by-step instructions** to set up and execute the RecoMart end-to-end data management pipeline, covering batch ingestion, streaming ingestion, validation, transformation, feature engineering, orchestration, and machine learning.

### Project layout (numbered folders)

| Folder | Role |
|--------|------|
| `001_batch_ingestion/` | Batch CSV → Parquet |
| `001_streaming/` | Streaming / Kafka transactions |
| `002_data_validation/` | Data quality checks + reports |
| `002_storage/` | Local data lake helpers |
| `003_data_preparation/` | Transform, EDA, merge |
| `004_feature_store/` | Feature snapshots |
| `004_prefect/` | Prefect orchestration |
| `005_ml_model/` | ML training scripts |
| `005_mlruns/` | MLflow tracking store |

Storage uses a **local filesystem data lake** under:

```
local_data_lake/recomart-data-lake/
├── raw/
│   ├── recomart_batch/<dataset>/YYYY/MM/DD/
│   └── recomart_streaming/transactions/YYYY/MM/DD/
├── transformed/<dataset>/YYYY/MM/DD/
├── merged/merged_customer_data/YYYY/MM/DD/
└── data-quality/dt=YYYY-MM-DD/
```

Override the root with `RECOMART_DATA_LAKE_ROOT` if needed.

> Python cannot use `from 002_storage import ...` (names cannot start with a digit).
> Cross-package imports go through `recomart_pkg.py`; run modules with `python -m 00X_...`.

---

## 1. Prerequisites

Ensure the following are installed and configured:

- Python **3.10+**
- Apache Kafka (optional – only if using the Kafka producer/consumer path)
- Java 8 or above (required only for Kafka)
- Prefect
- Git
- MLflow

---

## 2. Environment Setup

### 2.1 Create and Activate Virtual Environment

```bash
python -m venv venv
source venv/bin/activate      # Linux / Mac
venv\Scripts\activate         # Windows
```

### 2.2 Install Dependencies

```bash
pip install -r requirements.txt
```

### 2.3 One-shot local run (steps 3–9)

From the repository root:

```bash
python run_pipeline_local.py
```

This runs batch + streaming ingestion, then the Prefect-orchestrated downstream stages.

---

## 3. Batch Ingestion  
*(Customer Details & User Interactions)*

Batch ingestion reads CSVs from `001_batch_ingestion/data/incoming/` and writes Parquet into the **local data lake**.

### Steps

1. Place (or restore) CSV files under:
   ```
   001_batch_ingestion/data/incoming/customer_details/
   001_batch_ingestion/data/incoming/user_interactions/
   ```
   If `incoming/` is empty, the runner copies a sample from `archive/`.

2. Run:
   ```bash
   python -m 001_batch_ingestion.run_local_batch
   ```

3. Verify raw data in the local lake:
   ```
   local_data_lake/recomart-data-lake/raw/recomart_batch/<dataset>/YYYY/MM/DD/
   ```

> Optional: the original file-watcher script `001_batch_ingestion/recomart_batch_s3_ingestion.py` still targets S3 and is not required for the local assignment path.

---

## 4. Streaming Ingestion  
*(Transactions)*

Transactional data can be ingested **without Kafka** (recommended for local) or via Kafka.

### 4.A Local streaming (no Kafka) — recommended

```bash
python -m 001_streaming.run_local_streaming
```

- Reads transaction CSVs from `001_streaming/data/incoming/`
- Generates a sample file if none exist
- Writes Parquet to:
  ```
  local_data_lake/recomart-data-lake/raw/recomart_streaming/transactions/YYYY/MM/DD/
  ```
- Moves files to `001_streaming/data/archive/` on success, or `failed/` on error

### 4.B Kafka path (optional)

#### Start Kafka

```bash
zookeeper-server-start.sh config/zookeeper.properties
kafka-server-start.sh config/server.properties
```

#### Run Kafka Producer

```bash
python -m 001_streaming.src.producer.file_ingestion_runner
```

- Reads transaction CSV files from `001_streaming/data/incoming/`
- Publishes events to Kafka topic `transactions`

#### Run Kafka Consumer

```bash
python -m 001_streaming.src.consumer.consumer
```

- Consumes events from Kafka
- Writes Parquet files to the **local data lake** (same prefix as 4.A)
- Moves source files to `archive/` / `failed/` via the producer runner

---

## 5. Data Validation

Data validation is performed locally using **Pandas**, with results stored as HTML/PDF reports in the local data lake.

> Requires transformed partitions (run Step 6 first, or use Prefect which does prep then validation).

### Run Validation

```bash
python -m 002_data_validation.run_local
```

### Outputs

- Pre-transform and post-transform validation
- HTML Data Quality Report (PDF when `wkhtmltopdf` is available)
- Dataset-level quality scores under:
  ```
  local_data_lake/recomart-data-lake/data-quality/dt=YYYY-MM-DD/
  ```

---

## 6. Data Preparation & Transformation

Transforms validated raw data into cleaned and aggregated datasets.

### Run Processing Pipeline

```bash
python -m 003_data_preparation.src.runner
```

This step:
- Cleans datasets
- Casts schemas and handles nulls
- Writes cleaned Parquet to:
  ```
  local_data_lake/recomart-data-lake/transformed/<dataset>/YYYY/MM/DD/
  ```

Related modules (also used by Prefect):

```bash
python -m 003_data_preparation.src.data_processed   # EDA / feature aggregates
python -m 003_data_preparation.src.data_merged      # merge + feature publish
python -m 003_data_preparation.src.upload_merged    # merged dataset → local lake
```

---

## 7. Feature Engineering & Feature Store

Feature engineering is performed during data merge and published to a custom Feature Store.

### Publish Features

```bash
python -m 004_feature_store.publish_features_runner
```

Or as part of merge:

```bash
python -m 003_data_preparation.src.data_merged
```

### Feature Store Layout

- `004_feature_store/latest/` – most recent feature snapshot used by ML models
- `004_feature_store/archive/vYYYYMMDD/` – date-versioned snapshots for reproducibility

### Read Features (for ML)

```bash
python -m 004_feature_store.read_features
```

---

## 8. Pipeline Orchestration (Prefect)

Prefect orchestrates downstream stages after ingestion (steps 5–9).

### Start Prefect Server (optional UI)

```bash
prefect server start
```

### Run Pipeline

```bash
python 004_prefect/prefect_pipeline.py
```

Or run everything including ingestion:

```bash
python run_pipeline_local.py
```

Via Prefect UI:
- Trigger the flow manually
- Monitor task execution and logs

Flow order:
1. Data preparation  
2. Data validation  
3. Data processing (EDA)  
4. Merge + Feature Store publish  
5. Upload merged dataset to local lake  
6. Product recommendation model  
7. Optimal pricing model  

---

## 9. Machine Learning Execution

### 9.1 Product Recommendation Model

```bash
python -m 005_ml_model.ml_prod_recom
```

- Uses Truncated SVD
- Evaluates using Precision@K and Recall@K
- Logs experiments to MLflow

### 9.2 Optimal Pricing Model

```bash
python -m 005_ml_model.ml_optimal_price
```

- Uses regression-based modeling
- Reads features from the Feature Store
- Evaluates using RMSE, MAE, and R²
- Logs experiments to MLflow

---

## 10. MLflow Tracking

Start MLflow UI (point at the renamed tracking folder):

```bash
mlflow ui --backend-store-uri 005_mlruns
```

Access at:
```
http://localhost:5000
```

Tracking files are stored under `005_mlruns/`.

---

## 11. Outputs Generated

- Raw datasets in the local data lake
- HTML/PDF data quality reports
- Processed, transformed, and merged datasets
- Feature Store snapshots (`004_feature_store/latest/` + `archive/`)
- Trained ML models and evaluation artifacts
- MLflow experiment logs

---

## 12. Notes

- Raw data is immutable and never overwritten (new files per run/timestamp)
- Feature snapshots ensure reproducibility
- Orchestration excludes ingestion by design (`004_prefect/prefect_pipeline.py`); use `run_pipeline_local.py` to include it
- The optimal pricing model consumes features from the Feature Store
- No AWS credentials or S3 bucket are required for the local path
