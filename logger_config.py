import logging
import os

LOG_DIR = "/app/logs"
LOG_FILE = f"{LOG_DIR}/events.log"

os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("app")

class IgnoreHttpRequestFilter(logging.Filter):
    def filter(self, record):
        if "HTTP Request:" in record.getMessage():
            return False
        return True

for handler in logger.handlers:
    handler.addFilter(IgnoreHttpRequestFilter())
