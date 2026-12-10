"""Tests for structured logging and secret redaction."""

import json
import logging
import sys

from app.logging_config import REDACTED, JsonFormatter, configure_logging, redact


def test_redacts_api_key_assignment() -> None:
    result = redact("FIRECRAWL_API_KEY=abc123xyz")
    assert REDACTED in result
    assert "abc123xyz" not in result


def test_redacts_colon_style_secret() -> None:
    result = redact("password: hunter2")
    assert "hunter2" not in result
    assert REDACTED in result


def test_redacts_database_url_password() -> None:
    url = "postgresql://user:supersecret@db.example.com:5432/radar"
    result = redact(f"connecting to {url}")
    assert "supersecret" not in result
    assert REDACTED in result
    # Non-secret parts of the URL are preserved for debugging.
    assert "db.example.com" in result


def test_leaves_normal_text_untouched() -> None:
    text = "collected 12 opportunities from source example"
    assert redact(text) == text


def test_json_formatter_outputs_redacted_json() -> None:
    record = logging.LogRecord(
        name="test", level=logging.INFO, pathname=__file__, lineno=1,
        msg="api_key=topsecret", args=(), exc_info=None,
    )
    output = JsonFormatter().format(record)
    assert "topsecret" not in output
    payload = json.loads(output)
    assert payload["level"] == "INFO"
    assert payload["logger"] == "test"
    assert REDACTED in payload["message"]


def test_configure_logging_is_idempotent() -> None:
    root = logging.getLogger()
    configure_logging("INFO")
    count = len(root.handlers)
    configure_logging("DEBUG")
    assert len(root.handlers) == count
    assert root.level == logging.DEBUG
    configure_logging("INFO")


def test_redacts_authorization_bearer_token() -> None:
    result = redact("request failed Authorization: Bearer abcDEF123.token-value")
    assert "abcDEF123.token-value" not in result
    assert "Authorization: Bearer [REDACTED]" in result


def test_redacts_authorization_basic_credentials() -> None:
    result = redact("authorization=Basic dXNlcjpwYXNzd29yZA==")
    assert "dXNlcjpwYXNzd29yZA" not in result
    assert REDACTED in result


def test_redacts_double_quoted_secret_containing_whitespace() -> None:
    result = redact('api_key="secret value with spaces" next field')
    assert "secret value with spaces" not in result
    assert result == "api_key=[REDACTED] next field"


def test_redacts_single_quoted_secret_containing_whitespace() -> None:
    result = redact("password='two words'")
    assert "two words" not in result
    assert result == "password=[REDACTED]"


def test_redacts_json_style_quoted_secret() -> None:
    result = redact('{"access_token": "token with spaces", "ok": true}')
    assert "token with spaces" not in result
    assert '"ok": true' in result


def test_exception_logging_redacts_secrets_and_stays_valid_json() -> None:
    try:
        raise RuntimeError(
            "fetch failed Authorization: Bearer exception-token-123 "
            "password='exception secret'"
        )
    except RuntimeError:
        exc_info = sys.exc_info()

    record = logging.LogRecord(
        name="test", level=logging.ERROR, pathname=__file__, lineno=1,
        msg="collection failed", args=(), exc_info=exc_info,
    )
    output = JsonFormatter().format(record)
    payload = json.loads(output)
    assert "exception-token-123" not in output
    assert "exception secret" not in output
    assert "collection failed" == payload["message"]
    assert "RuntimeError" in payload["exception"]
    assert REDACTED in payload["exception"]
