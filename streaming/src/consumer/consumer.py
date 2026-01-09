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

# 🔴 IMPORTANT: new group id for full replay
CONSUMER_GROUP_ID = "recomart-consumer-full-replay-new"

consumer = KafkaConsumer(
    KAFKA_TOPIC,
    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
    group_id=CONSUMER_GROUP_ID,
    enable_auto_commit=False,
    auto_offset_reset="earliest",
    max_poll_records=BATCH_SIZE,        # ✅ 5000 is fine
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
        logger.warning("Empty dataframe, skipping write")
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

        now = datetime.utcnow()
        yyyy, mm, dd = now.strftime("%Y"), now.strftime("%m"), now.strftime("%d")
        ts = int(now.timestamp())

        s3_key = (
            f"{S3_RAW_PREFIX}/"
            f"{yyyy}/{mm}/{dd}/"
            f"transactions_{ts}.parquet"
        )

        s3.upload_file(tmp_path, S3_BUCKET, s3_key)

        logger.info(
            f"Wrote {len(df)} records → s3://{S3_BUCKET}/{s3_key}"
        )

    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


logger.info("Kafka → Parquet → S3 consumer started")

total_consumed = 0
empty_polls = 0
MAX_EMPTY_POLLS = 5   # 🔴 drain logic

while True:
    messages = consumer.poll(timeout_ms=POLL_TIMEOUT_MS)

    if not messages:
        empty_polls += 1
        logger.info(f"No messages (empty poll {empty_polls})")

        if empty_polls >= MAX_EMPTY_POLLS:
            logger.info("No more data in topic. Exiting consumer.")
            break

        continue

    empty_polls = 0

    for _, batch in messages.items():
        records = [msg.value for msg in batch]

        if not records:
            continue

        try:
            write_parquet_to_s3(records)
            consumer.commit()

            total_consumed += len(records)
            logger.info(
                f"Committed {len(records)} records | "
                f"Total consumed so far: {total_consumed}"
            )

        except Exception:
            logger.exception("Write failed. Offsets NOT committed.")

logger.info(f"FINAL CONSUMED COUNT = {total_consumed}")
