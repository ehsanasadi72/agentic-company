"""Ensure model configuration and Plan answers stay in their Workspace."""

from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import MetaData, Table, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from migration_test_helpers import LegacyWorkspaceRow, schema_signature
from agentic_company.db import MissionRow, ModelBudgetRow, ModelConnectionRow
from agentic_company.ux_models import PlanClarificationRow
from test_task_parent_scope_fk import database  # noqa: F401

PARENT = "private_record_workspace_scope"
HEAD = "model_plan_scope_fk"
MODELS = (ModelBudgetRow, ModelConnectionRow, PlanClarificationRow)
MUTATIONS = {
    "budget_orphan": "UPDATE model_budgets SET workspace_id=:missing WHERE workspace_id=:home",
    "connection_orphan": "UPDATE model_connections SET workspace_id=:missing WHERE id=:connection",
    "answer_wrong_workspace": "UPDATE plan_clarifications SET mission_id=:foreign_mission WHERE id=:clarification",
    "answer_missing_mission": "UPDATE plan_clarifications SET mission_id=:missing WHERE id=:clarification",
}


@pytest.fixture
def populated(database):
    command.upgrade(database.config, PARENT)
    with Session(database.engine, expire_on_commit=False) as session:
        home = LegacyWorkspaceRow(name="Home", blueprint_id="blank")
        foreign = LegacyWorkspaceRow(name="Other", blueprint_id="blank")
        session.add_all([home, foreign])
        session.flush()
        local_mission = MissionRow(workspace_id=home.id, objective="Local plan")
        foreign_mission = MissionRow(workspace_id=foreign.id, objective="Other plan")
        session.add_all([local_mission, foreign_mission])
        session.flush()
        connection = ModelConnectionRow(workspace_id=home.id, request_key=str(uuid4()), name="Fixture",
                                        provider_kind="openai_compatible", transport="chat_completions",
                                        base_url="https://example.invalid/v1", credential_envelope="fixture")
        budget = Table(ModelBudgetRow.__tablename__, MetaData(), autoload_with=session.connection())
        session.execute(budget.insert().values(workspace_id=home.id, limit_microusd=100,
                                             reserved_microusd=10, spent_microusd=20, version=1))
        clarification = PlanClarificationRow(id=str(uuid4()), workspace_id=home.id, mission_id=local_mission.id,
                                            plan_sha256="a" * 64, question_index=0, version=1, answer="Keep this",
                                            created_at=1)
        session.add_all([connection, clarification])
        session.commit()
        return database, {"home": home.id, "foreign_mission": foreign_mission.id, "connection": connection.id,
                          "clarification": clarification.id, "missing": str(uuid4())}


def snapshot(engine):
    with engine.connect() as connection:
        tables = [Table(model.__tablename__, MetaData(), autoload_with=connection) for model in MODELS]
        return {table.name: connection.execute(select(table).order_by(*table.primary_key.columns)).all()
                for table in tables}


@pytest.mark.parametrize("mutation", MUTATIONS.values(), ids=MUTATIONS.keys())
def test_preflight_rejects_model_and_plan_scope_drift_before_ddl(populated, mutation):
    database, ids = populated
    with database.engine.begin() as connection:
        connection.execute(text(mutation), ids)
    stored = snapshot(database.engine)
    before = schema_signature(database.engine)
    with pytest.raises(RuntimeError, match="Model and Plan scope audit failed"):
        command.upgrade(database.config, HEAD)
    assert snapshot(database.engine) == stored and schema_signature(database.engine) == before
    with database.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == PARENT


def test_valid_registry_and_plan_rows_are_preserved_and_confined(populated):
    database, ids = populated
    stored = snapshot(database.engine)
    command.upgrade(database.config, HEAD)
    assert snapshot(database.engine) == stored
    with database.engine.connect() as connection:
        if connection.dialect.name == "sqlite":
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
        for mutation in MUTATIONS.values():
            with pytest.raises(IntegrityError), connection.begin():
                connection.execute(text(mutation), ids)
        if connection.dialect.name == "postgresql":
            validated = set(connection.exec_driver_sql(
                "SELECT conname FROM pg_constraint WHERE contype='f' AND convalidated"
            ).scalars())
            assert {"fk_model_connection_workspace", "fk_model_budget_workspace",
                    "fk_plan_clarification_mission_scope"} <= validated
    before = schema_signature(database.engine)
    with pytest.raises(RuntimeError, match="application data exists"):
        command.downgrade(database.config, PARENT)
    assert snapshot(database.engine) == stored and schema_signature(database.engine) == before
