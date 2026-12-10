"""Conservative URL canonicalization for opportunity identity."""

import ipaddress
import re
from urllib.parse import urlsplit, urlunsplit

_DEFAULT_PORTS = {"http": 80, "https": 443}
_LABEL_PATTERN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def _normalize_hostname(hostname: str) -> str:
    """Return a lowercase IP or IDNA ASCII hostname, or raise ValueError."""
    try:
        return ipaddress.ip_address(hostname).compressed
    except ValueError:
        pass

    try:
        ascii_hostname = hostname.encode("idna").decode("ascii").lower()
    except (UnicodeError, ValueError) as exc:
        raise ValueError("URL contains an invalid internationalized hostname") from exc

    domain = ascii_hostname[:-1] if ascii_hostname.endswith(".") else ascii_hostname
    labels = domain.split(".")
    if (
        not domain
        or len(domain) > 253
        or any(_LABEL_PATTERN.fullmatch(label) is None for label in labels)
    ):
        raise ValueError("URL contains an invalid hostname")
    return ascii_hostname


def canonicalize_url(url: str) -> str:
    """Canonicalize an absolute HTTP(S) URL without changing resource meaning.

    Only scheme/hostname case, IDNA representation, default ports, an empty
    root path, and fragments are normalized. Path case, trailing slashes,
    non-default ports, and the complete query string remain untouched.
    """
    if (
        not isinstance(url, str)
        or not url
        or url != url.strip()
        or any(ord(character) < 32 or ord(character) == 127 for character in url)
    ):
        raise ValueError("URL must be a non-empty absolute HTTP(S) URL")

    try:
        parsed = urlsplit(url)
        scheme = parsed.scheme.lower()
        if scheme not in _DEFAULT_PORTS:
            raise ValueError("URL scheme must be http or https")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("URLs containing embedded credentials are not allowed")
        if parsed.hostname is None:
            raise ValueError("URL must contain a valid hostname")
        hostname = _normalize_hostname(parsed.hostname)
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"Invalid URL: {exc}") from exc

    # urlsplit accepts an empty port even though it is malformed.
    if parsed.netloc.endswith(":"):
        raise ValueError("Invalid URL: empty port")
    if port is not None and port == _DEFAULT_PORTS[scheme]:
        port = None

    netloc_host = f"[{hostname}]" if ":" in hostname else hostname
    netloc = netloc_host if port is None else f"{netloc_host}:{port}"
    return urlunsplit((scheme, netloc, parsed.path or "/", parsed.query, ""))
