"""Patch targets and static QA evidence stay within the recorded execution scope."""
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import bindparam, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import GitWorktreeRow, MissionRow, QAAuditRow
from migration_test_helpers import LegacyMissionPatchDraftRow, schema_signature, verify_team_template_boundary_schema
from test_mission_lifecycle_scope_fk import seed as seed_execution, snapshot as execution_snapshot
from test_task_parent_scope_fk import database  # noqa: F401

PARENT = "mission_lifecycle_scope_fk"
HEAD = "patch_qa_scope_fk"
CONSTRAINTS = {"fk_patch_draft_mission_scope", "fk_patch_draft_worktree_scope", "fk_static_qa_execution_target_scope"}
MODELS = (LegacyMissionPatchDraftRow, QAAuditRow)
CASES = ("patch_mission_orphan", "patch_mission_cross", "patch_worktree_orphan", "patch_worktree_cross",
         "qa_execution_orphan", "qa_workspace_cross", "qa_other_mission", "qa_other_worktree")


@pytest.fixture
def patch_database(database):
    command.upgrade(database.config, PARENT)
    return database


def seed(engine):
    ids = seed_execution(engine)
    with Session(engine, expire_on_commit=False) as session:
        other = MissionRow(workspace_id=ids["workspace_a"], objective="Another Mission in the same Workspace")
        worktree = GitWorktreeRow(workspace_id=ids["workspace_a"], checkout_id=ids["checkout_a"],
                                 task_label="other-fixture", branch="fixture/other")
        patch = LegacyMissionPatchDraftRow(workspace_id=ids["workspace_a"], mission_id=ids["mission_a"],
                                     worktree_id=ids["worktree_a"], file_path="README.md",
                                     instruction="Synthetic private marker", plan_sha256=ids["plan_hash"])
        audit = QAAuditRow(execution_id=ids["execution"], workspace_id=ids["workspace_a"],
                           mission_id=ids["mission_a"], worktree_id=ids["worktree_a"],
                           plan_sha256=ids["plan_hash"], file_path="README.md", applied_sha256="a" * 64)
        session.add_all([other, worktree, patch, audit])
        session.commit()
        return {**ids, "patch": patch.id, "other_mission": other.id, "other_worktree": worktree.id}


def mutation(case, ids):
    targets = {
        "patch_mission_orphan": ("mission_id", str(uuid4())),
        "patch_mission_cross": ("mission_id", ids["mission_b"]),
        "patch_worktree_orphan": ("worktree_id", str(uuid4())),
        "patch_worktree_cross": ("worktree_id", ids["worktree_b"]),
        "qa_execution_orphan": ("execution_id", str(uuid4())),
        "qa_workspace_cross": ("workspace_id", ids["workspace_b"]),
        "qa_other_mission": ("mission_id", ids["other_mission"]),
        "qa_other_worktree": ("worktree_id", ids["other_worktree"]),
    }
    column, value = targets[case]
    if case.startswith("patch_"):
        table, key, row = "mission_patch_drafts", "id", ids["patch"]
    else:
        table, key, row = "qa_static_audits", "execution_id", ids["execution"]
    return text(f"UPDATE {table} SET {column}=:value WHERE {key}=:row"), {"value": value, "row": row}


def snapshot(engine):
    result = execution_snapshot(engine)
    with engine.connect() as connection:
        for model in MODELS:
            result[model.__tablename__] = connection.execute(select(model.__table__)
                .order_by(*model.__table__.primary_key.columns)).all()
    return result


@pytest.mark.parametrize('case', CASES)
def test_patch_qa_preflight_refuses_invalid_rows_before_any_ddl(patch_database, case):
    db = patch_database
    ids = seed(db.engine)
    with db.engine.begin() as connection:
        connection.execute(*mutation(case, ids))
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='Patch and QA scope audit failed') as error:
        command.upgrade(db.config, HEAD)
    assert 'private marker' not in str(error.value)
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == PARENT


def test_patch_qa_constraints_preserve_evidence_and_refuse_mismatched_targets(patch_database):
    db = patch_database
    ids = seed(db.engine)
    before = snapshot(db.engine)
    command.upgrade(db.config, HEAD)
    command.upgrade(db.config, HEAD)
    assert snapshot(db.engine) == before
    verify_team_template_boundary_schema(db.engine)
    inspector = inspect(db.engine)
    assert CONSTRAINTS <= {fk['name'] for model in MODELS for fk in inspector.get_foreign_keys(model.__tablename__)}
    assert any(row['name'] == 'uq_execution_target_scope' and
               row['column_names'] == ['workspace_id', 'mission_id', 'worktree_id', 'id']
               for row in inspector.get_unique_constraints('mission_executions'))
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
                    connection.execute(text("DELETE FROM mission_executions WHERE id=:id"), {"id": ids["execution"]})
        if connection.dialect.name == 'postgresql':
            checked = connection.execute(text('SELECT conname,convalidated FROM pg_constraint WHERE conname IN :names')
                .bindparams(bindparam('names', expanding=True)), {'names': sorted(CONSTRAINTS)}).all()
            assert len(checked) == 3 and all(valid for _, valid in checked)
    assert snapshot(db.engine) == before


def test_patch_qa_empty_roundtrip_and_populated_downgrade_guard(patch_database):
    db = patch_database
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
