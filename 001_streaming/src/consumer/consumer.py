"""
Kafka consumer that writes transaction batches to the local data lake.

Uses the same partition layout as the S3 design:
  raw/recomart_streaming/transactions/YYYY/MM/DD/transactions_<ts>.parquet
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytz
from kafka import KafkaConsumer

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from recomart_pkg import attr, load

_ldl = load('002_storage.local_data_lake')
DEFAULT_BUCKET = _ldl.DEFAULT_BUCKET
write_parquet = _ldl.write_parquet
_settings = load('001_streaming.config.settings')
KAFKA_BOOTSTRAP_SERVERS = _settings.KAFKA_BOOTSTRAP_SERVERS
KAFKA_TOPIC = _settings.KAFKA_TOPIC
BATCH_SIZE = _settings.BATCH_SIZE
POLL_TIMEOUT_MS = _settings.POLL_TIMEOUT_MS
S3_BUCKET = _settings.S3_BUCKET
S3_RAW_PREFIX = _settings.S3_RAW_PREFIX
PARQUET_COMPRESSION = _settings.PARQUET_COMPRESSION
get_logger = attr('001_streaming.src.utils.logger', 'get_logger')
register_shutdown = attr('001_streaming.src.utils.shutdown', 'register_shutdown')

logger = get_logger("KafkaParquetConsumer")

CONSUMER_GROUP_ID = "recomart-transactions-consumer-group-local"
BUCKET = S3_BUCKET or DEFAULT_BUCKET
RAW_PREFIX = S3_RAW_PREFIX

consumer = KafkaConsumer(
    KAFKA_TOPIC,
    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
    group_id=CONSUMER_GROUP_ID,
    enable_auto_commit=False,
    auto_offset_reset="latest",
    max_poll_records=BATCH_SIZE,
    value_deserializer=lambda m: json.loads(m.decode("utf-8")),
)


def cleanup():
    logger.info("Closing Kafka consumer")
    consumer.close()


register_shutdown(cleanup)


def write_parquet_to_lake(records):
    if not records:
        return

    ist = pytz.timezone("Asia/Kolkata")
    now = datetime.now(ist)
    ingest_time = now.isoformat()
    for record in records:
        record["ingest_time"] = ingest_time

    df = pd.DataFrame(records)
    if df.empty:
        logger.warning("Empty dataframe, skipping write")
        return

    yyyy, mm, dd = now.strftime("%Y"), now.strftime("%m"), now.strftime("%d")
    ts = int(now.timestamp())
    prefix = f"{RAW_PREFIX}/{yyyy}/{mm}/{dd}"
    out = write_parquet(
        df,
        BUCKET,
        prefix,
        filename=f"transactions_{ts}.parquet",
    )
    logger.info(f"Wrote {len(df)} records (compression={PARQUET_COMPRESSION}): {out}")


logger.info("Kafka -> Parquet -> local data lake consumer started")

total_consumed = 0
empty_polls = 0
MAX_EMPTY_POLLS = 5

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
            write_parquet_to_lake(records)
            consumer.commit()
            total_consumed += len(records)
            logger.info(
                f"Committed {len(records)} records | "
                f"Total consumed so far: {total_consumed}"
            )
        except Exception:
            logger.exception("Write failed. Offsets NOT committed.")

logger.info(f"FINAL CONSUMED COUNT = {total_consumed}")
