"""Data-only scope migration tests; no Git command or user remote is accessed."""
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import bindparam, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import GitWorktreeRow, RepositoryCheckoutRow, RepositorySourceRow
from migration_test_helpers import LegacyWorkspaceRow, schema_signature, verify_team_template_boundary_schema
from test_task_parent_scope_fk import database  # noqa: F401

PARENT = 'task_history_scope_fk'
HEAD = 'repository_scope_fk'
CONSTRAINTS = {'fk_repository_workspace', 'fk_checkout_source_scope', 'fk_worktree_checkout_scope'}
MODELS = (LegacyWorkspaceRow, RepositorySourceRow, RepositoryCheckoutRow, GitWorktreeRow)
CASES = ('source_workspace_orphan', 'source_workspace_cross', 'checkout_workspace_orphan',
         'checkout_workspace_cross', 'checkout_source_orphan', 'checkout_source_cross',
         'worktree_workspace_orphan', 'worktree_workspace_cross', 'worktree_checkout_orphan', 'worktree_checkout_cross')


@pytest.fixture
def repository_database(database):
    command.upgrade(database.config, PARENT)
    return database


def seed(engine):
    with Session(engine, expire_on_commit=False) as session:
        first = LegacyWorkspaceRow(name='Synthetic A', blueprint_id='blank')
        second = LegacyWorkspaceRow(name='Synthetic B', blueprint_id='blank')
        session.add_all([first, second]); session.flush()
        a = RepositorySourceRow(workspace_id=first.id, name='Synthetic A', url='https://example.invalid/a.git')
        b = RepositorySourceRow(workspace_id=second.id, name='Unclaimed B', url='https://example.invalid/b.git')
        c = RepositorySourceRow(workspace_id=second.id, name='Synthetic C', url='https://example.invalid/c.git')
        session.add_all([a, b, c]); session.flush()
        ca = RepositoryCheckoutRow(workspace_id=first.id, source_id=a.id, credential_profile='fixture-private-marker')
        cb = RepositoryCheckoutRow(workspace_id=second.id, source_id=c.id)
        session.add_all([ca, cb]); session.flush()
        wa = GitWorktreeRow(workspace_id=first.id, checkout_id=ca.id, task_label='fixture-a', branch='fixture/a')
        wb = GitWorktreeRow(workspace_id=second.id, checkout_id=cb.id, task_label='fixture-b', branch='fixture/b')
        session.add_all([wa, wb]); session.commit()
        return {'workspace_a': first.id, 'workspace_b': second.id, 'source_a': a.id, 'source_b': b.id,
                'checkout_a': ca.id, 'checkout_b': cb.id, 'worktree_a': wa.id}


def mutation(case, ids):
    targets = {
        'source_workspace_orphan': ('repository_sources', 'workspace_id', ids['source_a'], str(uuid4())),
        'source_workspace_cross': ('repository_sources', 'workspace_id', ids['source_a'], ids['workspace_b']),
        'checkout_workspace_orphan': ('repository_checkouts', 'workspace_id', ids['checkout_a'], str(uuid4())),
        'checkout_workspace_cross': ('repository_checkouts', 'workspace_id', ids['checkout_a'], ids['workspace_b']),
        'checkout_source_orphan': ('repository_checkouts', 'source_id', ids['checkout_a'], str(uuid4())),
        'checkout_source_cross': ('repository_checkouts', 'source_id', ids['checkout_a'], ids['source_b']),
        'worktree_workspace_orphan': ('git_worktrees', 'workspace_id', ids['worktree_a'], str(uuid4())),
        'worktree_workspace_cross': ('git_worktrees', 'workspace_id', ids['worktree_a'], ids['workspace_b']),
        'worktree_checkout_orphan': ('git_worktrees', 'checkout_id', ids['worktree_a'], str(uuid4())),
        'worktree_checkout_cross': ('git_worktrees', 'checkout_id', ids['worktree_a'], ids['checkout_b']),
    }
    table, column, row, value = targets[case]
    return text(f'UPDATE {table} SET {column}=:value WHERE id=:row'), {'value': value, 'row': row}


def snapshot(engine):
    with engine.connect() as connection:
        return {model.__tablename__: connection.execute(select(model.__table__).order_by(model.id)).all() for model in MODELS}


@pytest.mark.parametrize('case', CASES)
def test_repository_preflight_refuses_invalid_rows_before_unique_or_fk_ddl(repository_database, case):
    db = repository_database
    ids = seed(db.engine)
    with db.engine.begin() as connection:
        connection.execute(*mutation(case, ids))
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='Repository scope audit failed') as error:
        command.upgrade(db.config, HEAD)
    assert 'fixture-private-marker' not in str(error.value) and 'example.invalid' not in str(error.value)
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == PARENT


def test_repository_scope_constraints_preserve_metadata_and_refuse_orphan_cross_workspace_and_parent_delete(repository_database):
    db = repository_database
    ids = seed(db.engine)
    before = snapshot(db.engine)
    command.upgrade(db.config, HEAD)
    command.upgrade(db.config, HEAD)
    assert snapshot(db.engine) == before
    verify_team_template_boundary_schema(db.engine)
    inspector = inspect(db.engine)
    assert CONSTRAINTS <= {fk['name'] for model in MODELS for fk in inspector.get_foreign_keys(model.__tablename__)}
    for table, name in (('repository_sources', 'uq_repository_scope_id'), ('repository_checkouts', 'uq_checkout_scope_id')):
        assert any(row['name'] == name and row['column_names'] == ['workspace_id', 'id'] for row in inspector.get_unique_constraints(table))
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
            for table, row in (('workspaces', ids['workspace_a']), ('repository_sources', ids['source_a']),
                               ('repository_checkouts', ids['checkout_a'])):
                with pytest.raises(IntegrityError):
                    with connection.begin_nested():
                        connection.execute(text(f'DELETE FROM {table} WHERE id=:id'), {'id': row})
        if connection.dialect.name == 'postgresql':
            checked = connection.execute(text('SELECT conname,convalidated FROM pg_constraint WHERE conname IN :names')
                .bindparams(bindparam('names', expanding=True)), {'names': sorted(CONSTRAINTS)}).all()
            assert len(checked) == 3 and all(valid for _, valid in checked)
    assert snapshot(db.engine) == before


def test_repository_empty_roundtrip_and_data_bearing_downgrade_guard(repository_database):
    db = repository_database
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
