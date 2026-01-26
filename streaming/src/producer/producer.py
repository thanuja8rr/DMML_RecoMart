import json
import pandas as pd
from kafka import KafkaProducer
from pathlib import Path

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
    try:
        producer.flush()
    finally:
        producer.close()

register_shutdown(cleanup)

CHUNK_SIZE = 5000

def run_producer(csv_path: Path):
    """
    Reads CSV in chunks and publishes records to Kafka.
    """

    logger.info(f"Starting Kafka ingestion for file: {csv_path.name}")

    total_sent = 0

    for chunk_df in pd.read_csv(csv_path, chunksize=CHUNK_SIZE):
        records = chunk_df.to_dict(orient="records")

        for record in records:
            record["source_file"] = csv_path.name
            producer.send(KAFKA_TOPIC, record)

        # Correct counting (once per chunk)
        batch_size = len(records)
        total_sent += batch_size

        # Flush per batch (safe & controlled)
        producer.flush()

        logger.info(f"Sent batch of {batch_size} records")

    logger.info(f"Kafka ingestion completed for file: {csv_path.name}")
    logger.info(f"TOTAL SENT: {total_sent}")

    return total_sent
