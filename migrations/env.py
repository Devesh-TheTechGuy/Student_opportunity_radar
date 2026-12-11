"""Alembic environment using the application's typed database settings."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool

from app.config import get_settings
from app.db.base import Base
from app.db.session import create_engine_from_url
from app import models  # noqa: F401  (register all mapped tables)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Percent signs in passwords must be escaped for ConfigParser interpolation.
database_url = get_settings().database_url
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine_from_url(database_url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        is_sqlite = connection.dialect.name == "sqlite"
        command = getattr(config.cmd_opts, "cmd", None)
        if isinstance(command, (list, tuple)):
            command = command[0] if command else None
        command = getattr(command, "__name__", command)
        is_schema_migration = command in {"upgrade", "downgrade"}
        manage_sqlite_fks = is_sqlite and is_schema_migration
        if manage_sqlite_fks:
            # PRAGMA foreign_keys is a no-op inside a SQLite transaction.
            connection = connection.execution_options(isolation_level="AUTOCOMMIT")
            # SQLite table rebuilds drop the old parent table. With FKs active,
            # that can cascade into provenance/run history. Disable enforcement
            # only for the migration, then validate every row explicitly.
            connection.rollback()
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            if connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one():
                raise RuntimeError("SQLite foreign keys could not be disabled for migration")
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=True,
        )
        try:
            with context.begin_transaction():
                context.run_migrations()
            if manage_sqlite_fks:
                violations = connection.exec_driver_sql(
                    "PRAGMA foreign_key_check"
                ).fetchall()
                if violations:
                    raise RuntimeError(
                        f"Migration left {len(violations)} foreign-key violations"
                    )
        finally:
            if manage_sqlite_fks:
                connection.rollback()
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
