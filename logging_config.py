"""Logging setup for PennyTrack.

Logs technical details (such as database errors or unexpected failures) to a
persistent log file and console so developers can debug without showing raw
tracebacks to users in the interface.
"""

import logging
from pathlib import Path
from typing import Optional

_LOGGER_NAME = "pennytrack"
_configured = False


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """Return a PennyTrack logger (child logger when `name` is provided)."""
    if name:
        return logging.getLogger(f"{_LOGGER_NAME}.{name}")
    return logging.getLogger(_LOGGER_NAME)


def configure_logging(log_dir: Optional[Path] = None) -> logging.Logger:
    """Configure console logging and optional file logging once per process."""
    global _configured
    logger = logging.getLogger(_LOGGER_NAME)
    if _configured:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_dir is not None:
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(
                log_dir / "pennytrack.log",
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except OSError:
            # Keep console logging active even if file logging cannot open.
            logger.warning("Could not initialize log file in %s", log_dir)

    _configured = True
    return logger
