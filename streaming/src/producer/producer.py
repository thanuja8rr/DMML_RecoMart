import json
import pandas as pd
from kafka import KafkaProducer

from streaming.config.settings import (
    KAFKA_BOOTSTRAP_SERVERS,
    KAFKA_TOPIC
)
from streaming.src.utils.logger import get_logger
from streaming.src.utils.shutdown import register_shutdown

logger = get_logger("KafkaProducer")

producer = KafkaProducer(
    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
    acks="all",
    retries=5,
    linger_ms=20,
    value_serializer=lambda v: json.dumps(v).encode("utf-8")
)

def cleanup():
    logger.info("Shutting down Kafka producer")
    producer.flush()
    producer.close()

register_shutdown(cleanup)

CSV_PATH = "streaming/data/Ecommerce_Customer_Data_Custom_Ratios_Synced.csv"
CHUNK_SIZE = 5000   # ✅ assignment-friendly micro-batch size

logger.info("Starting batch ingestion to Kafka")

# Read CSV in chunks
for chunk_df in pd.read_csv(CSV_PATH, chunksize=CHUNK_SIZE):
    records = chunk_df.to_dict(orient="records")
    logger.info(f"Columns detected: {list(chunk_df.columns)}")


    for record in records:
        # Optional metadata (good for assignments)
        record["source_file"] = "Ecommerce_Customer_Data_Custom_Ratios_Synced.csv"

        producer.send(KAFKA_TOPIC, record)

    producer.flush()
    logger.info(f"Sent batch of {len(records)} records to Kafka")

logger.info("CSV ingestion completed successfully")
