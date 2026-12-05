"""Migration preflight and actual SQL constraints, including standalone Tasks."""
from pathlib import Path
import os
import re
from types import SimpleNamespace
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import bindparam, create_engine, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import MissionRow
from migration_test_helpers import LegacyMissionTaskRow, LegacyAgentProfileRow, LegacyWorkspaceRow, verify_team_template_boundary_schema
from agentic_company.plan_revisions import PlanRevisionRow

API_ROOT = Path(__file__).resolve().parents[1]
HEAD = 'task_parent_scope_fk'
PARENT = 'workspace_goals'
CONSTRAINTS = {'fk_mission_workspace', 'fk_agent_workspace', 'fk_task_workspace',
               'fk_task_mission_scope', 'fk_task_owner_scope', 'fk_plan_revision_mission_scope'}


@pytest.fixture(params=['sqlite', 'postgres'])
def database(request, tmp_path, monkeypatch):
    admin = None
    engine = None
    name = None
    try:
        if request.param == 'postgres':
            secret = os.getenv('AGENTIC_COMPANY_TEST_SCOPE_POSTGRES_URL_FILE')
            if not secret:
                pytest.skip('Disposable PostgreSQL URL file not supplied')
            path = Path(secret)
            if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
                pytest.fail('PostgreSQL fixture URL file must be private and regular')
            template = make_url(path.read_text().strip())
            if not template.drivername.startswith('postgresql') or not re.fullmatch(
                    r'agentic_company_test_scope_[0-9a-f]{32}', template.database or ''):
                pytest.fail('Only an explicitly named disposable test database is allowed')
            admin = create_engine(template, isolation_level='AUTOCOMMIT')
            with admin.connect() as connection:
                marker = connection.execute(text("SELECT shobj_description(oid,'pg_database') "
                    "FROM pg_database WHERE datname=current_database()")).scalar()
                if marker != 'Agentic Company disposable scope acceptance':
                    pytest.fail('Disposable test database ownership marker is missing')
                candidate = 'agentic_company_test_scope_' + uuid4().hex
                connection.exec_driver_sql(f'CREATE DATABASE "{candidate}"')
                name = candidate
            url = template.set(database=name)
        else:
            url = make_url(f"sqlite:///{tmp_path / 'scope.db'}")
        secret_path = tmp_path / 'database-url'
        descriptor = os.open(secret_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(url.render_as_string(hide_password=False))
        monkeypatch.delenv('DATABASE_URL', raising=False)
        monkeypatch.setenv('DATABASE_URL_FILE', str(secret_path))
        config = Config(str(API_ROOT / 'alembic.ini'))
        engine = create_engine(url)
        command.upgrade(config, PARENT)
        yield SimpleNamespace(config=config, engine=engine)
    finally:
        if engine is not None:
            engine.dispose()
        if admin is not None:
            if name is not None:
                with admin.connect() as connection:
                    connection.exec_driver_sql(f'DROP DATABASE "{name}"')
            admin.dispose()


def seed(engine):
    with Session(engine, expire_on_commit=False) as session:
        a = LegacyWorkspaceRow(name='Synthetic A', blueprint_id='blank')
        b = LegacyWorkspaceRow(name='Synthetic B', blueprint_id='blank')
        session.add_all([a, b]); session.flush()
        ma = MissionRow(workspace_id=a.id, objective='Synthetic intent A')
        mb = MissionRow(workspace_id=b.id, objective='Synthetic intent B')
        aa = LegacyAgentProfileRow(workspace_id=a.id, name='Agent A', role='Fixture')
        ab = LegacyAgentProfileRow(workspace_id=b.id, name='Agent B', role='Fixture')
        session.add_all([ma, mb, aa, ab]); session.flush()
        bound = LegacyMissionTaskRow(workspace_id=a.id, mission_id=ma.id, owner_agent_id=aa.id,
                               task_key='bound', title='Synthetic task', expected_result='Fixture evidence')
        standalone = LegacyMissionTaskRow(workspace_id=a.id, task_key='standalone', title='Human task',
                                    expected_result='Human evidence', owner_principal_id='fixture-human')
        plan = PlanRevisionRow(workspace_id=a.id, mission_id=ma.id, number=1,
            request_key=str(uuid4()), request_sha256='a'*64, requested_by_principal_id='fixture-human',
            source_sha256='b'*64, source_json='{"synthetic":"private marker"}', answers_json='{}', state='queued')
        session.add_all([bound, standalone, plan]); session.commit()
        return {'workspace_a': a.id, 'workspace_b': b.id, 'mission_a': ma.id, 'mission_b': mb.id,
                'agent_a': aa.id, 'agent_b': ab.id, 'bound': bound.id, 'standalone': standalone.id, 'plan': plan.id}


def mutation(case, ids):
    targets = {
        'mission_workspace': ('missions', 'workspace_id', ids['mission_a'], str(uuid4())),
        'agent_workspace': ('organization_agents', 'workspace_id', ids['agent_a'], str(uuid4())),
        'task_workspace': ('mission_tasks', 'workspace_id', ids['standalone'], str(uuid4())),
        'task_mission_orphan': ('mission_tasks', 'mission_id', ids['bound'], str(uuid4())),
        'task_mission_cross': ('mission_tasks', 'mission_id', ids['bound'], ids['mission_b']),
        'task_owner_orphan': ('mission_tasks', 'owner_agent_id', ids['bound'], str(uuid4())),
        'task_owner_cross': ('mission_tasks', 'owner_agent_id', ids['bound'], ids['agent_b']),
        'plan_cross': ('mission_plan_revisions', 'workspace_id', ids['plan'], ids['workspace_b']),
        'plan_workspace_orphan': ('mission_plan_revisions', 'workspace_id', ids['plan'], str(uuid4())),
        'plan_mission_orphan': ('mission_plan_revisions', 'mission_id', ids['plan'], str(uuid4())),
    }
    table, column, row, value = targets[case]
    return text(f'UPDATE {table} SET {column}=:value WHERE id=:row'), {'value': value, 'row': row}


PREFLIGHT_CASES = ('mission_workspace', 'agent_workspace', 'task_workspace', 'task_mission_orphan',
                   'task_mission_cross', 'task_owner_orphan', 'task_owner_cross', 'plan_cross', 'plan_workspace_orphan')


def names(engine):
    inspector = inspect(engine)
    return {fk['name'] for table in ('missions', 'organization_agents', 'mission_tasks', 'mission_plan_revisions')
            for fk in inspector.get_foreign_keys(table)}


def snapshot(engine):
    with engine.connect() as connection:
        return {model.__tablename__: connection.execute(select(model.__table__).order_by(model.id)).all()
                for model in (LegacyWorkspaceRow, MissionRow, LegacyAgentProfileRow, LegacyMissionTaskRow, PlanRevisionRow)}


@pytest.mark.parametrize('case', PREFLIGHT_CASES)
def test_legacy_invalid_rows_stop_before_any_new_ddl(database, case):
    ids = seed(database.engine)
    with database.engine.begin() as connection:
        connection.execute(*mutation(case, ids))
    before = snapshot(database.engine)
    with pytest.raises(RuntimeError, match='Task parent scope audit failed') as error:
        command.upgrade(database.config, HEAD)
    assert 'private marker' not in str(error.value)
    assert snapshot(database.engine) == before
    assert not names(database.engine) & CONSTRAINTS
    assert 'fk_plan_revision_mission' in names(database.engine)
    with database.engine.connect() as connection:
        assert connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one() == PARENT


def test_upgrade_preserves_records_and_rejects_orphan_cross_scope_and_parent_delete(database):
    ids = seed(database.engine)
    before = snapshot(database.engine)
    command.upgrade(database.config, HEAD)
    command.upgrade(database.config, HEAD)
    assert snapshot(database.engine) == before
    assert CONSTRAINTS <= names(database.engine) and 'fk_plan_revision_mission' not in names(database.engine)
    verify_team_template_boundary_schema(database.engine)
    with database.engine.connect() as connection:
        if connection.dialect.name == 'sqlite':
            connection.exec_driver_sql('PRAGMA foreign_keys=ON'); connection.commit()
        with connection.begin():
            for case in (*PREFLIGHT_CASES, 'plan_mission_orphan'):
                with pytest.raises(IntegrityError) as error:
                    with connection.begin_nested():
                        connection.execute(*mutation(case, ids))
                if connection.dialect.name == 'postgresql':
                    assert error.value.orig.sqlstate == '23503'
            for query, row in (("DELETE FROM workspaces WHERE id=:row", ids['workspace_a']),
                               ("DELETE FROM organization_agents WHERE id=:row", ids['agent_a'])):
                with pytest.raises(IntegrityError):
                    with connection.begin_nested():
                        connection.execute(text(query), {'row': row})
            connection.execute(text("UPDATE mission_tasks SET mission_id=NULL, owner_agent_id=NULL, "
                                    "owner_principal_id='fixture-human' WHERE id=:row"), {'row': ids['bound']})
            assert connection.execute(text('SELECT mission_id, owner_agent_id FROM mission_tasks WHERE id=:row'),
                                      {'row': ids['standalone']}).one() == (None, None)
    if database.engine.dialect.name == 'postgresql':
        with database.engine.connect() as connection:
            checked = connection.execute(text('SELECT conname,convalidated FROM pg_constraint WHERE conname IN :names')
                .bindparams(bindparam('names', expanding=True)), {'names': sorted(CONSTRAINTS)}).all()
            assert len(checked) == 6 and all(validated for _, validated in checked)


def test_empty_database_round_trip_and_populated_downgrade_refusal(database):
    command.upgrade(database.config, HEAD)
    command.downgrade(database.config, PARENT)
    assert not names(database.engine) & CONSTRAINTS and 'fk_plan_revision_mission' in names(database.engine)
    command.upgrade(database.config, HEAD)
    with Session(database.engine) as session:
        session.add(LegacyWorkspaceRow(name='Keep this workspace', blueprint_id='blank')); session.commit()
    before = snapshot(database.engine)
    with pytest.raises(RuntimeError, match='application data exists'):
        command.downgrade(database.config, 'base')
    assert snapshot(database.engine) == before and CONSTRAINTS <= names(database.engine)
