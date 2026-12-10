# Initial data model proposal

## Source

- id
- name
- base_url
- source_type: official | aggregator | community | unknown
- acquisition_method: rss | atom | json_api | html | playwright | manual
- category_scope
- poll_interval_hours
- enabled
- terms_url / collection_notes
- last_checked_at
- last_success_at
- failure_count
- created_at / updated_at

## Opportunity

- id
- title
- organisation
- category
- tags
- description
- eligibility_text
- degree_level (nullable)
- eligible_years (nullable)
- eligible_countries (nullable)
- location
- mode: remote | onsite | hybrid | unknown
- published_at (nullable)
- opens_at (nullable)
- deadline_at (nullable)
- deadline_timezone (nullable)
- application_url
- discovery_url
- status: open | upcoming | closed | unknown | unverified
- verification_state: verified | stale | unverified
- first_seen_at
- last_seen_at
- last_verified_at
- fingerprint
- relevance_score (nullable until calculated)
- relevance_reasons (structured JSON)

## SourceRun

- id
- source_id
- started_at
- finished_at
- status: success | partial | failed
- http_status (nullable)
- discovered_count
- created_count
- updated_count
- error_summary (redacted and bounded)

## Important data rules

- Keep original source text / evidence and source URL for auditing.
- A single opportunity may have multiple discovery sources; avoid losing provenance when deduplicating.
- Store timestamps in UTC; keep the source timezone separately when known; display deadlines in Asia/Kolkata by default.
- Do not infer a missing deadline or eligibility requirement.
- Do not overwrite a previously verified value with a lower-confidence value without preserving history.
