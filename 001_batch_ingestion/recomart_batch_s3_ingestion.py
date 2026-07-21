from pathlib import Path
import boto3
import os
import datetime
import time
import logging
import watchtower
import pandas as pd
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ---------------- CONFIG ----------------
BUCKET_NAME = os.getenv("RECOMART_BUCKET", "recomart-data-lake")

BASE_DATA_PATH = Path("001_batch_ingestion/data")

WATCH_ROOT = BASE_DATA_PATH / "incoming"
ARCHIVE_ROOT = BASE_DATA_PATH / "archive"

LOG_GROUP = os.getenv("LOG_GROUP", "recomart-s3-ingestion")
LOG_STREAM = os.getenv("LOG_STREAM", "local-windows")

TABLES = {"user_interactions", "customer_details"}
EOJ_EXTENSION = ".eoj"
# --------------------------------------

# ---------- AWS CLIENT ----------
s3 = boto3.client("s3")

# ---------- LOGGER SETUP ----------
logger = logging.getLogger("recomart_ingestion")
logger.setLevel(logging.INFO)

formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(message)s"
)

# Console logger (local safety)
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

# CloudWatch logger (prod)
try:
    cw_handler = watchtower.CloudWatchLogHandler(
        log_group=LOG_GROUP,
        stream_name=LOG_STREAM
    )
    cw_handler.setFormatter(formatter)
    logger.addHandler(cw_handler)
except Exception as e:
    logger.warning("CloudWatch logging disabled", exc_info=True)

logger.info("🚀 Recomart S3 ingestion service started")

# ---------- STATE ----------
processed_files = set()

# ---------- CORE FUNCTIONS ----------
def wait_for_file(file_path, timeout=30):
    """Wait until the file is fully written and accessible."""
    start = time.time()
    while True:
        try:
            with open(file_path, "rb"):
                return True
        except (PermissionError, IOError):
            if time.time() - start > timeout:
                return False
            time.sleep(0.5)


def upload_file(file_path):
    if file_path in processed_files:
        return

    processed_files.add(file_path)

    filename = os.path.basename(file_path)

    # Ignore temp / partial files
    if filename.startswith("~") or filename.endswith(".tmp"):
        return

    # EOJ signal file handling
    if filename.endswith(EOJ_EXTENSION):
        logger.info(f"✅ EOJ signal received: {filename}")
        return

    table_name = os.path.basename(os.path.dirname(file_path))
    name, _ = os.path.splitext(filename)

    if table_name not in TABLES:
        logger.warning(f"Unknown table folder: {file_path}")
        return

    now = datetime.datetime.now()
    timestamp = now.strftime("%H-%M-%S")

    # ---------- CSV → PARQUET ----------
    try:
        df = pd.read_csv(file_path, low_memory=False)
        parquet_file = f"{name}_{timestamp}.parquet"
        parquet_path = os.path.join(os.path.dirname(file_path), parquet_file)

        df.to_parquet(parquet_path, engine="pyarrow", index=False)
        logger.info(f"✅ Converted CSV to Parquet: {parquet_path}")
    except Exception as e:
        logger.error(f"❌ CSV to Parquet failed: {file_path}", exc_info=True)
        return

    # ---------- S3 KEY ----------
    s3_key = (
        f"raw/recomart_batch/"
        f"{table_name}/"
        f"{now.year}/"
        f"{now.month:02d}/"
        f"{now.day:02d}/"
        f"{parquet_file}"
    )

    # ---------- ARCHIVE PATHS ----------
    archive_dir = ARCHIVE_ROOT / table_name
    archive_dir.mkdir(parents=True, exist_ok=True)

    archive_csv = archive_dir / filename
    archive_parquet = archive_dir / parquet_file

    # ---------- UPLOAD & ARCHIVE ----------
    try:
        logger.info(f"⬆ Uploading to S3: {s3_key}")
        s3.upload_file(parquet_path, BUCKET_NAME, s3_key)
        logger.info(f"🌐 Uploaded: s3://{BUCKET_NAME}/{s3_key}")

        if archive_csv.exists():
            archive_csv.unlink()
        os.rename(file_path, archive_csv)

        if archive_parquet.exists():
            archive_parquet.unlink()
        os.rename(parquet_path, archive_parquet)

        logger.info(f"📁 Archived CSV & Parquet for {filename}")

    except Exception as e:
        logger.error(f"❌ Upload/archive failed: {filename}", exc_info=True)


# ---------- FILE WATCHER ----------
class CSVHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return

        src_path = event.src_path
        if isinstance(src_path, bytes):
            src_path = src_path.decode("utf-8", errors="replace")
        else:
            src_path = str(src_path)

        normalized_path = src_path.lower()
        if normalized_path.endswith((".csv", EOJ_EXTENSION)):
            if wait_for_file(src_path):
                upload_file(src_path)
            else:
                logger.error(f"❌ File not ready: {src_path}")


# ---------- MAIN ----------
def main():
    observer = Observer()
    observer.schedule(CSVHandler(), str(WATCH_ROOT), recursive=True)
    observer.start()

    print("📂 Watching folders for new files...")
    for t in TABLES:
        print(f"   {WATCH_ROOT}\\{t}")
    print("⏹ Stop with Ctrl+C")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        logger.info("🛑 Recomart ingestion service stopped")

    observer.join()


if __name__ == "__main__":
    main()
