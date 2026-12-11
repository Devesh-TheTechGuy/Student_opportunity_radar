# Implemented data model — Milestones 2 and 2.1

SQLAlchemy models live in `app/models/`. Alembic revisions `0001` (initial
schema) and `0002` (integrity hardening) are the schema authority; the FastAPI
application does not call `create_all()` at startup.

## Conventions

- Integer primary keys, synchronous SQLAlchemy sessions, and typed ORM fields.
- `created_at` / `updated_at` timestamps on `Source` and `Opportunity`.
- `created_at` on `SourceRun`; observation timestamps on provenance links.
- All datetimes are naive UTC. Repository inputs with a timezone are converted
  to UTC before storage; the original source offset is not retained yet.
- Enums are stored as strings (`VARCHAR`) for SQLite/PostgreSQL portability,
  with both ORM validation and named database `CHECK` constraints.
- Database constraints use a common naming convention. Foreign keys are
  indexed and SQLite connections execute `PRAGMA foreign_keys=ON`.
- Declared string lengths are enforced by databases that enforce `VARCHAR`
  lengths; SQLite itself does not enforce those lengths.

## Source — `sources`

| Field | Type / rule |
| --- | --- |
| `id` | Integer primary key |
| `key` | Unique, required `VARCHAR(100)` |
| `name` | Required `VARCHAR(200)` |
| `homepage_url` | Required string |
| `feed_url` | Nullable string |
| `collection_method` | `rss`, `json_api`, `html`, `manual` |
| `trust_tier` | `official`, `aggregator`, `community` |
| `is_enabled` | Boolean, default `true`, indexed |
| `poll_interval_minutes` | Integer, default `360`, check `> 0` |
| `robots_allowed`, `terms_allowed` | Nullable booleans; unknown until reviewed |
| `robots_checked_at`, `terms_reviewed_at` | Nullable datetimes |
| `etag`, `last_modified` | Nullable HTTP cache validators |
| `last_attempt_at`, `last_success_at` | Nullable datetimes |
| `consecutive_failures` | Integer, default `0`, check `>= 0` |
| `created_at`, `updated_at` | Required naive UTC datetimes |

Relationships: one source has many `OpportunitySource` links and `SourceRun`
records. Their source foreign keys use `ON DELETE RESTRICT`; disable a source
rather than deleting its provenance or operational history.

## Opportunity — `opportunities`

| Field | Type / rule |
| --- | --- |
| `id` | Integer primary key |
| `canonical_url` | Unique, required string; Milestone 2 deduplication key |
| `title` | Required, nonblank `VARCHAR(500)`; blankness also has a DB check |
| `organization` | Nullable `VARCHAR(250)` |
| `description` | Nullable text |
| `eligibility_text` | Nullable published eligibility text; unknown stays null |
| `category` | Nullable enum: `research`, `internship`, `open_source`, `hackathon`, `scholarship`, `fellowship`, `grant`, `summer_school`, `workshop`, `challenge`, `other` |
| `mode` | Required enum: `remote`, `onsite`, `hybrid`, `unknown`; default `unknown` |
| `deadline_at`, `published_at` | Nullable datetimes; deadline is indexed |
| `status` | `open`, `closed`, `cancelled`, `unknown`; default `unknown`, indexed |
| `status_confidence` | `high`, `medium`, `low`; default `low` |
| `first_seen_at`, `last_seen_at` | Required observation datetimes |
| `last_verified_at` | Nullable datetime; monotonic across legitimate verification |
| `authoritative_source_id` | Nullable indexed source foreign key, `ON DELETE RESTRICT` |
| `authoritative_relationship_type` | Nullable discovery/verification enum |
| `authoritative_observed_at` | Nullable datetime of the observation owning field values |
| `created_at`, `updated_at` | Required naive UTC datetimes |

