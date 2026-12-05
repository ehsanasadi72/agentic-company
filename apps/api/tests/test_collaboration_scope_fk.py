"""Collaboration and return references retain exact Workspace, Mission and Task scope."""
from datetime import datetime, timezone
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import MetaData, Table, bindparam, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import (
    CollaborationRequestRow, CollaborationRunRow, MissionRow,
    MissionTaskConsultationRow, TaskDelegationReturnRow, TaskInteractionRow,
)
from migration_test_helpers import LegacyMissionTaskRow, LegacyAgentProfileRow, schema_signature, verify_team_template_boundary_schema
from test_task_parent_scope_fk import database, seed as seed_parents, snapshot as parent_snapshot  # noqa: F401

PARENT = "patch_qa_scope_fk"
HEAD = "collaboration_scope_fk"
CONSTRAINTS = {
    "fk_collaboration_mission_scope", "fk_collaboration_sender_scope",
    "fk_collaboration_recipient_scope", "fk_collaboration_parent_scope",
    "fk_collaboration_run_request_scope", "fk_task_consultation_request_scope",
    "fk_task_consultation_task_scope", "fk_task_interaction_request_scope",
    "fk_task_return_interaction_scope",
}
MODELS = (CollaborationRequestRow, CollaborationRunRow, LegacyMissionTaskRow,
          MissionTaskConsultationRow, TaskInteractionRow, TaskDelegationReturnRow)
CASES = ("request_mission", "sender", "recipient", "parent", "run", "consult_request",
         "consult_task", "interaction_request", "return_parent", "return_child", "missing_child")


@pytest.fixture
def collaboration_database(database):
    command.upgrade(database.config, PARENT)
    return database


def seed(engine):
    ids = seed_parents(engine)
    with Session(engine, expire_on_commit=False) as session:
        recipient = LegacyAgentProfileRow(workspace_id=ids["workspace_a"], name="Specialist", role="Fixture")
        other_agent = LegacyAgentProfileRow(workspace_id=ids["workspace_b"], name="Specialist", role="Fixture")
        other_mission = MissionRow(workspace_id=ids["workspace_a"], objective="Other synthetic Mission")
        session.add_all([recipient, other_agent, other_mission])
        session.flush()

        def request(workspace, mission, sender, target, key, *, parent=None, kind="consult"):
            row = CollaborationRequestRow(workspace_id=workspace, mission_id=mission, parent_id=parent,
                from_agent_id=sender, to_agent_id=target, kind=kind, request_key=key,
                purpose="Synthetic private marker", expected_result="Synthetic evidence")
            session.add(row)
            session.flush()
            return row.id

        wid, mid = ids["workspace_a"], ids["mission_a"]
        root = request(wid, None, ids["agent_a"], recipient.id, "root")
        nested = request(wid, None, recipient.id, ids["agent_a"], "nested", parent=root)
        consult = request(wid, mid, ids["agent_a"], recipient.id, "consult")
        delegate = request(wid, mid, ids["agent_a"], recipient.id, "delegate", kind="delegate")
        unbound = request(wid, None, ids["agent_a"], recipient.id, "unbound")
        foreign = request(ids["workspace_b"], None, ids["agent_b"], other_agent.id, "foreign")
        child = LegacyMissionTaskRow(workspace_id=wid, mission_id=mid, task_key="child",
                               title="Child", expected_result="Synthetic evidence")
        alt = LegacyMissionTaskRow(workspace_id=wid, mission_id=mid, task_key="alt",
                             title="Alternate", expected_result="Synthetic evidence")
        session.add_all([child, alt])
        session.flush()
        consultation_id = str(uuid4())
        consultations = Table(MissionTaskConsultationRow.__tablename__, MetaData(), autoload_with=session.connection())
        session.execute(consultations.insert().values(id=consultation_id, workspace_id=wid, mission_id=mid,
            task_id=ids["bound"], collaboration_id=consult, state="waiting", created_at=datetime.now(timezone.utc)))
        session.add_all([CollaborationRunRow(workspace_id=wid, collaboration_id=consult),
                         TaskInteractionRow(workspace_id=wid, mission_id=mid, collaboration_id=delegate,
                            task_id=ids["bound"], child_task_id=child.id, expected_owner_agent_id=ids["agent_a"],
                            state="returned")])
        session.flush()
        session.add(TaskDelegationReturnRow(workspace_id=wid, mission_id=mid,
            collaboration_id=delegate, parent_task_id=ids["bound"], child_task_id=child.id,
            child_owner_agent_id=recipient.id, child_review_version=2, evidence_ref_id=str(uuid4()),
            evidence_sha256="a" * 64, receipt_sha256="b" * 64))
        session.commit()
        return {**ids, "nested": nested, "consult": consult, "delegate": delegate, "foreign": foreign,
                "unbound": unbound, "other_mission": other_mission.id, "consultation": consultation_id, "alt": alt.id}


