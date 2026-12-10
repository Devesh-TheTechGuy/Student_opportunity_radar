# Student Opportunity Radar — implementation plan

## Product goal

Build a persistent, automated opportunity aggregator for undergraduate students, with an initial emphasis on first-year Indian engineering students. Aggregate multiple specialised radars and primary sources into one searchable dashboard. The app must continue collecting data after the Cline agent is no longer available.

## Non-goals for the first release

- No autonomous AI agent running in production.
- No automatic applications, email sending or form submission.
- No scraping behind logins, CAPTCHAs or paywalls.
- No large-scale crawling of arbitrary domains.
- No mobile app, microservices, vector database or complex frontend framework.
- No claim that an opportunity is open or that the user is eligible unless evidence supports it.

## Default stack

- Python 3.12+
- FastAPI
- Jinja2 + HTMX + ordinary CSS
- SQLAlchemy 2.x + Alembic
- SQLite locally; PostgreSQL for hosted use
- Pydantic settings and schemas
- httpx, feedparser, BeautifulSoup
- Playwright Python only for permitted JavaScript-rendered sources that cannot be collected otherwise
- pytest
- GitHub Actions as the initial scheduled runner, with a persistent hosted PostgreSQL database

Do not add a new dependency without documenting the reason and checking current official documentation.

## Milestone 0 — repository inspection and design freeze

Tasks:
1. Confirm the project root and inspect all existing files.
2. Confirm Python version and available package manager.
3. Create/complete this plan and a short architecture decision record.
4. Confirm the first set of source categories and user preferences.
5. Do not write application code yet.

Acceptance:
- Repository root is confirmed.
- Proposed folder layout and runtime architecture are documented.
- No existing files were overwritten.
- User approves the implementation baseline.

## Milestone 1 — project skeleton and configuration

Tasks:
1. Create the Python package and application entry point.
2. Add typed settings loaded from environment variables.
3. Add structured logging with secrets redacted.
4. Add `.env.example`, `.gitignore`, dependency lock/requirements and README run instructions.
5. Add `/health` endpoint.

Acceptance:
- Fresh environment can install dependencies from documented commands.
- App starts locally.
- `/health` returns a successful response.
- No secrets are present in the repository.

## Milestone 2 — database and data contracts

Tasks:
1. Define Source, Opportunity and SourceRun models.
2. Define enums for category, acquisition method, trust level, mode and status.
3. Add provenance and first-seen/last-seen/last-verified fields.
4. Add SQLAlchemy repositories and Alembic initial migration.
5. Add SQLite test database fixtures.

Acceptance:
- Migration creates the schema from an empty database.
- Models validate required fields and permit unknown dates/eligibility.
- Tests cover insert, update, unique constraints and transaction rollback.

## Milestone 3 — source registry and first collectors

Tasks:
1. Add source registry data/config format.
2. Implement RSS/Atom collector.
3. Implement JSON/API collector abstraction.
4. Implement ordinary HTML listing collector using httpx and BeautifulSoup.
5. Add a manual URL ingestion path.
6. Start with 5–10 carefully checked sources, not hundreds.

Acceptance:
- Every source has a name, URL, method, trust level, scope and poll interval.
- Each adapter is tested against saved fixtures; tests do not depend on live websites.
- A failed source is recorded and does not stop unrelated sources.
- Requests have timeouts, size limits and per-host throttling.

## Milestone 4 — normalisation, validation and deduplication

Tasks:
1. Map adapter output to a shared Pydantic OpportunityInput schema.
2. Normalise dates without losing original timezone information.
3. Canonicalise URLs safely.
4. Generate deterministic fingerprints.
5. Deduplicate first by canonical application URL, then by conservative title/organisation/date matching.
6. Preserve better provenance and verified field values during updates.

Acceptance:
- Reprocessing identical fixtures creates no duplicates.
- Similar but distinct opportunities are not incorrectly merged.
- Missing deadline/eligibility remains unknown.
- Date parsing tests cover timezone, date-only, malformed and missing values.

## Milestone 5 — relevance and status rules

Tasks:
1. Add editable profile/preferences configuration.
2. Add categories and tags.
3. Extract eligibility only when explicit evidence exists.
4. Calculate transparent rule-based relevance scores.
5. Derive open/upcoming/closed/unknown and stale/verified states.

Acceptance:
- Each recommendation explains its score/reasons.
- Confirmed eligibility is distinguishable from unknown eligibility.
- Expired opportunities are not displayed as open.
- Failed source checks do not silently turn records into verified-open records.

## Milestone 6 — usable dashboard

Tasks:
1. Build home page with newest and relevant listings.
2. Add search and category/status/location/deadline/eligibility filters.
3. Add opportunity detail page with source provenance and original application URL.
4. Add saved opportunities.
5. Add source health page.
6. Add empty, loading, error and stale-data states.

Acceptance:
- User can find and open an original application page.
- Filters work together and do not hide records incorrectly.
- Unknown and stale data are clearly labelled.
- Layout works at desktop and mobile viewport widths.

## Milestone 7 — scheduling and persistence

Tasks:
1. Implement `python -m app.jobs.run_all`.
2. Make collection idempotent and safe to rerun.
3. Add per-source scheduling and overlap protection.
4. Configure a GitHub Actions scheduled workflow.
5. Configure a persistent hosted PostgreSQL database for deployment.
6. Add job logs, failure summaries and a way to trigger a manual run.

Acceptance:
- A scheduled run works without Cline or VS Code.
- Data survives app/container restarts and CI runner termination.
- A failed source does not abort the whole collection cycle.
- Workflow and secrets are documented.

## Milestone 8 — testing, security and operational readiness

Tasks:
1. Unit tests for all parsers, normalisers, date handling, deduplication and status rules.
2. Integration tests for collection-to-database pipeline.
3. Browser tests for search, filters, details and saved items using Playwright.
4. Add SSRF protections, URL validation, response limits and safe HTML escaping.
5. Add export/backup and recovery instructions.
6. Test empty database, partial source failure and full scheduler run.

Acceptance:
- Test suite passes from documented commands.
- App does not execute scraped content.
- Invalid/private-network URLs are rejected.
- Backups can be restored in a test environment.

## Milestone 9 — deployment and handover

Tasks:
1. Deploy app and persistent database to a user-approved host.
2. Configure production environment variables and scheduled workflow.
3. Run a real end-to-end scheduled collection.
4. Add monitoring for stale sources and failed runs.
5. Document adding/disabling a source, updating selectors, running a backfill and restoring backups.

Acceptance:
- Production dashboard is reachable.
- At least one unattended scheduled run has completed and inserted/updated data.
- No Cline session is needed for ongoing operation.
- User has the source registry, deployment instructions and recovery steps.

## Required operating procedure for Cline

- Do one milestone per request.
- Before editing, state the milestone, acceptance criteria and files to be changed.
- Do not automatically proceed after a milestone.
- If a test fails, fix it before continuing.
- If implementation differs from the plan, stop and explain the reason.
- Report only tests actually run.
