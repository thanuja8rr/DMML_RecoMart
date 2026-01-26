# RecoMart – Pipeline Execution Instructions

This document provides **step-by-step instructions** to set up and execute the RecoMart end-to-end data management pipeline, covering batch ingestion, streaming ingestion, validation, transformation, feature engineering, orchestration, and machine learning.

---

## 1. Prerequisites

Ensure the following are installed and configured:

- Python **3.10+**
- Apache Kafka (local setup)
- Java 8 or above (required for Kafka)
- AWS CLI (configured with access to S3)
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

---

## 3. Batch Ingestion  
*(Customer Details & User Interactions)*

Batch ingestion is implemented using **AWS Lambda–compatible Python code** and stores raw data in Amazon S3.

### Steps

1. Open the batch ingestion notebook:
   ```bash
   batch_ingestion/recomart_batch_s3_ingestion.ipynb
   ```

2. Configure:
   - S3 bucket name
   - AWS credentials
   - Input dataset paths

3. Execute all cells to ingest:
   - `customer_details`
   - `user_interactions`

4. Verify raw data in S3:
   ```
   s3://<bucket>/raw/<dataset>/YYYY/MM/DD/
   ```

---

## 4. Streaming Ingestion  
*(Transactions via Kafka)*

Transactional data is ingested using a **local Apache Kafka setup** and written to S3.

### 4.1 Start Kafka

```bash
zookeeper-server-start.sh config/zookeeper.properties
kafka-server-start.sh config/server.properties
```

### 4.2 Run Kafka Producer

```bash
python streaming/producer/producer.py
```

- Reads transaction CSV files from `incoming/`
- Publishes events to Kafka topic

### 4.3 Run Kafka Consumer

```bash
python streaming/consumer/consumer.py
```

- Consumes events from Kafka
- Writes Parquet files to S3
- Moves files to:
  - `archive/` on success
  - `failed/` on failure

---

## 5. Data Validation

Data validation is performed locally using **Pandas**, with results stored as **PDF reports**.

### Run Validation

```bash
python data_validation/run_local.py
```

### Outputs

- Pre-transform and post-transform validation
- PDF Data Quality Report
- Dataset-level quality scores

---

## 6. Data Preparation & Transformation

Transforms validated raw data into cleaned and aggregated datasets.

### Run Processing Pipeline

```bash
python data_preparation/src/runner.py
```

This step:
- Cleans datasets
- Aggregates transactional data
- Merges all datasets into a customer-centric dataset
- Uploads processed outputs to S3

---

## 7. Feature Engineering & Feature Store

Feature engineering is performed during data preparation and published to a custom Feature Store.

### Publish Features

```bash
python feature_store/publish_features.py
```

### Feature Store Layout

- `latest/` – most recent feature snapshot used by ML models
- `archive/` – date-versioned feature snapshots for reproducibility

### Read Features (for ML)

```bash
python feature_store/read_features.py
```

---

## 8. Pipeline Orchestration (Prefect)

Prefect orchestrates downstream stages after ingestion.

### Start Prefect Server

```bash
prefect server start
```

### Run Pipeline

```bash
python prefect_pipeline.py
```

Or via Prefect UI:
- Trigger the flow manually
- Monitor task execution and logs

---

## 9. Machine Learning Execution

### 9.1 Product Recommendation Model

```bash
python ML_MODEL/ml_prod_recom.py
```

- Uses Truncated SVD
- Evaluates using Precision@K and Recall@K
- Logs experiments to MLflow

### 9.2 Optimal Pricing Model

```bash
python ML_MODEL/ml_optimal_price.py
```

- Uses regression-based modeling
- Evaluates using RMSE, MAE, and R²
- Logs experiments to MLflow

---

## 10. MLflow Tracking

Start MLflow UI:

```bash
mlflow ui
```

Access at:
```
http://localhost:5000
```

---

## 11. Outputs Generated

- Raw datasets stored in S3
- PDF data quality reports
- Processed and merged datasets
- Feature Store snapshots
- Trained ML models and evaluation artifacts
- MLflow experiment logs

---

## 12. Notes

- Raw data is immutable and never overwritten
- Feature snapshots ensure reproducibility
- Orchestration excludes ingestion by design
- ML models consume features only from the Feature Store

---
