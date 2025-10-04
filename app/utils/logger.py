"""Application-wide structured logging utilities."""
from __future__ import annotations

import logging
from typing import Any

import structlog


def _configure_logging() -> None:
    """Configure structlog and standard logging once."""

    if getattr(_configure_logging, "configured", False):
        return

    logging.basicConfig(
        format="%(message)s",
        level=logging.INFO,
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    _configure_logging.configured = True


def get_logger(*, name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Return a configured structlog BoundLogger."""

    _configure_logging()
    logger: structlog.stdlib.BoundLogger = structlog.get_logger(name)
    return logger


def bind_logger(**kwargs: Any) -> structlog.stdlib.BoundLogger:
    """Return logger with additional bound context."""

    logger = get_logger()
    return logger.bind(**kwargs)
