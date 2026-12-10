"""Structured (JSON-lines) logging with secret redaction.

Only the Python standard library is used. Message and exception text are
redacted before JSON serialization, which keeps the output valid JSON and
also covers exception tracebacks that may contain database URLs or keys.
"""

import json
import logging
import re

REDACTED = "[REDACTED]"

# Authorization headers must be handled before generic key/value pairs so
# the bearer/basic credential cannot survive after only the scheme is hidden.
_AUTHORIZATION_PATTERN = re.compile(
    r"(?i)\b(authorization\s*[=:]\s*(?:bearer|basic)\s+)([^\s,;\"']+)"
)
# key=value / key: value pairs whose key looks secret. An optional closing
# quote after the key supports JSON-style input ("api_key": "value").
# Quoted values are consumed as a whole so secrets containing whitespace are
# fully redacted. Bearer/Basic values are left to _AUTHORIZATION_PATTERN.
_KEY_VALUE_PATTERN = re.compile(
    r"(?i)\b([a-z0-9_.-]*(?:api[_-]?key|secret|token|password|passwd"
    r"|authorization|cookie|credential)[a-z0-9_.-]*)"
    r"(\"?\s*[=:]\s*)"
    r"(?!(?:bearer|basic)\s)"
    r"(\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
# Credentials embedded in URLs, e.g. postgresql://user:password@host/db.
_URL_CREDENTIAL_PATTERN = re.compile(
    r"(?i)([a-z][a-z0-9+.-]*://[^:/\s]+:)([^@/\s]+)(@)"
)


def redact(text: str) -> str:
    """Return *text* with likely secret values replaced by a placeholder.

    Handles authorization bearer/basic credentials, quoted or unquoted
    secret key/value pairs, and passwords embedded in URLs. Arbitrary
    unquoted values containing whitespace cannot be identified reliably;
    callers should quote such values or avoid logging them.
    """
    text = _AUTHORIZATION_PATTERN.sub(lambda m: m.group(1) + REDACTED, text)
    text = _KEY_VALUE_PATTERN.sub(
        lambda m: m.group(1) + m.group(2) + REDACTED, text
    )
    text = _URL_CREDENTIAL_PATTERN.sub(
        lambda m: m.group(1) + REDACTED + m.group(3), text
    )
    return text


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON with secrets redacted.

    Redaction happens on the message/exception text *before* JSON
    serialization so the output is always valid JSON.
    """

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logging once with JSON output and redaction.

    Safe to call more than once (e.g. app factory plus tests); subsequent
    calls only update the level.
    """
    root = logging.getLogger()
    root.setLevel(level.upper())
    for handler in root.handlers:
        if getattr(handler, "_opportunity_radar", False):
            return
    handler = logging.StreamHandler()
    handler._opportunity_radar = True  # type: ignore[attr-defined]
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
