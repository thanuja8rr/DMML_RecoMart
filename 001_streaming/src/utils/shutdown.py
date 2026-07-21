import signal
import sys

def register_shutdown(cleanup_fn):
    def handler(sig, frame):
        cleanup_fn()
        sys.exit(0)

    signal.signal(signal.SIGINT, handler)
    signal.signal(signal.SIGTERM, handler)
