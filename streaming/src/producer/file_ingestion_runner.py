import shutil
from pathlib import Path

from streaming.src.producer.producer import run_producer
from streaming.src.utils.logger import get_logger

logger = get_logger("FileIngestionRunner")

BASE_DATA_PATH = Path("streaming/data")

INCOMING = BASE_DATA_PATH / "incoming"
PROCESSING = BASE_DATA_PATH / "processing"
ARCHIVE = BASE_DATA_PATH / "archive"
FAILED = BASE_DATA_PATH / "failed"

# Ensure folders exist
for folder in [INCOMING, PROCESSING, ARCHIVE, FAILED]:
    folder.mkdir(parents=True, exist_ok=True)


def process_files():
    logger.info("Scanning incoming folder for files")

    for file in INCOMING.glob("*.csv"):
        processing_file = PROCESSING / file.name

        try:
            logger.info(f"Processing file: {file.name}")

            # Move to processing
            shutil.move(file, processing_file)

            # Produce to Kafka
            run_producer(processing_file)

            # Move to archive after success
            shutil.move(processing_file, ARCHIVE / file.name)
            logger.info(f"Archived file: {file.name}")

        except Exception as e:
            logger.exception(f"Failed ingestion for {file.name}")

            if processing_file.exists():
                shutil.move(processing_file, FAILED / file.name)


if __name__ == "__main__":
    process_files()
