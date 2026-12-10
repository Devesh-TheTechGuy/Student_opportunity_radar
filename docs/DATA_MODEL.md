# Implemented data model — Milestone 2

SQLAlchemy models live in `app/models/`. Alembic revision `0001`
(`migrations/versions/0001_initial_schema.py`) is the schema authority; the
FastAPI application does not call `create_all()` at startup.

## Conventions

- Integer primary keys, synchronous SQLAlchemy sessions, and typed ORM fields.
- `created_at` / `updated_at` timestamps on `Source` and `Opportunity`.
- `created_at` on `SourceRun`; observation timestamps on provenance links.
- All datetimes are naive UTC, created centrally by `app.db.base.utcnow()`.
- Enums are stored as validated strings (`VARCHAR`) for SQLite/PostgreSQL
  portability, not database-native enum types.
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
records. Database foreign keys use `ON DELETE CASCADE`.

## Opportunity — `opportunities`

| Field | Type / rule |
| --- | --- |
| `id` | Integer primary key |
| `canonical_url` | Unique, required string; Milestone 2 deduplication key |
| `title` | Required `VARCHAR(500)` |
| `organization` | Nullable `VARCHAR(250)` |
| `description` | Nullable text |
| `category` | Nullable `VARCHAR(80)`; not hard-coded to the student profile |
| `deadline_at`, `published_at` | Nullable datetimes; deadline is indexed |
| `status` | `open`, `closed`, `cancelled`, `unknown`; default `unknown`, indexed |
| `status_confidence` | `high`, `medium`, `low`; default `low` |
| `first_seen_at`, `last_seen_at` | Required observation datetimes |
| `last_verified_at` | Nullable datetime |
| `created_at`, `updated_at` | Required naive UTC datetimes |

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
duplicate provenance links. An opportunity may link to many sources.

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
values and truncates summaries to 2,000 characters before flushing.

## Repository and transaction rules

- `get_source_by_key()` and `list_enabled_sources()` query the source registry.
- `get_opportunity_by_canonical_url()` performs exact lookup against stored
  canonical URLs only.
- `upsert_opportunity()` conservatively canonicalizes the incoming HTTP(S)
  URL before lookup/insert, returns `(opportunity, created)`, updates repeat
  sightings, preserves stored optional values when incoming values are `None`,
  and creates/updates the matching provenance link. Original `source_url`
  values remain unchanged. Provenance may upgrade from `discovery` to
  `official_verification`, but never downgrades in the other direction. The
  repository performs no fuzzy title matching and no status inference.
- `create_source_run()` and `finish_source_run()` manage operational run data.
- Repositories may flush but never commit or close caller-owned sessions.
  Service/job code owns transaction boundaries; rollback discards uncommitted
  repository writes.
