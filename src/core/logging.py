"""Logging utilities for Arbitrage MCP."""

from __future__ import annotations

import json
import logging
import logging.config
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any


class JsonFormatter(logging.Formatter):
    """Format log records as structured JSON strings."""

    def format(self, record: logging.LogRecord) -> str:
        log_record: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            log_record["stack"] = self.formatStack(record.stack_info)

        extras = self._extract_extras(record)
        if extras:
            log_record.update(extras)

        return json.dumps(log_record, ensure_ascii=False)

    @staticmethod
    def _extract_extras(record: logging.LogRecord) -> Mapping[str, Any]:
        builtin = {
            "name",
            "msg",
            "args",
            "levelname",
            "levelno",
            "pathname",
            "filename",
            "module",
            "exc_info",
            "exc_text",
            "stack_info",
            "lineno",
            "funcName",
            "created",
            "msecs",
            "relativeCreated",
            "thread",
            "threadName",
            "processName",
            "process",
        }
        return {k: v for k, v in record.__dict__.items() if k not in builtin}


def configure_logging(level: str = "INFO") -> None:
    """Configure application logging with JSON output."""

    logging_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {
                "()": JsonFormatter,
            },
        },
        "handlers": {
            "default": {
                "class": "logging.StreamHandler",
                "formatter": "json",
                "level": level,
            },
        },
        "root": {
            "handlers": ["default"],
            "level": level,
        },
    }

    logging.config.dictConfig(logging_config)


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a configured logger instance."""

    return logging.getLogger(name)
