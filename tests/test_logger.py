from __future__ import annotations

import json

from app.utils.logger import bind_logger, get_logger


def test_get_logger_exposes_structlog_interface():
    logger = get_logger()
    assert hasattr(logger, "bind")
    assert callable(getattr(logger, "info", None))


def test_bind_logger_emits_context(caplog):
    caplog.set_level("INFO")
    logger = bind_logger(component="test")
    logger.info("message", other="value")
    assert caplog.records, "expected a log record"
    payload = json.loads(caplog.records[0].getMessage())
    assert payload["component"] == "test"
    assert payload["event"] == "message"
