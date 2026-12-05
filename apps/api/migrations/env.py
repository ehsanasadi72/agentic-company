from __future__ import annotations

from agentic_company.secrets import database_url as resolve_database_url
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from agentic_company.schema_metadata import metadata

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)
target_metadata = metadata

def database_url() -> str:
    value = resolve_database_url("")
    if not value:
        raise RuntimeError("DATABASE_URL is required for database migrations")
    return value

def run_migrations_offline() -> None:
    url = database_url()
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"}, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    connectable = create_engine(database_url(), poolclass=NullPool)
    try:
        with connectable.begin() as connection:
            if connection.dialect.name == "postgresql":
                locked = connection.exec_driver_sql("SELECT pg_try_advisory_xact_lock(68441032018)").scalar()
                if not locked:
                    raise RuntimeError("Another Agentic Company schema migration is in progress")
            elif connection.dialect.name == "sqlite":
                # sqlite3 legacy transaction mode does not start a SQL transaction
                # for DDL. Enter one before Alembic runs any revision so a later
                # guard can roll back preceding DDL in the same migration command.
                connection.exec_driver_sql("BEGIN IMMEDIATE")
            context.configure(connection=connection, target_metadata=target_metadata,
                              compare_type=True)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
