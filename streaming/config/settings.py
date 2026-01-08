# Kafka
KAFKA_BOOTSTRAP_SERVERS = "localhost:9092"
KAFKA_TOPIC = "ecommerce_stream"
KAFKA_CONSUMER_GROUP = "recomart-streaming-group"

# Producer
PRODUCER_SLEEP_SECONDS = 0.5

# Consumer
BATCH_SIZE = 50
POLL_TIMEOUT_MS = 1000

# S3
S3_BUCKET = "recomart-data-lake"
S3_RAW_PREFIX = "raw/recomart_streaming/transactions"

# Parquet
PARQUET_COMPRESSION = "snappy"
PARQUET_ROW_GROUP_SIZE = 100000