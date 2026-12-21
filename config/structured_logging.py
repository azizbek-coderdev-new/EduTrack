"""JSON logging with defensive redaction for application and request logs."""
import json
import logging
import os
import re
from datetime import datetime, timezone

_AUTH_VALUE = re.compile(r"(?i)([\"']?authorization[\"']?\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^,;}\]]+)")
_SECRET_VALUE = re.compile(r"(?i)([\"']?(?:password|passwd|secret|token|api[_-]?key)[\"']?\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;}\]]+)")


def redact_text(value):
    text = str(value)
    secrets = [os.getenv(name, "") for name in ("SECRET_KEY", "DB_PASSWORD", "EMAIL_HOST_PASSWORD")]
    for secret in secrets:
        if len(secret) >= 6:
            text = text.replace(secret, "[REDACTED]")
    text = _AUTH_VALUE.sub(lambda match: f"{match.group(1)}[REDACTED]", text)
    return _SECRET_VALUE.sub(lambda match: f"{match.group(1)}[REDACTED]", text)


class JSONFormatter(logging.Formatter):
    """One JSON object per line; deliberately excludes query strings and client IPs."""

    def format(self, record):
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
        }
        request_id = getattr(record, "request_id", None)
        if request_id:
            payload["request_id"] = str(request_id)
        method = getattr(record, "method", None)
        if method:
            payload["method"] = str(method)
        path = getattr(record, "path", None)
        if path:
            payload["path"] = redact_text(path)[:255]
        status_code = getattr(record, "status_code", None)
        if status_code is not None:
            payload["status_code"] = int(status_code)
        duration_ms = getattr(record, "duration_ms", None)
        if duration_ms is not None:
            payload["duration_ms"] = round(float(duration_ms), 2)
        event = getattr(record, "event", None)
        if event:
            payload["event"] = str(event)
        alert_key = getattr(record, "alert_key", None)
        if alert_key:
            payload["alert_key"] = str(alert_key)
        details = getattr(record, "details", None)
        if details:
            payload["details"] = redact_text(details)[:1200]
        if record.exc_info:
            exc_type = record.exc_info[0]
            payload["exception_type"] = exc_type.__name__ if exc_type else "Exception"
            exc_value = record.exc_info[1]
            if exc_value is not None:
                payload["exception"] = redact_text(str(exc_value))[:1200]
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
