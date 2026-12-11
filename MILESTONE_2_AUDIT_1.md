# Milestone 2 Audit Report: URL Canonicalization and Provenance

| | |
|---|---|
| **Project** | Student Opportunity Radar |
| **Audit date** | 11 December 2026 |
| **Branch / commit** | `audit/milestone-2` @ `9ec69a6` |
| **Auditor** | Claude (independent, adversarial; no project files changed) |
| **Verdict** | **FAIL** |
| **Close Milestone 2?** | **No** |
| **Begin Milestone 3?** | **No** |

All checks pass on a correctly migrated database, but URL identity can merge different URLs and can store values the canonicalizer itself rejects.

> `master` does not contain Milestone 2. At the time of audit it stops at `8448dc0` (Milestone 1).

## Contents
1. [Scope and method](#1-scope-and-method)
2. [Verification results](#2-verification-results)
3. [Findings summary](#3-findings-summary)
4. [Critical defects](#4-critical-defects)
5. [Important defects](#5-important-defects)
6. [Lower-severity issues](#6-lower-severity-issues)
7. [Verified behaviour](#7-verified-behaviour)
8. [Missing tests](#8-missing-tests)
9. [Design decisions to document](#9-design-decisions-to-document)
10. [Security boundary (SSRF)](#10-security-boundary-ssrf)
11. [Conclusion and closure criteria](#11-conclusion-and-closure-criteria)

## 1. Scope and method

Reviewed `app/utils/urls.py`, `app/repositories/`, `app/models/`, `app/db/`, `migrations/`, the tests and the project documentation.

Testing used a throwaway copy on Linux with Python 3.13.18 and the pinned dependencies. In addition to the project's checks, the audit ran:
- A URL fuzz of 600,000 inputs (107,368 accepted; 136 of those failed on a second canonicalization).
- Repository, concurrency and migration experiments on temporary SQLite databases.

The full test suite was not run on Python 3.12 or on Windows. PostgreSQL was not tested.

## 2. Verification results

| Command | Exit | Result |
|---|---|---|
| `python -m pytest -v` | 0 | `79 passed in 2.67s` |
| `python -m pip check` | 0 | `No broken requirements found.` |
| `python -m alembic check` (fresh checkout) | 255 | `FAILED: Target database is not up to date.` |
| `alembic upgrade head`, then `alembic check` | 0 | `No new upgrade operations detected.` |

The exit 255 is expected before an upgrade; that run also creates `opportunity_radar.db`. The `create_all()` schema used by most tests matches the migrated schema.

## 3. Findings summary

| ID | Severity | Finding | Status |
|---|---|---|---|
| C1 | Critical | Bracketed host becomes an ordinary DNS name | Open |
| C2 | Critical | Canonicalization is not idempotent | Open |
| C3 | Critical | IDNA 2003 merges different hosts and splits equal ones | Open |
| I1 | Important | Empty query delimiter is lost | Open |
| I2 | Important | Low-trust source overwrites official data | Open |
| I3 | Important | Older observations move timestamps backwards | Open |
| I4 | Important | Timezone-aware datetimes stored wrongly | Open |
| I5 | Important | A future migration can delete provenance and run history | Open |
| I6 | Important | `source_url` and `title` are not validated | Open |
| I7 | Important | Concurrent upserts fail | Open |
| I8 | Important | Documented database path is wrong | Open |
| I9 | Important | Planned Milestone 2 fields are missing | Open |

### Reproducing the URL defects

Run from the repository root on the audited commit:

```python
from app.utils.urls import canonicalize_url as c

print(c("http://[v1.example.com]/"))                # C1: http://v1.example.com/

once = c("https://e.com/a #x")                      # C2: returns a trailing space
try:
    c(once)
except ValueError as exc:
    print(repr(once), "->", exc)

print(c("https://faß.de/") == c("https://fass.de/"))         # C3: True
print(c("https://faß.de/") == c("https://xn--fa-hia.de/"))   # C3: False
print(c("https://e.com/path?"))                     # I1: https://e.com/path
```

## 4. Critical defects

### C1. A bracketed host becomes an ordinary DNS name
- **Location:** `app/utils/urls.py`, `_normalize_hostname` / `canonicalize_url`
- **Input:** `http://[v1.example.com]/`, then `http://v1.example.com/`
- **Actual:** `urlsplit` accepts the bracketed form as "IPvFuture" and the brackets are dropped. Both become one opportunity, and the second title overwrites the first.
- **Expected:** `ValueError` for any bracketed host that is not a valid IPv6 address.

### C2. Not idempotent
- **Location:** `app/utils/urls.py`, `canonicalize_url`
- **Input:** `https://e.com/a #x` (also `https://e.com/a ?`, or U+2028 before `#`)
- **Actual:** returns `https://e.com/a ` with a trailing space. This is stored, and passing it back raises `ValueError`.
- **Expected:** reject the input, or return a value that canonicalizes to itself.

### C3. IDNA 2003 merges different hosts and splits equal ones
- **Location:** `app/utils/urls.py`, `_normalize_hostname`

| Input pair | Actual | Expected (IDNA 2008 / UTS #46 browser handling) |
|---|---|---|
| `faß.de` / `fass.de` | one record | two |
| `βόλος.com` / `βόλοσ.com` | one record | two |
| `a‍b.com` (zero-width joiner) / `ab.com` | one record | not silently merged |
| `faß.de` / `xn--fa-hia.de` | two records | one |

- **Assessment:** not acceptable for an identity key. A merge silently overwrites data, and joiners carry meaning in some Indic scripts.
- **Option without a new dependency:** reject hosts containing `ß`, `ς`, ZWJ or ZWNJ, and document that IDNA 2003 is used. Moving to IDNA 2008 needs the owner's approval, since it changes the standard and likely adds a dependency.

## 5. Important defects

### I1. Empty query delimiter is lost
- **Location:** `app/utils/urls.py`, `canonicalize_url` (`urlunsplit`)
- **Input:** `https://e.com/path?`
- **Actual:** `https://e.com/path`, merged with the URL without `?`.
- **Expected:** stay distinct, as the audit requirements specify. The docstring also claims the "complete query string" remains untouched.

### I2. A low-trust source overwrites official data
- **Location:** `app/repositories/opportunities.py`, `upsert_opportunity`
- **Input:** an official upsert (CLOSED, HIGH, deadline 2026-03-01), then a community upsert of the same URL (title "spam repost", OPEN, LOW, 2027-01-01).
- **Actual:** title, deadline, status, confidence and `last_verified_at` are all replaced. The link relationship is protected; the data is not. Separately, sending `status=OPEN` without a confidence keeps the old HIGH.
- **Expected:** lower-trust or discovery input must not replace verified values. The Milestone 1 data model states this rule.

### I3. Older observations move timestamps backwards
- **Location:** `app/repositories/opportunities.py`, `upsert_opportunity`
- **Input:** `observed_at=2026-02-01`, then `2026-01-01`
- **Actual:** `first_seen_at` is 02-01 and `last_seen_at` is 01-01. Title and `last_verified_at` also regress.
- **Expected:** `first_seen_at` takes the minimum, `last_seen_at` and `last_verified_at` the maximum, and stale data does not overwrite newer data.

### I4. Timezone-aware datetimes are stored wrongly without any error
- **Location:** `upsert_opportunity`; convention in `app/db/base.py`
- **Input:** deadline `2026-03-31 23:59+05:30`
- **Actual:** stored as `2026-03-31 23:59`, later to be read as UTC. That is 5½ hours late.
- **Expected:** convert to `18:29` UTC, or reject aware values.

### I5. A future migration can delete provenance and run history
- **Location:** `migrations/env.py`, `run_migrations_online` (foreign keys enabled)
- **Input:** one row per table, then a trial revision `0002` that rebuilds `sources` with `batch_alter_table(..., recreate="always")`.
- **Actual:** `opportunity_sources` and `source_runs` went from 1 row to **0**, and the upgrade reported no error.
- **Expected:** no data loss. Disable foreign keys during SQLite batch migrations, then run `PRAGMA foreign_key_check`.
- **Scope:** `0001` is unaffected, and a plain nullable column addition does not rebuild the table. Constraint or type changes do.

### I6. `source_url` and `title` are not validated
- **Location:** `app/repositories/opportunities.py`, `upsert_opportunity`
- **Input:** `source_url="javascript:alert(1)"`, `"https://user:hunter2@e.com/p"` or `""`; `title=""`
- **Actual:** all stored. Blank strings also erase existing organization and description.
- **Expected:** require HTTP(S) without credentials, keeping the original text when valid. Reject blank titles and treat blank optional values as `None`. The `javascript:` case becomes a script-injection risk if a dashboard links it.

### I7. Concurrent upserts fail
- **Location:** `app/repositories/opportunities.py`, `upsert_opportunity` (select, then insert)
- **Input:** two sessions upserting one new URL
- **Actual:** one succeeds and the other raises `IntegrityError`. With the app's `autoflush=False`, two upserts from one source on an existing record also collide.
- **Impact:** unique constraints prevent duplicates, but the losing transaction fails, and an unhandled error would discard its whole batch. No documentation of this limitation was found.
- **Expected:** retry inside a savepoint or use a database upsert. Alternatively, enforce and document a single writer.

### I8. Documented database path is wrong
- **Location:** `app/config.py` (`Settings.database_url`) and `.env.example`, versus `README.md` and `alembic.ini`
- **Input:** run with no `.env`
- **Actual:** uses `opportunity_radar.db`; the README says `student_opportunity_radar.db`.
- **Expected:** one name everywhere.

### I9. Planned Milestone 2 fields are missing
- **Location:** `app/models/`, `docs/DATA_MODEL.md`
- **Input:** compare with Milestone 2 in `docs/IMPLEMENTATION_PLAN.md`
- **Actual:** there are no category or mode enums, no mode field and no eligibility field. `DATA_MODEL.md` was rewritten to match the code, and no deferral note was found. `application_url`, location and fingerprint from the Milestone 1 proposal are also absent.
- **Expected:** implement these, or record an approved deferral. Sources also lack the `scope` field that Milestone 3 requires.

## 6. Lower-severity issues
- IPv6 zone IDs are accepted, including `[fe80::1% x]`. They should be rejected.
- `http://[::ffff:127.0.0.1]/` canonicalizes differently on Python 3.12.3 and 3.13.18, so the identity key depends on the runtime.
- A zero-width space in a hostname is silently removed. Paths accept spaces, U+2028, bidirectional controls and C1 controls, while trailing Unicode whitespace is rejected.
- Enums have no database `CHECK`. A raw insert of `BOGUS` succeeds and then crashes ORM reads with `LookupError`.
- Passing the string `"official_verification"` instead of the enum silently fails to upgrade an existing link.
- `finish_source_run` accepts `RUNNING` with a finish time before the start. Finishing a run twice resets counters.
- Deleting a source leaves opportunities with no provenance.

## 7. Verified behaviour
- Canonicalization runs before database lookup and insert.
- All four discovery/official-verification transitions are correct, with no downgrade.
- Incoming `None` preserves existing values.
- In-order repeats keep `first_seen_at` and advance `last_seen_at`.
- Repeated upserts roll back cleanly, and SQLite foreign keys are on.
- Path case, trailing slash, query order and repeats, percent encodings, ports, `www` and trailing dot stay distinct.
- Tested embedded credentials, bad or empty ports and malformed IPv6 brackets are rejected (apart from C1 and zone IDs), as are non-strings.

**Which `source_url` is retained:** one link per (opportunity, source), holding the **most recently processed** raw string. Ingesting `HTTPS://E.com:443/p#a`, `https://e.com/p#b`, then `https://E.COM/p` leaves only the third. "Most recent" means call order, not `observed_at`.

## 8. Missing tests
- Idempotence, ideally property-based or fuzzed.
- Distinct pairs: `?` versus none, trailing dot, `www`, percent-encoding case, different ports, bracketed non-IPv6.
- IDNA: `ß`, `ς`, joiners and Punycode equivalence.
- Zone IDs, backslashes, Unicode controls, malformed percent escapes, non-strings.
- Trust precedence, out-of-order observations, timezone-aware datetimes.
- Blank or invalid `title` and `source_url`.
- Concurrent upserts, with `autoflush=False`.
- Migration with existing rows.
- `alembic check` as an automated test.

## 9. Design decisions to document
These are acceptable if written down:
- Query order, repeated parameters, path case, trailing slash, `//`, `..` and percent encoding are preserved. This favours duplicates over false merges.
- `www`, trailing dot, `http` versus `https`, and alternative IPv4 spellings such as `127.1` stay distinct.
- Raw Unicode paths and their percent-encoded forms do not converge.
- Malformed percent escapes pass through unchanged.
- Fragments are dropped, so sites that route by `#/…` would collapse into one record.
- Only the latest `source_url` per source is kept.
- SQLite ignores `VARCHAR` lengths (already documented).

## 10. Security boundary (SSRF)

URL canonicalization is **not** used as SSRF protection anywhere, and must not be. It accepts `localhost`, `127.0.0.1`, `10.0.0.1`, `169.254.169.254` and `metadata.google.internal`.

The ADR and Milestone 8 mention SSRF, but Milestone 3 adds fetching and manual URL entry. These protections are needed before any fetcher is written:
- Allow only HTTP(S), without credentials.
- Resolve all A and AAAA records, and reject if any is loopback, private, link-local, multicast, reserved, unspecified or otherwise non-public, including IPv4-mapped forms.
- Connect to the validated address while keeping the correct Host header and TLS name, to stop DNS rebinding.
- Disable automatic redirects and revalidate every hop.
- Block cloud metadata hostnames and addresses.
- Stop environment proxies from bypassing these checks.
- Apply time, size and redirect limits.

None of these were implemented as part of this audit.

## 11. Conclusion and closure criteria

**Milestone 2 is not safe to close, and Milestone 3 should not begin.** Collectors would write bad identity keys and let weaker sources overwrite stronger data, which is expensive to repair once rows exist.

To close Milestone 2:
- [ ] Fix C1, C2 and C3, each with regression tests.
- [ ] Fix I1 to I6, each with regression tests.
- [ ] For I7, fix it, or document and enforce a single writer.
- [ ] Resolve I8.
- [ ] Resolve I9 by implementing the fields or recording an approved deferral.
- [ ] Merge Milestone 2 into `master`.
- [ ] Pass a re-audit.

Make SSRF protection part of Milestone 3's acceptance criteria rather than leaving it to Milestone 8.
