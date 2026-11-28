"""Provision LangGraph checkpoint tables only from the trusted migration process."""

import argparse
import os
import sys

from langgraph.checkpoint.postgres import PostgresSaver
import psycopg
from psycopg.rows import dict_row
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from agentic_company.secrets import database_url


TABLES = ("checkpoint_migrations", "checkpoints", "checkpoint_blobs", "checkpoint_writes")
ROLE_SCHEMAS = {
    "agentic_company_planner_worker": "checkpoint_planner",
    "agentic_company_advisory_worker": "checkpoint_advisory",
    "agentic_company_patch_model_worker": "checkpoint_patch",
}


def checkpoint_ready(url: str) -> None:
    """Fail closed when the packaged checkpoint schema is not readable/current."""
    if not url.startswith("postgresql"):
        raise RuntimeError("CHECKPOINT_NOT_READY")
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            expected_role = os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE")
            if expected_role and expected_role not in ROLE_SCHEMAS:
                raise RuntimeError("CHECKPOINT_NOT_READY")
            expected_schema = ROLE_SCHEMAS.get(expected_role)
            if expected_schema and connection.execute(text("SELECT current_schema()")).scalar() != expected_schema:
                raise RuntimeError("CHECKPOINT_NOT_READY")
            for table in TABLES:
                if connection.execute(text("SELECT to_regclass(:name)"), {"name": table}).scalar() is None:
                    raise RuntimeError("CHECKPOINT_NOT_READY")
            version = connection.execute(text("SELECT max(v) FROM checkpoint_migrations")).scalar()
            if version is None or version < len(PostgresSaver.MIGRATIONS) - 1:
                raise RuntimeError("CHECKPOINT_NOT_READY")
    except SQLAlchemyError:
        raise RuntimeError("CHECKPOINT_NOT_READY") from None
    finally:
        engine.dispose()


def provision(url: str) -> None:
    """Run the library's versioned schema setup as the migration owner only."""
    if os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE") or not url.startswith("postgresql"):
        raise RuntimeError("CHECKPOINT_PROVISION_DENIED")
    psycopg_url = url.replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(psycopg_url, autocommit=True, prepare_threshold=0,
                         row_factory=dict_row) as connection:
        for schema in ROLE_SCHEMAS.values():
            connection.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
            connection.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
            PostgresSaver(connection).setup()
            found = connection.execute("SELECT max(v) AS v FROM checkpoint_migrations").fetchone()
            if found["v"] is None or found["v"] < len(PostgresSaver.MIGRATIONS) - 1:
                raise RuntimeError("CHECKPOINT_NOT_READY")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("provision", "check"))
    args = parser.parse_args()
    try:
        url = database_url()
        if args.action == "provision":
            provision(url)
        else:
            checkpoint_ready(url)
        print("Checkpoint schema " + args.action + ": PASS")
        return 0
    except (RuntimeError, OSError, SQLAlchemyError):
        print("Checkpoint schema unavailable; inspect migration and role grants.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
