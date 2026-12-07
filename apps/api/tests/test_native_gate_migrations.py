"""Rehearse the native Run and Task-document schema boundaries in disposable databases."""

from pathlib import Path
import os
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from agentic_company.migration_check import verify_schema


@pytest.fixture
def migration_database(tmp_path, monkeypatch):
    owner_url = os.getenv("AGENTIC_COMPANY_TEST_QA_OWNER_URL")
    owner = None
    if owner_url:
        owner_url = make_url(owner_url)
        assert owner_url.get_backend_name() == "postgresql" and owner_url.host == "127.0.0.1"
        name = f"native_migration_{uuid4().hex}"
        owner = create_engine(owner_url, isolation_level="AUTOCOMMIT")
        with owner.connect() as connection:
            connection.exec_driver_sql(f"CREATE DATABASE {name}")
        url = owner_url.set(database=name)
    else:
        url = make_url(f"sqlite:///{tmp_path / 'native-migration.db'}")
    monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    engine = create_engine(url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    try:
        yield config, engine
    finally:
        engine.dispose()
        if owner is not None:
            try:
                with owner.connect() as connection:
                    connection.exec_driver_sql(f"DROP DATABASE {name}")
            finally:
                owner.dispose()


def model_outcomes_available(engine):
    assert "mission_plan_model_outcomes" in inspect(engine).get_view_names()
    with engine.connect() as connection:
        connection.execute(text("SELECT * FROM mission_plan_model_outcomes LIMIT 0"))


def existing_workspace(engine):
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO workspaces (id, name, description, blueprint_id, created_at) "
            "VALUES ('legacy', 'Migration fixture', '', 'blank', CURRENT_TIMESTAMP)"
        ))


def workspace_preserved(engine):
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT name FROM workspaces WHERE id = 'legacy'")) == "Migration fixture"


def test_work_policy_preserves_populated_schema_and_queryable_outcome_view(migration_database):
    config, engine = migration_database
    command.upgrade(config, "browser_session_inventory")
    existing_workspace(engine)
    model_outcomes_available(engine)
    command.upgrade(config, "native_work_policy")
    model_outcomes_available(engine)
    ws_check = inspect(engine).get_check_constraints("model_runs")
    assert "ck_model_run_native_policy_pair" in {check["name"] for check in ws_check}
    workspace_preserved(engine)
    command.downgrade(config, "browser_session_inventory")
    model_outcomes_available(engine)
    workspace_preserved(engine)
    assert "native_policy_json" not in {column["name"] for column in inspect(engine).get_columns("model_runs")}


def test_decision_pause_and_continuation_revisions_round_trip(migration_database):
    config, engine = migration_database
    command.upgrade(config, "mission_contracts_and_documents")
    existing_workspace(engine)
    command.upgrade(config, "native_decisions")
    assert "native_decisions" in inspect(engine).get_table_names()
    command.upgrade(config, "model_run_pause_control")
    assert "stop_requested" in {column["name"] for column in inspect(engine).get_columns("model_runs")}
    command.upgrade(config, "native_run_continuations")
    scoped = {tuple(fk["constrained_columns"]): (
        fk["referred_table"], tuple(fk["referred_columns"])
    ) for fk in inspect(engine).get_foreign_keys("model_runs")}
    assert scoped[("workspace_id", "resume_from_run_id")] == ("model_runs", ("workspace_id", "id"))
    model_outcomes_available(engine)
    command.downgrade(config, "mission_contracts_and_documents")
    assert "native_decisions" not in inspect(engine).get_table_names()
    assert "resume_from_run_id" not in {column["name"] for column in inspect(engine).get_columns("model_runs")}
    model_outcomes_available(engine)
    workspace_preserved(engine)


