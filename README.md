# Student Opportunity Radar

A persistent, automated opportunity aggregator for undergraduate students,
initially focused on first-year Indian B.Tech IT/CSE students. It collects
research internships, open-source programmes, hackathons, scholarships and
similar opportunities from multiple sources into one searchable dashboard.

Current status: **Milestone 2.1 — data-integrity hardening under review.** The
app exposes a `/health` endpoint and includes typed SQLAlchemy models,
transaction-neutral repositories, and Alembic-managed migrations. Collectors,
HTTP fetching, scheduling, and the dashboard have not started (see
`docs/IMPLEMENTATION_PLAN.md`).

## Requirements

- Python 3.12 or newer
- Windows PowerShell or any POSIX shell

## Setup (fresh environment)

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

`requirements-dev.txt` includes the pinned runtime dependencies from
`requirements.txt` plus test tools. For a runtime-only install use
`pip install -r requirements.txt` instead.

On macOS/Linux, activate with `source .venv/bin/activate`.

## Configuration

Copy the example environment file and edit it locally:

```powershell
copy .env.example .env
```

`.env` is git-ignored and must never contain committed secrets. Defaults
are safe for local development (SQLite database, `Asia/Kolkata` display
timezone). Optional integration keys stay empty unless deliberately
configured.

## Database setup

`DATABASE_URL` controls the synchronous SQLAlchemy engine. The default is:

```text
sqlite:///./student_opportunity_radar.db
```

Create or update the schema from the repository root:

```powershell
alembic upgrade head
alembic current
```

Revision `0001` creates `sources`, `opportunities`, `opportunity_sources`, and
`source_runs`; revision `0002` adds integrity constraints, authority metadata,
category/mode/eligibility fields and safe source-history deletion rules. Run
`alembic check` after upgrading to confirm the models and migrations agree.
For a different local database, set `DATABASE_URL` in `.env` or the shell before
running Alembic. Application startup does **not** create tables automatically;
Alembic migrations are the schema authority. Tests use isolated temporary
databases and never modify the development database. SQLite migrations
temporarily disable foreign-key enforcement only while rebuilding tables,
then run `PRAGMA foreign_key_check` and restore enforcement.

## Run the app

```powershell
uvicorn app.main:app --reload
```

Then open:

- Health check: <http://127.0.0.1:8000/health>
- Interactive API docs (development only): <http://127.0.0.1:8000/docs>

## Run tests

```powershell
pytest
```

## Project layout

```
app/                  application package (flat layout)
  main.py             FastAPI entry point and /health
  config.py           typed settings (pydantic-settings)
  logging_config.py   JSON logging with secret redaction
  db/                 declarative base, UTC helper, engine and sessions
  models/             Source, Opportunity, provenance and SourceRun models
  repositories/       transaction-neutral query/upsert/run operations
migrations/           Alembic environment and versioned schema migrations
alembic.ini           Alembic configuration (DATABASE_URL comes from settings)
tests/                pytest suite using isolated temporary SQLite databases
docs/                 canonical plan, data model and ADR
requirements.txt      pinned runtime dependencies
requirements-dev.txt  pinned dev/test dependencies; includes runtime pins
```

## Documentation

- `docs/IMPLEMENTATION_PLAN.md` — milestone plan and acceptance criteria
- `docs/DATA_MODEL.md` — implemented Milestone 2/2.1 schema and update rules
- `docs/MILESTONE-2-1-REMEDIATION.md` — audit dispositions, verification and
  the design-only Milestone 3 secure-fetch requirements
- `docs/ADR-001-architecture.md` — architecture decision record
- `README_FIRST.md` — original starter-pack notes
