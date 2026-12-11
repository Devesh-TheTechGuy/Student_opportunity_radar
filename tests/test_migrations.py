"""Fresh-database Alembic upgrade/downgrade/re-upgrade integration test."""

import os
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TABLES = {
    "sources", "opportunities", "opportunity_sources", "source_runs"
}


def run_alembic(database_url: str, *arguments: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, (
        f"Alembic {' '.join(arguments)} failed\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    return result


def table_names(database: sqlite3.Connection) -> set[str]:
    return {
        row[0]
        for row in database.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }


def test_initial_migration_full_cycle(tmp_path) -> None:
    database_path = tmp_path / "fresh-migration.db"
    database_url = f"sqlite+pysqlite:///{database_path.as_posix()}"
    assert not database_path.exists()

    upgraded = run_alembic(database_url, "upgrade", "head")
    assert "Running upgrade  -> 0001" in upgraded.stderr
    with sqlite3.connect(database_path) as database:
        assert EXPECTED_TABLES <= table_names(database)
        assert database.execute("SELECT version_num FROM alembic_version").fetchone() == ("0002",)
        assert len(database.execute(
            "PRAGMA foreign_key_list(opportunity_sources)"
        ).fetchall()) == 2
        source_sql = database.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'sources'"
        ).fetchone()[0]
        assert "poll_interval_minutes > 0" in source_sql
        assert "consecutive_failures >= 0" in source_sql
        run_sql = database.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'source_runs'"
        ).fetchone()[0]
        for counter in ("seen", "created", "updated", "skipped"):
            assert f"items_{counter} >= 0" in run_sql
        indexes = {
            row[1] for row in database.execute("PRAGMA index_list('opportunities')")
        }
        assert {"ix_opportunities_deadline_at", "ix_opportunities_status"} <= indexes

    downgraded = run_alembic(database_url, "downgrade", "base")
    assert "Running downgrade 0001 ->" in downgraded.stderr
    with sqlite3.connect(database_path) as database:
        assert EXPECTED_TABLES.isdisjoint(table_names(database))

    reupgraded = run_alembic(database_url, "upgrade", "head")
    assert "Running upgrade  -> 0001" in reupgraded.stderr
    with sqlite3.connect(database_path) as database:
        assert EXPECTED_TABLES <= table_names(database)


def test_populated_upgrade_downgrade_preserves_all_related_rows(tmp_path) -> None:
    database_path = tmp_path / "populated-migration.db"
    database_url = f"sqlite+pysqlite:///{database_path.as_posix()}"
    run_alembic(database_url, "upgrade", "0001")
    with sqlite3.connect(database_path) as database:
        database.executescript("""
            INSERT INTO sources (
                id, key, name, homepage_url, collection_method, trust_tier,
                is_enabled, poll_interval_minutes, consecutive_failures,
                created_at, updated_at
            ) VALUES (
                1, 'official', 'Official', 'https://example.edu', 'html',
                'official', 1, 360, 0, '2026-01-01', '2026-01-01'
            );
            INSERT INTO opportunities (
                id, canonical_url, title, status, status_confidence,
                first_seen_at, last_seen_at, created_at, updated_at
            ) VALUES (
                1, 'https://example.edu/p', 'Programme', 'unknown', 'low',
                '2026-01-01', '2026-01-01', '2026-01-01', '2026-01-01'
            );
            INSERT INTO opportunity_sources (
                id, opportunity_id, source_id, source_url, relationship_type,
                first_seen_at, last_seen_at
            ) VALUES (
                1, 1, 1, 'https://example.edu/p', 'discovery',
                '2026-01-01', '2026-01-01'
            );
            INSERT INTO source_runs (
                id, source_id, status, started_at, finished_at, items_seen,
                items_created, items_updated, items_skipped, created_at
            ) VALUES (
                1, 1, 'succeeded', '2026-01-01', '2026-01-01',
                0, 0, 0, 0, '2026-01-01'
            );
        """)

    def assert_populated_and_valid() -> None:
        with sqlite3.connect(database_path) as database:
            for table in EXPECTED_TABLES:
                assert database.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 1
            assert database.execute("PRAGMA foreign_key_check").fetchall() == []

    run_alembic(database_url, "upgrade", "head")
    assert_populated_and_valid()
    with sqlite3.connect(database_path) as database:
        columns = {row[1] for row in database.execute("PRAGMA table_info(opportunities)")}
        assert {
            "mode", "eligibility_text", "authoritative_source_id",
            "authoritative_relationship_type", "authoritative_observed_at",
        } <= columns
        source_fks = database.execute(
            "PRAGMA foreign_key_list(opportunity_sources)"
        ).fetchall()
        assert {row[6].upper() for row in source_fks} == {"CASCADE", "RESTRICT"}
        assert database.execute(
            "SELECT sql FROM sqlite_master WHERE name='sources'"
        ).fetchone()[0].count("CHECK") >= 4

    run_alembic(database_url, "downgrade", "0001")
    assert_populated_and_valid()
    run_alembic(database_url, "upgrade", "head")
    assert_populated_and_valid()
    checked = run_alembic(database_url, "check")
    assert "No new upgrade operations detected" in checked.stdout + checked.stderr
