"""Structured JSON logging with correlation ID propagation and mandatory PII redaction filters."""
from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar

from app.core.pii_guard import scrub_text_pii


correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="-")

_SENSITIVE_KEY_RE = re.compile(
    r"(?i)(authorization|cookie|secret|token|password|api_key|x-webhook-signature)=([^\s,;]+)"
)


def sanitize_log_text(text: str) -> str:
    masked = scrub_text_pii(text)[0]
    masked = _SENSITIVE_KEY_RE.sub(r"\1=[REDACTED_SECRET]", masked)
    return masked


class PIIRedactingFilter(logging.Filter):
    """Ensure raw PII and credentials cannot leak into server log streams."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = sanitize_log_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    sanitize_log_text(a) if isinstance(a, str) else a
                    for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: sanitize_log_text(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        record.correlation_id = correlation_id_ctx.get()
        return True


class JsonStructuredFormatter(logging.Formatter):
    """Emit structured JSON log lines cleanly without external logging stacks."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "correlation_id": getattr(record, "correlation_id", correlation_id_ctx.get()),
            "message": sanitize_log_text(record.getMessage()),
        }
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("aether.api")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonStructuredFormatter())
        handler.addFilter(PIIRedactingFilter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
