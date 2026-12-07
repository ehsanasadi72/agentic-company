"""Rehearse the Task checkpoint schema independently of application startup."""
import os
import sqlite3
import subprocess
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import make_url

from agentic_company.migration_check import verify_schema
from agentic_company.schema_metadata import metadata
from test_native_gate_migrations import migration_database  # noqa: F401


PARENT = "0140_task_native_admissions"
REVISION = "0141_task_native_continuations"
TABLE = "mission_task_native_continuations"


def key():
    return str(uuid4())


def seed_root(conn):
    """Minimal relational fixture at 0140. No application dispatch is implied."""
    def insert(table, **values):
        return conn.execute(metadata.tables[table].insert().values(**values)).inserted_primary_key[0]

    digest = "a" * 64
    workspace = insert("workspaces", name="Upgrade rehearsal", blueprint_id="blank")
    def scoped(table, **values):
        return insert(table, workspace_id=workspace, **values)

    mission = scoped("missions", objective="Verify storage")
    agent = scoped("organization_agents", name="Fixture", role="Reader")
    scoped("mission_contract_revisions", mission_id=mission, revision=1, original_request="Verify storage",
           request_key=key(), source_plan_sha256=digest, contract_sha256=digest, contract_json="{}",
           state="approved", change_summary="Initial", created_by="operator")
    task = scoped("mission_tasks", mission_id=mission, task_key="storage", title="Verify", expected_result="Receipt")
    conv = scoped("conversations", owner_principal_id="operator", request_key=key(), title="Storage")
    msg = scoped("conversation_messages", conversation_id=conv, request_key=key(), sequence=1,
                 author_principal_id="operator", content="Verify storage")
    turn = scoped("conversation_turns", conversation_id=conv, message_id=msg, request_key=key(),
                  state="blocked", blocked_reason="fixture")
    def run():
        return scoped("model_runs", request_key=key(), agent_id=agent, budget_microusd=1, config_snapshot_json="{}")
    root, child = run(), run()
    scoped("mission_task_native_admissions", run_id=root, mission_id=mission, task_id=task, task_version=1,
           task_attempt=1, actor="operator", security_mode="local", agent_id=agent, plan_sha256=digest,
           contract_revision=1, contract_sha256=digest, coverage_sha256=digest, objective_sha256=digest,
           task_content_sha256=digest, conversation_id=conv, turn_id=turn, request_key=key(),
           request_sha256=digest, quote_sha256=digest, prompt_sha256=digest, model_config_sha256=digest,
           skill_pins_sha256=digest, price_revision_id=key(), capacity_revision_id=key(),
           input_token_bound=10, output_token_bound=10, reserved_amount=1, currency="USD")
    return dict(workspace_id=workspace, run_id=child, root_run_id=root, parent_run_version=2,
                request_key=key(), request_sha256=digest, quote_sha256=digest, checkpoint_sha256=digest)


def assert_restored(engine, expected):
    verify_schema(engine)
    table = metadata.tables[TABLE]
    with engine.connect() as conn:
        row = conn.execute(select(table)).mappings().one()
        assert {k: row[k] for k in expected} == expected
        assert conn.scalar(text("select version_num from alembic_version")) == REVISION


def test_0141_upgrade_restore_and_guard(migration_database, tmp_path):
    cfg, engine = migration_database
    command.upgrade(cfg, PARENT)
    with engine.begin() as conn:
        if engine.dialect.name == "sqlite":
            conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        receipt = seed_root(conn)
    command.upgrade(cfg, REVISION)
    engine.dispose()  # Alembic applied DDL through a separate connection.
    schema = inspect(engine)
    assert {tuple(i["column_names"]) for i in schema.get_unique_constraints(TABLE)} == {
        ("root_run_id",), ("workspace_id", "request_key")}
    assert {tuple(i["constrained_columns"]) for i in schema.get_foreign_keys(TABLE)} == {
        ("root_run_id",), ("workspace_id", "root_run_id"), ("workspace_id", "run_id")}
    command.downgrade(cfg, PARENT)
    assert not inspect(engine).has_table(TABLE)
    command.upgrade(cfg, REVISION)
    with engine.begin() as conn:
        conn.execute(metadata.tables[TABLE].insert().values(**receipt))
    with pytest.raises(RuntimeError, match="Refusing to discard native Task continuation history"):
        command.downgrade(cfg, PARENT)
    assert_restored(engine, receipt)

    if engine.dialect.name == "sqlite":
        destination = tmp_path / "restored.sqlite"
        with sqlite3.connect(engine.url.database) as source, sqlite3.connect(destination) as target:
            source.backup(target)
        restored = create_engine(f"sqlite:///{destination}")
        try:
            assert_restored(restored, receipt)
        finally:
            restored.dispose()
    else:
        owner = make_url(os.environ["AGENTIC_COMPANY_TEST_QA_OWNER_URL"])
        name = "native_restore_" + uuid4().hex
        admin = create_engine(owner, isolation_level="AUTOCOMMIT")
        env = {**os.environ, "PGHOST": owner.host, "PGPORT": str(owner.port), "PGUSER": owner.username,
               "PGPASSWORD": owner.password}
        backup = tmp_path / "snapshot.dump"
        with admin.connect() as conn:
            conn.exec_driver_sql(f"CREATE DATABASE {name}")
            try:
                subprocess.run(["pg_dump", "-Fc", "-f", str(backup), engine.url.database], env=env, check=True)
                subprocess.run(["pg_restore", "--exit-on-error", "-d", name, str(backup)], env=env, check=True)
                restored = create_engine(owner.set(database=name))
                try:
                    assert_restored(restored, receipt)
                finally:
                    restored.dispose()
            finally:
                conn.exec_driver_sql(f"DROP DATABASE {name}")
        admin.dispose()


@pytest.mark.skipif(not os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL"), reason="Restricted PostgreSQL login required")
def test_0141_restricted_role_access():
    for role, expected in (("MODEL", (True, False, False, False)), ("API", (True, True, False, False))):
        engine = create_engine(os.environ[f"AGENTIC_COMPANY_TEST_DB_{role}_URL"])
        try:
            with engine.connect() as conn:
                privileges = tuple(conn.scalar(text("SELECT has_table_privilege(current_user, :tbl, :mode)"),
                    {"tbl": TABLE, "mode": mode}) for mode in ("SELECT", "INSERT", "UPDATE", "DELETE"))
                assert privileges == expected
                if role == "MODEL":
                    for table in ("mission_tasks", "mission_contract_revisions"):
                        assert not conn.scalar(text("SELECT has_any_column_privilege(current_user, :tbl, 'SELECT')"),
                                               {"tbl": table})
        finally:
            engine.dispose()
