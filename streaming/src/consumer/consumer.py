import json
import os
import tempfile
from datetime import datetime

import boto3
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from kafka import KafkaConsumer

from streaming.config.settings import (
    KAFKA_BOOTSTRAP_SERVERS,
    KAFKA_TOPIC,
    KAFKA_CONSUMER_GROUP,
    BATCH_SIZE,
    POLL_TIMEOUT_MS,
    S3_BUCKET,
    S3_RAW_PREFIX,
    PARQUET_COMPRESSION
)
from streaming.src.utils.logger import get_logger
from streaming.src.utils.shutdown import register_shutdown

logger = get_logger("KafkaParquetConsumer")

s3 = boto3.client("s3")

consumer = KafkaConsumer(
    KAFKA_TOPIC,
    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
    group_id=KAFKA_CONSUMER_GROUP,
    enable_auto_commit=False,        # manual control
    auto_offset_reset="earliest",    # OK for first assignment run
    max_poll_records=BATCH_SIZE,
    value_deserializer=lambda m: json.loads(m.decode("utf-8"))
)

def cleanup():
    logger.info("Closing Kafka consumer")
    consumer.close()

register_shutdown(cleanup)

def write_parquet_to_s3(records):
    if not records:
        return

    ingest_time = datetime.utcnow().isoformat()
    for record in records:
        record["ingest_time"] = ingest_time

    df = pd.DataFrame(records)

    if df.empty:
        logger.warning("Empty batch received, skipping write")
        return

    with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        table = pa.Table.from_pandas(df, preserve_index=False)

        pq.write_table(
            table,
            tmp_path,
            compression=PARQUET_COMPRESSION
        )

        date_partition = datetime.utcnow().strftime("%Y-%m-%d")
        file_ts = int(datetime.utcnow().timestamp())

        s3_key = (
            f"{S3_RAW_PREFIX}/"
            f"date={date_partition}/"
            f"transactions_{file_ts}.parquet"
        )

        s3.upload_file(tmp_path, S3_BUCKET, s3_key)

        logger.info(
            f"Wrote {len(df)} records to s3://{S3_BUCKET}/{s3_key}"
        )

    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

logger.info("Kafka → Parquet → S3 consumer started")

while True:
    messages = consumer.poll(timeout_ms=POLL_TIMEOUT_MS)

    for _, batch in messages.items():
        records = [msg.value for msg in batch]

        if not records:
            continue

        try:
            write_parquet_to_s3(records)
            consumer.commit()   #  commit AFTER successful write
            logger.info("Offsets committed")
        except Exception:
            logger.exception(
                "Parquet write failed. Offsets NOT committed."
            )
