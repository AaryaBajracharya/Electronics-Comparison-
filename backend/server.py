
from __future__ import annotations

import logging
import os

import uvicorn

from backend.src.app import app 

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# --- config (env-driven, with sane local defaults) --------------------------
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
RELOAD = os.getenv("ENV", "development") == "development"
LOG_LEVEL = os.getenv("LOG_LEVEL", "info")

if __name__ == "__main__":
    logger.info("starting server on %s:%s (reload=%s)", HOST, PORT, RELOAD)
    uvicorn.run(
        "app:app",
        host=HOST,
        port=PORT,
        reload=RELOAD,
        log_level=LOG_LEVEL,
    )
