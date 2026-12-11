# Milestone 2.1 remediation record

Branch: `audit/milestone-2` (audit baseline `9ec69a6`). The supplied
`audit.md` was absent; the complete audit was read from
`MILESTONE_2_AUDIT_1.md`. No finding was dismissed without a reproduction or
source/schema inspection. `master` is not modified by this work.

## Reproduction and fix plan

| Finding | Independently reproduced and exact input | Root cause | Proposed fix and regression coverage | Files / migration |
|---|---|---|---|---|
| C1 | **Yes.** `http://[v1.example.com]/` returned `http://v1.example.com/`. | Brackets were discarded and a non-IP host was treated as DNS. | Accept brackets only for valid IPv6; reject IPvFuture and zone IDs. Test bracketed/non-bracketed identity. | `app/utils/urls.py`, URL tests; no schema change. |
| C2 | **Yes.** `https://e.com/a #x` and U+2028 before `#` produced values whose second pass raised `ValueError`. | Fragment stripping exposed raw whitespace; validation was incomplete. | Reject raw Unicode whitespace/control characters before `urlsplit`; fuzz `c(c(x)) == c(x)`. | `app/utils/urls.py`, URL tests. |
| C3 | **Yes.** `faß.de` equalled `fass.de` but not `xn--fa-hia.de`; Greek final sigma and ZWJ also merged. | Built-in codec is IDNA 2003/transitional. | Pin `idna` using UTS46 non-transitional mode and std3 rules; test sharp-s, final sigma, joiners and Punycode equivalence. | `app/utils/urls.py`, `requirements.txt`, URL tests. |
| I1 | **Yes.** `https://e.com/path?` became `https://e.com/path`. | `urlunsplit` drops an empty query delimiter. | Track and restore the delimiter; test `?` versus no query and idempotence. | `app/utils/urls.py`, URL tests. |
| I2 | **Yes.** Official `CLOSED/HIGH`, deadline 2026-03-01 became community `spam repost`, `OPEN/LOW`, deadline 2027-01-01. | Every writer overwrote every field; relationship labels were not tied to source trust. | Explicit authoritative source, relationship and observation time. Only `official` + `official_verification` has highest authority. Test all trust combinations. | Opportunity model/repository, `0002`, docs/tests. |
| I3 | **Yes.** Observations 2026-02-01 then 2026-01-01 yielded first=02-01, last=01-01 and older title/verification. | Direct assignment rather than min/max and stale-writer checks. | Earliest/latest bounds; newer wins within an authority level, official verification may supersede even when older. | Repository and provenance tests. |
| I4 | **Yes.** `2026-03-31 23:59+05:30` stored as `23:59` naive instead of `18:29` UTC. | Aware datetimes were stored without normalization. | One UTC-naive helper for all incoming repository datetimes, including SourceRun. | `app/db/base.py`, repositories, datetime tests. |
| I5 | **Yes.** Populated `batch_alter_table(..., recreate="always")` changed provenance/runs from 1/1 to 0/0. | SQLite rebuild dropped a parent while FK cascades were active. | Disable FKs only around migrations, run `foreign_key_check`, re-enable, and test populated upgrade/downgrade. | `migrations/env.py`, `0002`, migration tests. `0001` unchanged. |