def mutation(case, ids):
    targets = {
        "request_mission": ("collaboration_requests", "id", "delegate", "mission_id", ids["mission_b"]),
        "sender": ("collaboration_requests", "id", "consult", "from_agent_id", ids["agent_b"]),
        "recipient": ("collaboration_requests", "id", "consult", "to_agent_id", str(uuid4())),
        "parent": ("collaboration_requests", "id", "nested", "parent_id", ids["foreign"]),
        "run": ("collaboration_runs", "collaboration_id", "consult", "workspace_id", ids["workspace_b"]),
        "consult_request": ("mission_task_consultations", "id", "consultation", "collaboration_id", ids["unbound"]),
        "consult_task": ("mission_task_consultations", "id", "consultation", "task_id", ids["standalone"]),
        "interaction_request": ("collaboration_requests", "id", "delegate", "mission_id", ids["other_mission"]),
        "return_parent": ("mission_task_delegation_returns", "collaboration_id", "delegate", "parent_task_id", ids["alt"]),
        "return_child": ("mission_task_delegation_returns", "collaboration_id", "delegate", "child_task_id", ids["alt"]),
        "missing_child": ("mission_task_interactions", "collaboration_id", "delegate", "child_task_id", None),
    }
    table, key, row, column, value = targets[case]
    return text(f"UPDATE {table} SET {column}=:value WHERE {key}=:row"), {"value": value, "row": ids[row]}


def snapshot(engine):
    result = parent_snapshot(engine)
    with engine.connect() as connection:
        for model in MODELS:
            table = Table(model.__tablename__, MetaData(), autoload_with=connection)
            result[model.__tablename__] = connection.execute(select(table).order_by(*table.primary_key.columns)).all()
    return result


@pytest.mark.parametrize('case', CASES)
def test_collaboration_scope_preflight_refuses_invalid_rows_before_any_ddl(collaboration_database, case):
    db = collaboration_database
    ids = seed(db.engine)
    with db.engine.begin() as connection:
        connection.execute(*mutation(case, ids))
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='Collaboration scope audit failed') as error:
        command.upgrade(db.config, HEAD)
    assert 'private marker' not in str(error.value)
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == PARENT


def test_collaboration_scope_constraints_preserve_evidence_and_refuse_mismatched_targets(collaboration_database):
    db = collaboration_database
    ids = seed(db.engine)
    before = snapshot(db.engine)
    command.upgrade(db.config, HEAD)
    command.upgrade(db.config, HEAD)
    assert snapshot(db.engine) == before
    verify_team_template_boundary_schema(db.engine)
    inspector = inspect(db.engine)
    assert CONSTRAINTS <= {fk['name'] for model in MODELS for fk in inspector.get_foreign_keys(model.__tablename__)}
    with db.engine.connect() as connection:
        if connection.dialect.name == 'sqlite':
            connection.exec_driver_sql('PRAGMA foreign_keys=ON'); connection.commit()
        with connection.begin():
            for case in CASES:
                with pytest.raises(IntegrityError) as error:
                    with connection.begin_nested():
                        connection.execute(*mutation(case, ids))
                if connection.dialect.name == 'postgresql':
                    assert error.value.orig.sqlstate == '23503'
            with pytest.raises(IntegrityError):
                with connection.begin_nested():
                    connection.execute(text("DELETE FROM collaboration_requests WHERE id=:id"), {"id": ids["consult"]})
        if connection.dialect.name == 'postgresql':
            checked = connection.execute(text('SELECT conname,convalidated FROM pg_constraint WHERE conname IN :names')
                .bindparams(bindparam('names', expanding=True)), {'names': sorted(CONSTRAINTS)}).all()
            assert len(checked) == 9 and all(valid for _, valid in checked)
    assert snapshot(db.engine) == before


def test_collaboration_scope_empty_roundtrip_and_populated_downgrade_guard(collaboration_database):
    db = collaboration_database
    schema = schema_signature(db.engine)
    command.upgrade(db.config, HEAD)
    command.downgrade(db.config, PARENT)
    assert schema_signature(db.engine) == schema
    command.upgrade(db.config, HEAD)
    seed(db.engine)
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='application data exists'):
        command.downgrade(db.config, 'base')
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == HEAD
