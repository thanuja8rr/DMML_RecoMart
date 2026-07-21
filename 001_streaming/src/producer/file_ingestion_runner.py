import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from recomart_pkg import attr

run_producer = attr('001_streaming.src.producer.producer', 'run_producer')
get_logger = attr('001_streaming.src.utils.logger', 'get_logger')

logger = get_logger("FileIngestionRunner")

BASE_DATA_PATH = Path("001_streaming/data")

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