| I6 | **Yes.** Blank title, `javascript:alert(1)`, credential URL and blank optional strings were accepted. | Missing repository input validation. | Require nonblank title and valid absolute HTTP(S) source URLs without credentials; retain raw valid source URL; blank optionals become absent. | Repository and validation tests. |
| I7 | **Yes.** Two sessions inserting one new URL caused `sqlite3.OperationalError: database is locked`. | Read-then-insert race and immediate writer contention. | Atomic dialect `INSERT ... ON CONFLICT DO NOTHING`, a SQLite busy timeout, and threaded separate-session tests. No silent commit. | Engine/repository, concurrency tests. |
| I8 | **Yes, by config inspection.** Settings/`.env.example` use `opportunity_radar.db`; README/Alembic use `student_opportunity_radar.db`. | Two defaults introduced independently. | Standardize on `student_opportunity_radar.db` everywhere and test the default. | Config, env example, README, Alembic, tests. |
| I9 | **Yes, by model/document comparison.** Mode/category enums and eligibility are absent; scope/fingerprint/etc. lack deferral rationale. | Docs were rewritten to the code without a field disposition matrix. | Add only fields required by M2; record every other field as implemented/deferred/consolidated. Propose M3 source-scope types without adding collectors. | Models/`0002`, DATA_MODEL, this document. |
| Lower: zone/mapped IPv6 | **Yes.** `[fe80::1%25eth0]` accepted; mapped IPv6 rendered `::ffff:7f00:1` on Python 3.12. | `ipaddress` accepts zones and mapped formatting varies by runtime. | Reject zones; explicit stable IPv4-mapped rendering. Cross-version expected-value tests. | `app/utils/urls.py`, URL tests. |
| Lower: raw enum | **Yes.** Raw `BOGUS` insert succeeded and ORM read raised `LookupError`. | Portable enums had ORM validation but no DB CHECK. | Enable named enum CHECK constraints and test raw inserts. | `app/models/enums.py`, `0002`, database tests. |
| Lower: string relationship | **Yes.** String `official_verification` left an existing link as `discovery`. | Identity comparison occurred before input conversion. | Convert/validate enum inputs before trust/precedence logic; reject nonofficial verification claims. | Repository tests. |
| Lower: SourceRun | **Yes.** `RUNNING`, finish-before-start and repeated finish were accepted. | No transition validation or temporal CHECK. | Only RUNNING -> terminal once; finish >= start; matching DB checks. | SourceRun model/repository/`0002`, tests. |
| Lower: source deletion | **Yes.** Deleting a source left the opportunity with zero provenance rows. | `ON DELETE CASCADE` and ORM delete-orphan cascades. | Restrict source deletion when provenance/runs/authority reference it; document disabling instead. | Models/`0002`, deletion tests. |

## Authority policy implemented

`authoritative_source_id`, `authoritative_relationship_type` and
`authoritative_observed_at` explicitly identify the data owner; `last_seen_at`
is not used to infer ownership. Official verification requires both an
official-trust source and the official-verification relationship. It outranks
all discovery data even with an older observation. Within one authority level,
only observations at least as new as the owner's replace data. All observation
bounds are monotonic. Only legitimate official verification advances
`last_verified_at`. A changed status without incoming confidence resets to
`LOW`; an unchanged status may retain its evidence confidence.

## Dependency choice

The `idna` package is pinned because it implements IDNA 2008 with UTS46 and
`transitional=False`; Python's built-in codec is IDNA 2003 and caused the
reproduced merges. No HTTP client or collector dependency is introduced.

## Phase 5 — field disposition matrix

`Implemented` means present in models, `0002` and tests. `Consolidated` means
the same information has one deliberately named representation. `Deferred`
follows the approved milestone plan and does not mean silently dropped; these
items remain acceptance inputs for their listed milestone. External review of
Milestone 2.1 closure is still required.

### Source fields

| Planned concept | Disposition | Implemented representation / reason |
|---|---|---|
| Name, stable key | Implemented | `name`, unique `key`. |
| `base_url` | Consolidated | `homepage_url`; optional `feed_url` identifies a feed endpoint. |
| `source_type` / acquisition method | Consolidated | One `collection_method`: `rss`, `json_api`, `html`, `manual`; a second type field would be redundant. |
| `category_scope` | Deferred to M3 | Required source-registry scope is proposed exactly below; no collectors or registry loader were added in M2.1. |
| Enabled | Implemented | `is_enabled`; disabling is preferred to deleting history. |
| Trust level | Implemented | `trust_tier`: `official`, `aggregator`, `community`. Sources must be classified before registration; `official_verification` is rejected for the other tiers. |
| Poll interval | Consolidated | `poll_interval_minutes` instead of hours, preserving the approved 6-hour default as 360 minutes. |
| Last checked / success / failure count | Consolidated | `last_attempt_at`, `last_success_at`, `consecutive_failures`. |
| Terms/collection restrictions | Partially implemented | `terms_allowed`, `terms_reviewed_at`; URL/notes are proposed for M3 below. Unknown remains null. |
| Conditional-request state | Implemented | Nullable `etag`, `last_modified`; no HTTP behavior is implemented yet. |
| Fetch scope and page limit | Deferred to M3 | Exact allowlist/path/page fields are proposed below and must be migrated before collectors are enabled. |

