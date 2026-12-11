"""Conservative URL canonicalization and deduplication regression tests."""

import pytest
import random
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity
from app.models.opportunity_source import OpportunitySource
from app.models.source import Source
from app.repositories.opportunities import (
    get_opportunity_by_canonical_url,
    upsert_opportunity,
)
from app.utils.urls import canonicalize_url


@pytest.mark.parametrize(
    ("raw_url", "expected"),
    [
        ("HTTP://ExAmPle.Com", "http://example.com/"),
        ("http://example.com:80", "http://example.com/"),
        ("https://example.com:443/path", "https://example.com/path"),
        ("https://www.example.com:8443/path", "https://www.example.com:8443/path"),
        ("http://example.com?b=2&a=1", "http://example.com/?b=2&a=1"),
        ("http://example.com/", "http://example.com/"),
        (
            "https://example.com/search?b=2&a=1&a=2&next=%2Fpath%3Fx%3D1",
            "https://example.com/search?b=2&a=1&a=2&next=%2Fpath%3Fx%3D1",
        ),
        (
            "https://example.com/CaseSensitive/Path/",
            "https://example.com/CaseSensitive/Path/",
        ),
        ("https://example.com/path?a=1#section", "https://example.com/path?a=1"),
        ("https://BÜCHER.example/", "https://xn--bcher-kva.example/"),
        ("https://faß.de/", "https://xn--fa-hia.de/"),
        ("http://[2001:0DB8:0:0::1]:80", "http://[2001:db8::1]/"),
        ("http://[::ffff:127.0.0.1]/", "http://[::ffff:127.0.0.1]/"),
        ("https://e.com/path?", "https://e.com/path?"),
    ],
)
def test_canonicalize_url_normalizes_only_equivalent_details(
    raw_url: str, expected: str
) -> None:
    assert canonicalize_url(raw_url) == expected
    assert canonicalize_url(expected) == expected


@pytest.mark.parametrize(
    "invalid_url",
    [
        "",
        "example.com/path",
        "/relative/path",
        "ftp://example.com/path",
        "mailto:user@example.com",
        "http://",
        "http:///missing-host",
        "https:///missing-host",
        "http://user:password@example.com/",
        "https://user@example.com/",
        "http://exa mple.com/",
        "http://example..com/",
        "http://-invalid.example/",
        "http://example.com:not-a-port/",
        "http://example.com:99999/",
        "http://example.com:/",
        "http://[::1",
        " https://example.com/path",
        "https://example.com/\npath",
        "https://e.com/a #x",
        "https://e.com/a\u2028#x",
        "https://e.com/\u202epath",
        "https://e.com/\x85path",
        "http://[v1.example.com]/",
        "http://[fe80::1%25eth0]/",
        "http://[fe80::1%eth0]/",
        "https://a\u200db.com/",
        "https://a\u200cb.com/",
    ],
)
def test_canonicalize_url_rejects_invalid_urls(invalid_url: str) -> None:
    with pytest.raises(ValueError):
        canonicalize_url(invalid_url)


def test_equivalent_urls_deduplicate_and_preserve_original_source_url(
    session: Session, source: Source
) -> None:
    first, created = upsert_opportunity(
        session,
        source=source,
        canonical_url="HTTP://Example.EDU:80",
        source_url="HTTP://Example.EDU:80/original-source#fragment",
        title="Original title",
    )
    first_source_url = first.source_links[0].source_url
    second_source_url = "http://example.edu/latest-source?b=2&a=1#fragment"

    repeated, second_created = upsert_opportunity(
        session,
        source=source,
        canonical_url="http://example.edu/#different-fragment",
        source_url=second_source_url,
        title="Updated title",
    )

    assert created is True
    assert second_created is False
    assert first.canonical_url == "http://example.edu/"
    assert repeated is first
    assert first_source_url == "HTTP://Example.EDU:80/original-source#fragment"
    assert first.source_links[0].source_url == second_source_url
    assert get_opportunity_by_canonical_url(session, "http://example.edu/") is first
    assert session.scalar(select(func.count(Opportunity.id))) == 1
    assert session.scalar(select(func.count(OpportunitySource.id))) == 1


def test_empty_query_delimiter_stays_distinct() -> None:
    assert canonicalize_url("https://e.com/path?") == "https://e.com/path?"
    assert canonicalize_url("https://e.com/path") == "https://e.com/path"
    assert canonicalize_url("https://e.com/path?") != canonicalize_url("https://e.com/path")


def test_idna_2008_does_not_merge_distinct_hosts() -> None:
    assert canonicalize_url("https://faß.de/") != canonicalize_url("https://fass.de/")
    assert canonicalize_url("https://faß.de/") == canonicalize_url("https://xn--fa-hia.de/")
    assert canonicalize_url("https://βόλος.com/") != canonicalize_url("https://βόλοσ.com/")


def test_deterministic_url_fuzz_is_idempotent() -> None:
    rng = random.Random(20261211)
    schemes = ["http", "https", "HTTP", "HTTPS"]
    hosts = [
        "example.com", "EXAMPLE.com", "example.com.", "faß.de",
        "xn--fa-hia.de", "BÜCHER.example", "127.0.0.1", "127.1",
        "[::1]", "[::ffff:127.0.0.1]", "[2001:db8::1]",
    ]
    ports = ["", ":80", ":443", ":8080", ":8443"]
    paths = ["", "/", "/Case", "/Case/", "//double", "/a/../b", "/%zz"]
    queries = ["", "?", "?b=2&a=1", "?a=1&a=2", "?next=/a?x=1"]
    fragments = ["", "#fragment", "#/route"]
    accepted = 0
    for _ in range(2000):
        raw = (
            rng.choice(schemes) + "://" + rng.choice(hosts) + rng.choice(ports)
            + rng.choice(paths) + rng.choice(queries) + rng.choice(fragments)
        )
        once = canonicalize_url(raw)
        accepted += 1
        assert canonicalize_url(once) == once, (raw, once)
    assert accepted == 2000
