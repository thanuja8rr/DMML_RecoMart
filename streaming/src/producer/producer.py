import json
import time
import pandas as pd
from kafka import KafkaProducer

from config.settings import (
    KAFKA_BOOTSTRAP_SERVERS,
    KAFKA_TOPIC,
    PRODUCER_SLEEP_SECONDS
)
from src.utils.logger import get_logger
from src.utils.shutdown import register_shutdown

logger = get_logger("KafkaProducer")

producer = KafkaProducer(
    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
    acks="all",
    retries=5,
    linger_ms=10,
    value_serializer=lambda v: json.dumps(v).encode("utf-8")
)

def cleanup():
    logger.info("Shutting down Kafka producer")
    producer.flush()
    producer.close()

register_shutdown(cleanup)

# Load historical transaction dataset
df = pd.read_csv("data/Ecommerce_Customer_Data_Custom_Ratios_Synced.csv")

logger.info("Starting Kafka replay of customer transactions")

for _, row in df.iterrows():
    event = row.to_dict()

    # Use business timestamp as event_time
    event["event_time"] = event.get("Purchase Date") or event.get("purchase_date")

    try:
        producer.send(KAFKA_TOPIC, event)
        logger.info("Transaction event sent to Kafka")
    except Exception:
        logger.exception("Failed to send event to Kafka")

    # Simulate streaming
    time.sleep(PRODUCER_SLEEP_SECONDS)
