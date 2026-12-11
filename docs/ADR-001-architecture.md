# ADR-001 — Architecture decisions

Status: accepted (Milestone 0, approved by project owner)
Date: 2026-10-12

This record captures the decisions made during Milestone 0 (repository
inspection and design freeze). It complements `docs/IMPLEMENTATION_PLAN.md`
and `docs/DATA_MODEL.md`, which remain the canonical planning documents.

## Context

Student Opportunity Radar is a persistent, automated opportunity aggregator
for undergraduate students, initially focused on first-year Indian B.Tech
IT/CSE students. It must keep collecting data after the development agent
(Cline) is no longer available. The repository began as a documentation and
configuration starter pack with no application code.

## Decisions

### D1 — Runtime stack (approved as proposed)

- Python 3.12+ (verified locally: Python 3.12.2, pip 26.3).
- FastAPI for HTTP routes, served by **uvicorn**.
- **Jinja2** server-rendered templates with small **HTMX** interactions and
  ordinary CSS. No React/Next.js or separate frontend build system.
- **SQLAlchemy 2.x** ORM with **Alembic** migrations.
- **SQLite** for local development and tests; **PostgreSQL** for hosted
  deployment.
- **Pydantic v2** schemas and **pydantic-settings** for typed settings.
- `httpx` for HTTP, `feedparser` for RSS/Atom, BeautifulSoup for HTML.
- Playwright Python only for permitted JavaScript-rendered sources that
  cannot be collected otherwise.
- `pytest` for tests.
- GitHub Actions scheduled workflow as the first hosted scheduler, with a
  persistent hosted PostgreSQL database.

Rationale: deliberately simple, mature, free/OSS components; no paid
services; everything runs from ordinary Python commands without an agent.

Consequences: `uvicorn`, `jinja2` and `pydantic-settings` are explicit
dependencies even though earlier drafts did not list them by name.
`python-multipart` will be added when form POST endpoints arrive (manual
URL ingestion, Milestone 3). `psycopg[binary]` will be added for PostgreSQL
at deployment time (Milestone 7).

### D2 — Dependency management

Use pinned `requirements.txt` (runtime) and `requirements-dev.txt`
(development/test). No `pyproject.toml` packaging for now.

Rationale: simplest reproducible installs for the project owner; versions
are pinned after a real install so the documented commands are verified.

### D3 — Project layout

Flat `app/` package at the repository root (not a `src/` layout). Tests in
`tests/`. The scheduled collection entry point will be
`python -m app.jobs.run_all` (Milestone 7), which the flat layout supports
directly.

### D4 — Configuration

Typed settings via `pydantic-settings` `BaseSettings`, loaded from
environment variables and a local `.env` file. `.env` is git-ignored;
`.env.example` documents keys with placeholders only. A cached
`get_settings()` accessor provides one settings object per process.
Secrets are never committed and are redacted from logs.

### D5 — Logging

Standard-library `logging` with a JSON-lines formatter (structured logging)
and redaction of secret-looking values: `key=value` / `key: value` pairs
whose key looks secret (api key, secret, token, password, authorization,
cookie, credential) and credentials embedded in URLs
(`scheme://user:password@host`). No third-party logging dependency.

### D6 — Database portability rules

- Use portable SQLAlchemy types (generic `JSON`, not PostgreSQL-specific
  `JSONB`) so Alembic migrations run on both SQLite and PostgreSQL.
- Store timestamps in UTC (naive UTC columns; SQLite drops tzinfo). Keep a
  source timezone string separately when known.
- Display deadlines in `Asia/Kolkata` by default (configurable).
- Unknown dates and eligibility stay `null`/`unknown`; never inferred.


### D7 — Single-user MVP without authentication

The MVP is single-user with no login system. Saved/bookmarked opportunities
are one global list. Consequence: a publicly reachable deployment would let
any visitor read and modify bookmarks, so early deployments must be private
or accept this limitation. Authentication is out of scope for the MVP.

### D8 — Documentation locations

`docs/` and `.cline/` are the canonical documentation locations. Duplicate
root-level copies of plan/model/skill files are kept for now (owner
decision) but must not be treated as canonical.

### D9 — Source collection strategy

Acquisition preference order: RSS/Atom → official JSON APIs → stable HTML
listings → JavaScript-rendered pages only when necessary and permitted →
manual URL submission fallback. Start with 5–10 individually verified
sources, each with name, URL, method, trust level, scope and poll interval.
Verify feed availability, terms and robots rules before enabling a source.
Bounded paths, page limits, timeouts, response-size limits, per-host
throttling and a descriptive User-Agent are mandatory. SSRF protections
(private/link-local/metadata ranges, redirect re-checks) land with the
first fetcher in Milestone 3, not later. The detailed shared-fetch threat
  model (DNS pinning, proxy/redirect controls, timeouts and byte budgets) is
  recorded in `docs/MILESTONE-2-1-REMEDIATION.md`; canonical URL normalization
  is not an SSRF defense.

### D10 — Scheduling and independence from Cline

Collection runs as a plain Python module command, headless, configured by
environment variables, idempotent, continuing past isolated source
failures and exiting non-zero on systemic failure. The first hosted
scheduler is a GitHub Actions cron workflow; the production database is
hosted PostgreSQL so data survives runner/container restarts. Known
caveats accepted: GitHub cron can be delayed and scheduled workflows can
auto-disable after prolonged repository inactivity; a `workflow_dispatch`
manual trigger will be provided.

### D11 — Hosting decisions deferred

Choice of free hosted PostgreSQL provider and web host is deferred to
Milestone 7. Candidates: Neon/Supabase/Render Postgres and
Render/Fly.io/Railway web hosting. No paid services without approval.

### D12 — No LLM in the runtime path

Deterministic rules for dates, URLs, deduplication, status and ranking.
Any future LLM enrichment is optional, disabled unless configured, and
never required for the system to be useful.

## Verification performed in Milestone 0

- Repository root confirmed; all existing files inspected.
- Python 3.12.2, pip 26.3, git 2.56.0, Node 26.13.1 verified.
- FastAPI/Jinja2/Pydantic v2 and SQLAlchemy 2.x compatibility checked
  against current official documentation (Context7).
- Git repository initialised by owner; remote `origin` verified:
  `https://github.com/Devesh-TheTechGuy/Student_opportunity_radar.git`.
