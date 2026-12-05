"""Task history binds to a scoped Task even when its Mission claim is absent."""
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import bindparam, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import ManualTaskProgressEventRow, MissionRow
from migration_test_helpers import LegacyMissionTaskRow, LegacyMissionTaskEventRow, schema_signature, verify_team_template_boundary_schema
from test_task_parent_scope_fk import database, seed as seed_parents, snapshot as parent_snapshot  # noqa: F401

PARENT = 'organization_scope_fk'
HEAD = 'task_history_scope_fk'
CONSTRAINTS = {'fk_task_event_task_scope', 'fk_task_event_mission_scope', 'fk_manual_progress_task_scope'}


@pytest.fixture
def history_database(database):
    command.upgrade(database.config, PARENT)
    return database


def seed(engine):
    ids = seed_parents(engine)
    with Session(engine, expire_on_commit=False) as session:
        third = MissionRow(workspace_id=ids['workspace_a'], objective='Other synthetic Mission in the same Workspace')
        session.add(third); session.flush()
        other = LegacyMissionTaskRow(workspace_id=ids['workspace_b'], mission_id=ids['mission_b'],
            owner_agent_id=ids['agent_b'], task_key='other', title='Other scoped task', expected_result='Other evidence')
        third_task = LegacyMissionTaskRow(workspace_id=ids['workspace_a'], mission_id=third.id,
            owner_agent_id=ids['agent_a'], task_key='third', title='Third scoped task', expected_result='Third evidence')
        session.add_all([other, third_task]); session.flush()
        human = session.get(LegacyMissionTaskRow, ids['standalone'])
        human.state = 'human_in_progress'; human.version = 2
        bound_event = LegacyMissionTaskEventRow(workspace_id=ids['workspace_a'], mission_id=ids['mission_a'],
            task_id=ids['bound'], to_state='pending', version=1, event_kind='fixture_recorded')
        human_event = LegacyMissionTaskEventRow(workspace_id=ids['workspace_a'], task_id=human.id,
            from_state='pending', to_state='human_in_progress', version=2, event_kind='manual_human_start')
        progress = ManualTaskProgressEventRow(workspace_id=ids['workspace_a'], task_id=human.id,
            actor_principal_id='fixture-human', request_key=str(uuid4()), action='start',
            note='Synthetic human report private marker', from_state='pending', to_state='human_in_progress', task_version=2)
        session.add_all([bound_event, human_event, progress]); session.commit()
        return {**ids, 'mission_c': third.id, 'task_b': other.id, 'task_c': third_task.id,
                'event_bound': bound_event.id, 'event_human': human_event.id, 'progress': progress.id}


CASES = ('event_workspace_orphan', 'event_workspace_cross', 'event_task_orphan', 'event_task_cross',
         'event_task_other_mission', 'event_task_no_mission', 'event_mission_orphan', 'event_mission_cross',
         'event_mission_same_workspace', 'event_human_claim', 'progress_workspace_orphan',
         'progress_workspace_cross', 'progress_task_orphan', 'progress_task_cross')


def mutation(case, ids):
    targets = {
        'event_workspace_orphan': ('mission_task_events', 'workspace_id', ids['event_bound'], str(uuid4())),
        'event_workspace_cross': ('mission_task_events', 'workspace_id', ids['event_bound'], ids['workspace_b']),
        'event_task_orphan': ('mission_task_events', 'task_id', ids['event_bound'], str(uuid4())),
        'event_task_cross': ('mission_task_events', 'task_id', ids['event_bound'], ids['task_b']),
        'event_task_other_mission': ('mission_task_events', 'task_id', ids['event_bound'], ids['task_c']),
        'event_task_no_mission': ('mission_task_events', 'task_id', ids['event_bound'], ids['standalone']),
        'event_mission_orphan': ('mission_task_events', 'mission_id', ids['event_bound'], str(uuid4())),
        'event_mission_cross': ('mission_task_events', 'mission_id', ids['event_bound'], ids['mission_b']),
        'event_mission_same_workspace': ('mission_task_events', 'mission_id', ids['event_bound'], ids['mission_c']),
        'event_human_claim': ('mission_task_events', 'mission_id', ids['event_human'], ids['mission_a']),
        'progress_workspace_orphan': ('manual_task_progress_events', 'workspace_id', ids['progress'], str(uuid4())),
        'progress_workspace_cross': ('manual_task_progress_events', 'workspace_id', ids['progress'], ids['workspace_b']),
        'progress_task_orphan': ('manual_task_progress_events', 'task_id', ids['progress'], str(uuid4())),
        'progress_task_cross': ('manual_task_progress_events', 'task_id', ids['progress'], ids['task_b']),
    }
    table, column, row, value = targets[case]
    return text(f'UPDATE {table} SET {column}=:value WHERE id=:row'), {'value': value, 'row': row}


def snapshot(engine):
    result = parent_snapshot(engine)
    with engine.connect() as connection:
        for model in (LegacyMissionTaskEventRow, ManualTaskProgressEventRow):
            result[model.__tablename__] = connection.execute(select(model.__table__).order_by(model.id)).all()
    return result


@pytest.mark.parametrize('case', CASES)
def test_history_preflight_preserves_invalid_rows_and_schema_without_partial_ddl(history_database, case):
    db = history_database
    ids = seed(db.engine)
    with db.engine.begin() as connection:
        connection.execute(*mutation(case, ids))
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='Task history scope audit failed') as error:
        command.upgrade(db.config, HEAD)
    assert 'private marker' not in str(error.value)
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == PARENT


def test_history_constraints_reject_scope_mismatch_and_keep_standalone_progress(history_database):
    db = history_database
    ids = seed(db.engine)
    before = snapshot(db.engine)
    command.upgrade(db.config, HEAD)
    command.upgrade(db.config, HEAD)
    assert snapshot(db.engine) == before
    verify_team_template_boundary_schema(db.engine)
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
                    connection.execute(text('DELETE FROM mission_tasks WHERE id=:id'), {'id': ids['standalone']})
            assert connection.execute(select(LegacyMissionTaskEventRow.mission_id).where(
                LegacyMissionTaskEventRow.id == ids['event_human'])).scalar_one() is None
            assert connection.execute(select(ManualTaskProgressEventRow.task_id).where(
                ManualTaskProgressEventRow.id == ids['progress'])).scalar_one() == ids['standalone']
            absent_claim = connection.begin_nested()
            connection.execute(text('UPDATE mission_task_events SET mission_id=NULL WHERE id=:id'), {'id': ids['event_bound']})
            absent_claim.rollback()
        if connection.dialect.name == 'postgresql':
            checked = connection.execute(text('SELECT conname,convalidated FROM pg_constraint WHERE conname IN :names')
                .bindparams(bindparam('names', expanding=True)), {'names': sorted(CONSTRAINTS)}).all()
            assert len(checked) == 3 and all(valid for _, valid in checked)
    assert snapshot(db.engine) == before


def test_history_empty_round_trip_and_populated_guard_before_constraint_removal(history_database):
    db = history_database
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
