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
        assert database.execute("SELECT version_num FROM alembic_version").fetchone() == ("0001",)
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
