"""Identity/scope constraints for synthetic planning/approval/execution records."""
from hashlib import sha256
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import bindparam, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import (GitWorktreeRow, MissionApprovalRow,
                        MissionPlanningJobRow, MissionRow)
from migration_test_helpers import LegacyMissionExecutionRow, schema_signature, verify_team_template_boundary_schema
from test_repository_scope_fk import seed as seed_repository, snapshot as repository_snapshot
from test_task_parent_scope_fk import database  # noqa: F401

PARENT = 'repository_scope_fk'
HEAD = 'mission_lifecycle_scope_fk'
CONSTRAINTS = {'fk_planning_job_mission_scope', 'fk_approval_mission_scope',
               'fk_execution_mission_scope', 'fk_execution_worktree_scope'}
MODELS = (MissionRow, MissionPlanningJobRow, MissionApprovalRow, LegacyMissionExecutionRow)
CASES = ('job_workspace_orphan', 'job_workspace_cross', 'job_mission_orphan', 'job_mission_cross',
         'approval_workspace_orphan', 'approval_workspace_cross', 'approval_mission_orphan', 'approval_mission_cross',
         'execution_workspace_orphan', 'execution_workspace_cross', 'execution_mission_orphan', 'execution_mission_cross',
         'execution_worktree_orphan', 'execution_worktree_cross')


@pytest.fixture
def lifecycle_database(database):
    command.upgrade(database.config, PARENT)
    return database


def seed(engine):
    ids = seed_repository(engine)
    with Session(engine, expire_on_commit=False) as session:
        plan = '{"synthetic":"immutable fixture approval snapshot"}'
        first = MissionRow(workspace_id=ids['workspace_a'], objective='Synthetic scope A', proposal_json=plan)
        second = MissionRow(workspace_id=ids['workspace_b'], objective='Synthetic scope B')
        session.add_all([first, second]); session.flush()
        plan_hash = sha256(plan.encode()).hexdigest()
        job = MissionPlanningJobRow(workspace_id=ids['workspace_a'], mission_id=first.id)
        approval = MissionApprovalRow(workspace_id=ids['workspace_a'], mission_id=first.id, plan_sha256=plan_hash)
        replacement = 'Synthetic replacement private marker'
        execution = LegacyMissionExecutionRow(workspace_id=ids['workspace_a'], mission_id=first.id,
            worktree_id=ids['worktree_a'], plan_sha256=plan_hash, file_path='README.md',
            expected_sha256=sha256(b'Synthetic preimage').hexdigest(), replacement=replacement,
            replacement_sha256=sha256(replacement.encode()).hexdigest())
        session.add_all([job, approval, execution]); session.commit()
        other_worktree = session.scalar(select(GitWorktreeRow.id).where(GitWorktreeRow.checkout_id == ids['checkout_b']))
        return {**ids, 'mission_a': first.id, 'mission_b': second.id, 'execution': execution.id,
                'worktree_b': other_worktree, 'plan_hash': plan_hash}


def mutation(case, ids):
    targets = {
        'job_workspace_orphan': ('mission_planning_jobs', 'workspace_id', ids['mission_a'], str(uuid4())),
        'job_workspace_cross': ('mission_planning_jobs', 'workspace_id', ids['mission_a'], ids['workspace_b']),
        'job_mission_orphan': ('mission_planning_jobs', 'mission_id', ids['mission_a'], str(uuid4())),
        'job_mission_cross': ('mission_planning_jobs', 'mission_id', ids['mission_a'], ids['mission_b']),
        'approval_workspace_orphan': ('mission_approvals', 'workspace_id', ids['mission_a'], str(uuid4())),
        'approval_workspace_cross': ('mission_approvals', 'workspace_id', ids['mission_a'], ids['workspace_b']),
        'approval_mission_orphan': ('mission_approvals', 'mission_id', ids['mission_a'], str(uuid4())),
        'approval_mission_cross': ('mission_approvals', 'mission_id', ids['mission_a'], ids['mission_b']),
        'execution_workspace_orphan': ('mission_executions', 'workspace_id', ids['execution'], str(uuid4())),
        'execution_workspace_cross': ('mission_executions', 'workspace_id', ids['execution'], ids['workspace_b']),
        'execution_mission_orphan': ('mission_executions', 'mission_id', ids['execution'], str(uuid4())),
        'execution_mission_cross': ('mission_executions', 'mission_id', ids['execution'], ids['mission_b']),
        'execution_worktree_orphan': ('mission_executions', 'worktree_id', ids['execution'], str(uuid4())),
        'execution_worktree_cross': ('mission_executions', 'worktree_id', ids['execution'], ids['worktree_b']),
    }
    table, column, row, value = targets[case]
    identity = 'id' if table == 'mission_executions' else 'mission_id'
    return text(f'UPDATE {table} SET {column}=:value WHERE {identity}=:row'), {'value': value, 'row': row}


