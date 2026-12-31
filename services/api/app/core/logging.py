"""Structured logging with mandatory PII redaction filters."""
from __future__ import annotations

import logging
import re

from app.core.pii_guard import scrub_text_pii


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
        return True


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("aether.api")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        )
        handler.addFilter(PIIRedactingFilter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
