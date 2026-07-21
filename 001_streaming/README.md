# Streaming ingestion (`001_streaming`)

See the root [README.md](../README.md) for full RecoMart pipeline instructions.

Quick start (no Kafka):

```bash
python -m 001_streaming.run_local_streaming
```

Kafka path (optional):

```bash
python -m 001_streaming.src.producer.file_ingestion_runner
python -m 001_streaming.src.consumer.consumer
```
