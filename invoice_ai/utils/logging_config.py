"""Application logging setup using the standard library logging module."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path


LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_NOISY_LOGGERS = (
    "pdfminer",
    "pdfplumber",
    "httpx",
    "httpcore",
    "ppocr",
    "ppocr.debug",
    "paddle",
    "paddleocr",
    "PIL",
)


def setup_logging(log_directory: Path, level: int = logging.INFO) -> Path:
    """Configure root logging to a file and the console. Returns the log file path."""
    log_directory.mkdir(parents=True, exist_ok=True)
    log_file = log_directory / "application.log"

    root = logging.getLogger()
    root.setLevel(level)

    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    root.handlers.clear()
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    for name in _NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)

    return log_file


def log_stage_error(logger: logging.Logger, filename: str, stage: str, error: str) -> None:
    """Write a structured error with timestamp, filename, stage, and message."""
    timestamp = datetime.now().strftime(DATE_FORMAT)
    logger.error("%s\n%s\n%s\n%s", timestamp, filename, stage, error)