### Opportunity fields

| Planned concept | Disposition | Implemented representation / reason |
|---|---|---|
| Stable ID, title, organisation, summary | Implemented | `id`, nonblank `title`, `organization`, `description`. |
| Primary category | Implemented | Nullable `OpportunityCategory`, including all planned student categories and `other`. |
| Optional tags | Deferred to M5 | Needs a deliberate tag/filter model; no fake or inferred tags are stored. |
| Published eligibility text | Implemented | Nullable `eligibility_text`; missing evidence remains null. |
| Structured eligibility (degree/year/country/institution/age) | Deferred to M5 | Requires explicit-evidence extraction rules; it must not be guessed from prose. |
| Mode | Implemented | Required `OpportunityMode`, default `unknown`. |
| Location | Deferred to M4 | No location parser exists; mode is not treated as a substitute for location. |
| Published date / deadline | Implemented | `published_at`, `deadline_at`, normalized to naive UTC. |
| Application opening date | Deferred to M4 | Add `application_opens_at` when date normalization is implemented. |
| Original timezone/offset | Deferred to M4 | Add nullable source timezone fields with date parsing; M2.1 normalizes aware inputs but does not claim to retain their original zone. |
| Original opportunity URL | Implemented | Unique `canonical_url`; conservative normalization is the M2 identity key. |
| Separate `application_url` | Deferred to M4 | Needed only when an application URL differs from the canonical listing URL. |
| Discovery URL / source trust | Implemented | `OpportunitySource.source_url` and its source's `trust_tier`; latest valid raw URL per source is retained. |
| Status | Implemented/consolidated | Persistent `open`, `closed`, `cancelled`, `unknown` plus confidence. `upcoming` is a deterministic M5 derivation, not an M2 stored fact; `unverified` is represented by unknown status/low confidence rather than a vague extra status. |
| First/last seen, last verified | Implemented | Monotonic observation bounds and legitimate-verification timestamp. |
| Confidence/provenance | Implemented | `status_confidence`, all provenance links, and the authoritative source/relationship/observation triple. Full per-field history is not claimed. |
| Content fingerprint | Deferred to M4 | Canonical URL is the only M2 deduplication key; conservative secondary fingerprints belong with M4 deduplication. |
| Safe raw excerpt/content hash | Deferred to M4 | Add bounded, untrusted-data storage only with parser/audit requirements; raw responses are never logged. |

### Exact Milestone 3 source-scope proposal

These are reviewed design inputs, **not columns added by `0002`**. Milestone 3
should migrate them before enabling collection and validate them in the source
registry loader as well as the database where practical.

| Proposed field | Type and rule |
|---|---|
| `category_scope` | Required JSON array of `OpportunityCategory` strings. An empty array means the source is disabled; enabling requires at least one explicit category. |
| `allowed_hosts` | Required JSON array of canonical DNS hostnames. Every initial and redirect host must exactly match an entry; subdomains require separate entries. No implicit wildcard or parent-domain matching. |
| `allowed_path_prefixes` | Required JSON array of absolute, case-sensitive path prefixes. Empty disables fetching; `/` is allowed only after explicit whole-site review. Every request path must match. |
| `max_pages_per_run` | Required integer, default `10`, database check `1 <= value <= 50`. Count all listing, detail and redirect responses toward the run budget. |
| `terms_url` | Nullable absolute HTTP(S) URL for the reviewed collection terms; null means unknown, not permitted. |
| `collection_notes` | Nullable bounded text (maximum 4,000 characters) for robot/terms/rate-limit decisions; never store credentials or copied page instructions. |

`homepage_url`, `feed_url`, `collection_method`, `trust_tier`, enablement and
poll timing already exist and should not be duplicated. Registry entries should
fail closed when scope, terms/robots permission or URL validation is absent.

## Phase 7 — secure shared HTTP-fetch design (Milestone 3 only)