The three authority fields are either all null (legacy/unowned data) or all
populated. Only an `official` source using `official_verification` has the
highest authority; discovery from official, aggregator and community sources
shares the lower level. Higher authority wins regardless of observation age;
within a level, newer data wins and stale data cannot overwrite it.
`first_seen_at`/`last_seen_at` still advance using minimum/maximum observation
time for every legitimate source.

**Status safety:** a missing deadline, missing page data, or an existing page
never implies `open`. `unknown` is a first-class persistent status. Status
inference is not implemented in this milestone.

## OpportunitySource — `opportunity_sources`

Preserves discovery and independent official verification for the same
canonical opportunity.

| Field | Type / rule |
| --- | --- |
| `id` | Integer primary key |
| `opportunity_id` | Indexed foreign key to `opportunities.id` |
| `source_id` | Indexed foreign key to `sources.id` |
| `source_url` | Required original observation URL |
| `relationship_type` | `discovery` or `official_verification` |
| `observed_status` | Nullable opportunity status enum |
| `first_seen_at`, `last_seen_at` | Required observation datetimes |
| `last_verified_at` | Nullable datetime |

A database unique constraint on `(opportunity_id, source_id)` prevents
duplicate provenance links. An opportunity may link to many sources. Deleting
an opportunity cascades to its links; deleting a referenced source is
restricted. Each link retains the most recently processed valid raw
`source_url` (call order), while observation time bounds use min/max. A link
may upgrade from discovery to official verification but never downgrade.

## SourceRun — `source_runs`

| Field | Type / rule |
| --- | --- |
| `id` | Integer primary key |
| `source_id` | Indexed foreign key to `sources.id` |
| `status` | `running`, `succeeded`, `partial`, `failed` |
| `started_at` | Required datetime |
| `finished_at` | Nullable datetime |
| `items_seen`, `items_created`, `items_updated`, `items_skipped` | Integers, default `0`, each checked `>= 0` |
| `http_status_code` | Nullable integer |
| `error_summary` | Nullable text, checked to at most 2,000 characters |
| `created_at` | Required naive UTC datetime |

Collectors must provide concise error summaries, never raw HTTP headers,
response bodies, or credentials. `finish_source_run()` redacts secret-like
values and truncates summaries to 2,000 characters before flushing. Only a
running run may finish, exactly once, into `succeeded`, `partial` or `failed`.
Database checks require running rows to have no finish time, terminal rows to
have one, and `finished_at >= started_at`.

## Repository and transaction rules

- `get_source_by_key()` and `list_enabled_sources()` query the source registry.
- `get_opportunity_by_canonical_url()` performs exact lookup against stored
  canonical URLs only.
- `upsert_opportunity()` conservatively canonicalizes the incoming HTTP(S)
  URL before lookup/insert, returns `(opportunity, created)`, and uses atomic
  dialect-specific insert-ignore statements plus SQLite writer busy timeout.
  It applies the authority/stale-observation policy above, preserves stored
  optional values for null or blank input, and creates/updates the matching
  provenance link. A changed status without new confidence becomes `low`.
  Valid raw `source_url` values are not canonicalized; the latest processed
  value is retained. The repository performs no fuzzy title matching or status
  inference. Canonicalization is identity normalization only, never SSRF
  protection or permission to fetch a URL.
- `create_source_run()` and `finish_source_run()` manage operational run data.
- Repositories may flush but never commit or close caller-owned sessions.
  Service/job code owns transaction boundaries; rollback discards uncommitted
  repository writes.

## Migration integrity

`0002` preserves `0001` and upgrades populated databases. SQLite table rebuilds
run on a migration-only autocommit connection with foreign-key enforcement
explicitly disabled outside a transaction; otherwise dropping an old parent
could cascade into provenance and runs. Alembic runs `foreign_key_check` and
restores enforcement afterward. Regression coverage exercises populated
upgrade, downgrade to `0001`, re-upgrade and metadata drift detection with
`alembic check`.