def test_document_return_upgrade_preserves_existing_workspace_and_exact_constraints(migration_database):
    config, engine = migration_database
    command.upgrade(config, "0138_routine_outputs")
    existing_workspace(engine)
    command.upgrade(config, "0139_task_document_returns")
    table = "mission_task_document_returns"
    schema = inspect(engine)
    if engine.dialect.name == "sqlite":
        # SQLite records table constraints as generated autoindexes.
        with engine.connect() as connection:
            index_names = connection.scalars(text(
                "SELECT name FROM pragma_index_list(:table) WHERE origin = 'u'"
            ), {"table": table}).all()
            unique_columns = {
                tuple(connection.scalars(text("SELECT name FROM pragma_index_info(:idx) ORDER BY seqno"),
                                         {"idx": name}).all())
                for name in index_names
            }
    else:
        unique_columns = {tuple(row["column_names"]) for row in schema.get_unique_constraints(table)}
    assert unique_columns == {("workspace_id", "request_key"), ("workspace_id", "collaboration_id", "generation")}
    refs = {row["referred_table"]: tuple(row["constrained_columns"]) for row in schema.get_foreign_keys(table)}
    assert refs == {
        "mission_task_interactions": ("workspace_id", "mission_id", "parent_task_id", "child_task_id",
                                      "collaboration_id"),
        "mission_document_reviews": ("workspace_id", "output_id", "review_version"),
    }
    assert {row["name"] for row in schema.get_check_constraints(table)} == {"ck_task_doc_return_versions"}
    command.upgrade(config, "head")
    verify_schema(engine)
    command.downgrade(config, "0138_routine_outputs")
    assert not inspect(engine).has_table(table)
    workspace_preserved(engine)


def test_agent_history_backfills_only_actual_current_generation(migration_database):
    config, engine = migration_database
    command.upgrade(config, "0118_task_context_packets")
    existing_workspace(engine)
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO organization_agents "
            "(id, workspace_id, name, role, capabilities_json, skill_ids_json, enabled, version, created_at) "
            "VALUES ('legacy-agent', 'legacy', 'Researcher', 'Reviewer', '[]', '[]', TRUE, 3, CURRENT_TIMESTAMP)"
        ))
    command.upgrade(config, "0119_agent_profile_revisions")
    with engine.connect() as connection:
        rows = connection.execute(text(
            "SELECT agent_id, profile_version, created_by, reason, content_json "
            "FROM agent_profile_revisions"
        )).all()
        assert len(rows) == 1
        snapshot = rows[0]
        assert tuple(snapshot[:4]) == ("legacy-agent", 3, None, "baseline")
        assert '"role":"Reviewer"' in snapshot.content_json
    with pytest.raises(RuntimeError, match="Cannot discard recorded immutable Agent profile history"):
        command.downgrade(config, "0118_task_context_packets")
    workspace_preserved(engine)


def test_native_task_admission_upgrade_preserves_workspace_and_prior_document_schema(migration_database):
    config, engine = migration_database
    command.upgrade(config, "0139_task_document_returns")
    existing_workspace(engine)
    table = "mission_task_native_admissions"
    assert not inspect(engine).has_table(table)

    command.upgrade(config, "0140_task_native_admissions")
    workspace_preserved(engine)
    schema = inspect(engine)
    assert schema.get_pk_constraint(table)["constrained_columns"] == ["run_id"]
    assert {row["name"] for row in schema.get_check_constraints(table)} == {
        "ck_native_task_generations", "ck_native_task_reservation",
        "ck_native_task_security_mode", "ck_native_task_parent_pin",
    }
    assert {row["name"]: tuple(row["constrained_columns"]) for row in schema.get_foreign_keys(table)} == {
        "fk_native_task_scope": ("workspace_id", "mission_id", "task_id"),
        "fk_native_task_contract": ("workspace_id", "mission_id", "contract_revision"),
        "fk_native_task_run": ("workspace_id", "run_id"),
        "fk_native_task_turn": ("workspace_id", "turn_id"),
        "fk_native_task_conversation": ("workspace_id", "conversation_id"),
        "fk_native_task_delegation": ("workspace_id", "mission_id", "parent_task_id", "task_id", "collaboration_id"),
    }
    assert {tuple(row["column_names"]) for row in schema.get_unique_constraints(table)} == {
        ("workspace_id", "task_id", "task_attempt"), ("workspace_id", "request_key"),
        ("workspace_id", "turn_id"), ("workspace_id", "conversation_id"),
    }
    if engine.dialect.name == "postgresql":
        with engine.connect() as connection:
            assert connection.scalar(text(
                "SELECT NOT EXISTS (SELECT 1 FROM pg_proc p, "
                "LATERAL aclexplode(COALESCE(p.proacl, acldefault('f', p.proowner))) acl WHERE p.oid = "
                "'public.agentic_company_task_native_current(text,text)'::regprocedure "
                "AND acl.grantee = 0 AND acl.privilege_type = 'EXECUTE')"
            ))
    command.upgrade(config, "head")
    verify_schema(engine)
    command.downgrade(config, "0139_task_document_returns")
    workspace_preserved(engine)
    original_schema = inspect(engine)
    assert original_schema.has_table("mission_task_document_returns")
    assert not original_schema.has_table(table)