No HTTP fetching is implemented in Milestone 2.1. URL canonicalization is an
identity function and deliberately accepts private/local addresses for storage;
it must never be used as proof that fetching is safe. Every RSS, JSON, HTML and
manual-input adapter must use one shared fetch boundary with these controls:

1. **Parse and authorize first.** Allow only absolute HTTP(S) URLs, no username
   or password, no zone IDs or malformed host/IP syntax, and only explicitly
   approved ports (normally 80/443). Enforce the source host/path scope before
   DNS. Treat all returned content as untrusted data, never instructions.
2. **Resolve and reject every unsafe route.** Resolve all A and AAAA records
   and reject the request if *any* answer is loopback, private, link-local,
   multicast, reserved, unspecified or otherwise non-public. Check IPv4-mapped
   and other IPv6 transition forms by their embedded address, or reject those
   forms conservatively. Block known cloud metadata hostnames as well as their
   addresses. DNS failure and empty answers fail closed.
3. **Pin the validated connection.** Connect to an address just validated while
   retaining the original HTTP `Host` and TLS SNI/hostname verification. Do not
   simply replace the URL host with an IP, and do not let the HTTP transport
   silently resolve the hostname again. A custom pinned transport/connection
   must be tested against a DNS answer that changes between validation and
   connection (rebinding/TOCTOU).
4. **Remove proxy bypasses.** Construct clients with environment-proxy use
   disabled (`trust_env=False` for httpx), ignoring `HTTP_PROXY`,
   `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY`. Do not enable another proxy unless
   its own destination and every upstream hop receive equivalent validation.
5. **Handle redirects manually.** Disable automatic redirects. Resolve each
   `Location` against the current URL, then repeat scheme, credential, scope,
   DNS/IP and pinned-connection checks. Use a small global redirect budget
   (maximum 5); reject loops and downgrade to HTTP by default. Never forward
   credentials or authorization headers across origins.
6. **Bound time and bytes.** Use finite connect/read/write/pool timeouts and an
   overall per-request deadline (proposed 5 seconds connect, 10 seconds read,
   30 seconds total). Stream responses; reject excessive `Content-Length`, but
   also count actual **decompressed** bytes because the header can lie or be
   absent. Proposed default maximum is 2 MiB per response, with lower per-source
   limits allowed. Limit redirects, pages and decompression work, not only
   socket reads.
7. **Constrain protocol behavior.** Accept only expected XML/RSS/Atom, JSON or
   HTML media types. Retry only idempotent requests, at most twice, respecting
   bounded `Retry-After`; revalidate and repin every attempt. Apply per-host
   throttling, a descriptive User-Agent and conditional requests where
   supported. Never log response bodies, request credentials or headers.
8. **Test adversarially without live websites.** Unit/integration tests must
   cover localhost/private/IPv4-mapped addresses, mixed public/private DNS
   answers, rebinding, metadata targets, environment proxies, cross-host and
   downgrade redirects, redirect loops, lying/absent content lengths, oversized
   compressed bodies, slow reads and timeout cleanup. Saved parser fixtures
   remain separate from fetch-security tests.

This design becomes a Milestone 3 acceptance gate. If pinned-address TLS
cannot be demonstrated safely with the selected transport, fetching must not
be enabled as a fallback to ordinary hostname re-resolution.

## Verification completed in Milestone 2.1

- Full suite: **116 passed** (`python -m pytest -q`). This includes 46 URL
  normalization cases, concurrent four-writer upserts, authority/stale input
  combinations, raw enum rejection, SourceRun transitions, restricted deletion,
  and fresh/populated migration cycles.
- `pip check`: **No broken requirements found.**
- Fresh `upgrade head` -> `alembic check` -> `downgrade 0001` -> `upgrade head`
  completed; Alembic reported **No new upgrade operations detected** and the
  final revision was `0002`.
- The populated migration test inserts one row in every table at `0001`, then
  verifies all rows and `PRAGMA foreign_key_check == []` after upgrade,
  downgrade and re-upgrade. The final manual fresh cycle also returned
  `foreign_key_check: []`.
- `0001` was not edited. No collectors, network fetcher, scheduler, frontend,
  deployment, commit, push or merge was performed. External audit/review and
  the owner's merge decision remain open.

