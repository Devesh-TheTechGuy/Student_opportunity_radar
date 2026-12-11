"""Conservative URL identity normalization; this is not SSRF protection."""

import ipaddress
import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit

import idna

_DEFAULT_PORTS = {"http": 80, "https": 443}
_LABEL_PATTERN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def _normalize_ipv6(hostname: str) -> str:
    if "%" in hostname:
        raise ValueError("IPv6 zone identifiers are not allowed")
    try:
        address = ipaddress.IPv6Address(hostname)
    except ValueError as exc:
        raise ValueError("Bracketed hosts must contain valid IPv6") from exc
    # Python 3.12 and 3.13 render IPv4-mapped IPv6 differently. Select one
    # explicit representation so stored identity is stable across runtimes.
    if address.ipv4_mapped is not None:
        return f"::ffff:{address.ipv4_mapped}"
    return address.compressed


def _normalize_hostname(hostname: str, *, bracketed: bool) -> str:
    if bracketed:
        return _normalize_ipv6(hostname)
    if any(character in hostname for character in "[]:%"):
        raise ValueError("Invalid characters in hostname")
    try:
        return ipaddress.IPv4Address(hostname).compressed
    except ValueError:
        pass
    try:
        ascii_hostname = idna.encode(
            hostname, uts46=True, std3_rules=True, transitional=False
        ).decode("ascii").lower()
    except idna.IDNAError as exc:
        raise ValueError("Invalid IDNA 2008 hostname") from exc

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
    """Return a stable HTTP(S) identity while preserving resource distinctions.

    Raw whitespace and control/format characters are rejected. Scheme and host
    case, IDNA representation, IP spelling, default ports, empty root paths and
    fragments are normalized. Path case, trailing slashes, query order/content,
    empty query delimiters, non-default ports, ``www`` and trailing dots remain
    distinct. This function performs no DNS lookup and is not an SSRF guard.
    """
    if not isinstance(url, str) or not url:
        raise ValueError("URL must be a non-empty absolute HTTP(S) URL")
    if any(
        character.isspace() or unicodedata.category(character) in {"Cc", "Cf"}
        for character in url
    ):
        raise ValueError("Raw whitespace and control characters are not allowed")

    try:
        parsed = urlsplit(url)
        scheme = parsed.scheme.lower()
        if scheme not in _DEFAULT_PORTS:
            raise ValueError("URL scheme must be http or https")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("URLs containing embedded credentials are not allowed")
        if parsed.hostname is None:
            raise ValueError("URL must contain a valid hostname")
        bracketed = parsed.netloc.startswith("[")
        hostname = _normalize_hostname(parsed.hostname, bracketed=bracketed)
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"Invalid URL: {exc}") from exc

    if parsed.netloc.endswith(":"):
        raise ValueError("Invalid URL: empty port")
    if port is not None and port == _DEFAULT_PORTS[scheme]:
        port = None
    netloc_host = f"[{hostname}]" if ":" in hostname else hostname
    netloc = netloc_host if port is None else f"{netloc_host}:{port}"
    result = urlunsplit((scheme, netloc, parsed.path or "/", parsed.query, ""))
    has_query_delimiter = "?" in url.split("#", 1)[0]
    if has_query_delimiter and not parsed.query:
        result += "?"
    return result