def snapshot(engine):
    result = repository_snapshot(engine)
    with engine.connect() as connection:
        for model in MODELS:
            result[model.__tablename__] = connection.execute(select(model.__table__)
                .order_by(*model.__table__.primary_key.columns)).all()
    return result


@pytest.mark.parametrize('case', CASES)
def test_lifecycle_preflight_refuses_invalid_rows_before_any_ddl(lifecycle_database, case):
    db = lifecycle_database
    ids = seed(db.engine)
    with db.engine.begin() as connection:
        connection.execute(*mutation(case, ids))
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='Mission lifecycle scope audit failed') as error:
        command.upgrade(db.config, HEAD)
    assert 'private marker' not in str(error.value) and 'fixture approval' not in str(error.value)
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == PARENT


def test_lifecycle_constraints_preserve_snapshots_and_do_not_redefine_approval_authority(lifecycle_database):
    db = lifecycle_database
    ids = seed(db.engine)
    before = snapshot(db.engine)
    command.upgrade(db.config, HEAD)
    command.upgrade(db.config, HEAD)
    assert snapshot(db.engine) == before
    verify_team_template_boundary_schema(db.engine)
    inspector = inspect(db.engine)
    assert CONSTRAINTS <= {fk['name'] for model in MODELS for fk in inspector.get_foreign_keys(model.__tablename__)}
    assert any(row['name'] == 'uq_worktree_scope_id' and row['column_names'] == ['workspace_id', 'id']
               for row in inspector.get_unique_constraints('git_worktrees'))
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
            for table, row in (('missions', ids['mission_a']), ('git_worktrees', ids['worktree_a'])):
                with pytest.raises(IntegrityError):
                    with connection.begin_nested():
                        connection.execute(text(f'DELETE FROM {table} WHERE id=:id'), {'id': row})
            # Identity FKs do not bind historical hashes to a mutable proposal.
            changed = connection.begin_nested()
            connection.execute(text('UPDATE missions SET proposal_json=:proposal WHERE id=:id'),
                               {'proposal': '{"synthetic":"later proposal"}', 'id': ids['mission_a']})
            assert connection.execute(select(MissionApprovalRow.plan_sha256).where(
                MissionApprovalRow.mission_id == ids['mission_a'])).scalar_one() == ids['plan_hash']
            assert connection.execute(select(LegacyMissionExecutionRow.evidence_json).where(
                LegacyMissionExecutionRow.id == ids['execution'])).scalar_one() is None
            changed.rollback()
        if connection.dialect.name == 'postgresql':
            checked = connection.execute(text('SELECT conname,convalidated FROM pg_constraint WHERE conname IN :names')
                .bindparams(bindparam('names', expanding=True)), {'names': sorted(CONSTRAINTS)}).all()
            assert len(checked) == 4 and all(valid for _, valid in checked)
    assert snapshot(db.engine) == before


def test_lifecycle_empty_roundtrip_and_populated_downgrade_guard(lifecycle_database):
    db = lifecycle_database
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
