# Kafka
KAFKA_BOOTSTRAP_SERVERS = ["localhost:9092"]
KAFKA_TOPIC = "transactions"
KAFKA_CONSUMER_GROUP = "recomart-transactions-consumer-group-new-20260126-1"

# Producer
PRODUCER_SLEEP_SECONDS = 0.5

# Consumer
BATCH_SIZE = 5000
POLL_TIMEOUT_MS = 1000

# Local data lake (bucket name + prefix layout kept for compatibility)
S3_BUCKET = "recomart-data-lake"
S3_RAW_PREFIX = "raw/recomart_streaming/transactions"

# Parquet
PARQUET_COMPRESSION = "snappy"
PARQUET_ROW_GROUP_SIZE = 100000