"""Actual organizational scope constraints without conflating collaboration and reporting."""
from datetime import datetime, timezone
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import MetaData, Table, bindparam, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import (MissionOwnerRow, OrganizationMembershipRow,
                        OrganizationRelationRow, OrganizationTeamRow)
from migration_test_helpers import LegacyAgentProfileRow, schema_signature, verify_team_template_boundary_schema
from test_task_parent_scope_fk import database, seed as seed_parents  # noqa: F401

PARENT = 'task_parent_scope_fk'
HEAD = 'organization_scope_fk'
CONSTRAINTS = {'fk_team_workspace', 'fk_membership_team_scope', 'fk_membership_agent_scope',
               'fk_org_relation_source_scope', 'fk_org_relation_target_scope',
               'fk_mission_owner_mission_scope', 'fk_mission_owner_agent_scope'}
MODELS = (LegacyAgentProfileRow, OrganizationTeamRow, OrganizationMembershipRow, OrganizationRelationRow, MissionOwnerRow)


@pytest.fixture
def organization_database(database):
    command.upgrade(database.config, PARENT)
    return database


def seed(engine):
    ids = seed_parents(engine)
    with Session(engine, expire_on_commit=False) as session:
        teams = Table("organization_teams", MetaData(), autoload_with=session.connection())
        first, second = str(uuid4()), str(uuid4())
        now = datetime.now(timezone.utc)
        session.execute(teams.insert(), [
            {"id": first, "workspace_id": ids["workspace_a"], "name": "Synthetic team A", "created_at": now},
            {"id": second, "workspace_id": ids["workspace_b"], "name": "Synthetic team B", "created_at": now},
        ])
        peer = LegacyAgentProfileRow(workspace_id=ids['workspace_a'], name='Synthetic peer', role='Reviewer')
        session.add(peer); session.flush()
        member = OrganizationMembershipRow(workspace_id=ids['workspace_a'], team_id=first, agent_id=ids['agent_a'])
        relation = OrganizationRelationRow(workspace_id=ids['workspace_a'], source_id=ids['agent_a'],
                                           target_id=peer.id, kind='reports_to')
        owner = MissionOwnerRow(workspace_id=ids['workspace_a'], mission_id=ids['mission_a'], agent_id=ids['agent_a'])
        session.add_all([member, relation, owner])
        session.get(LegacyAgentProfileRow, ids['agent_a']).enabled = False
        session.commit()
        return {**ids, 'team_a': first, 'team_b': second, 'peer': peer.id,
                'member': member.id, 'relation': relation.id}


CASES = ('team_workspace_orphan', 'team_workspace_cross', 'member_team_orphan', 'member_team_cross',
         'member_agent_orphan', 'member_agent_cross', 'relation_source_orphan', 'relation_source_cross',
         'relation_target_orphan', 'relation_target_cross', 'owner_mission_orphan', 'owner_mission_cross',
         'owner_agent_orphan', 'owner_agent_cross')


def mutation(case, ids):
    targets = {
        'team_workspace_orphan': ('organization_teams', 'workspace_id', ids['team_a'], str(uuid4())),
        'team_workspace_cross': ('organization_teams', 'workspace_id', ids['team_a'], ids['workspace_b']),
        'member_team_orphan': ('organization_memberships', 'team_id', ids['member'], str(uuid4())),
        'member_team_cross': ('organization_memberships', 'team_id', ids['member'], ids['team_b']),
        'member_agent_orphan': ('organization_memberships', 'agent_id', ids['member'], str(uuid4())),
        'member_agent_cross': ('organization_memberships', 'agent_id', ids['member'], ids['agent_b']),
        'relation_source_orphan': ('organization_relations', 'source_id', ids['relation'], str(uuid4())),
        'relation_source_cross': ('organization_relations', 'source_id', ids['relation'], ids['agent_b']),
        'relation_target_orphan': ('organization_relations', 'target_id', ids['relation'], str(uuid4())),
        'relation_target_cross': ('organization_relations', 'target_id', ids['relation'], ids['agent_b']),
        'owner_mission_orphan': ('mission_owners', 'mission_id', ids['mission_a'], str(uuid4())),
        'owner_mission_cross': ('mission_owners', 'mission_id', ids['mission_a'], ids['mission_b']),
        'owner_agent_orphan': ('mission_owners', 'agent_id', ids['mission_a'], str(uuid4())),
        'owner_agent_cross': ('mission_owners', 'agent_id', ids['mission_a'], ids['agent_b']),
    }
    table, column, row, value = targets[case]
    identity = 'mission_id' if table == 'mission_owners' else 'id'
    return text(f'UPDATE {table} SET {column}=:value WHERE {identity}=:row'), {'value': value, 'row': row}


def snapshot(engine):
    with engine.connect() as connection:
        recorded = [Table(model.__tablename__, MetaData(), autoload_with=connection) for model in MODELS]
        return {table.name: connection.execute(select(table).order_by(*table.primary_key.columns)).all()
                for table in recorded}


@pytest.mark.parametrize('case', CASES)
def test_organization_preflight_rejects_invalid_data_before_unique_or_fk_ddl(organization_database, case):
    db = organization_database
    ids = seed(db.engine)
    with db.engine.begin() as connection:
        connection.execute(*mutation(case, ids))
    before, schema = snapshot(db.engine), schema_signature(db.engine)
    with pytest.raises(RuntimeError, match='Organization scope audit failed'):
        command.upgrade(db.config, HEAD)
    assert snapshot(db.engine) == before and schema_signature(db.engine) == schema
    with db.engine.connect() as connection:
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == PARENT


def test_organization_scope_constraints_preserve_disabled_membership_and_reject_invalid_writes(organization_database):
    db = organization_database
    ids = seed(db.engine)
    before = snapshot(db.engine)
    command.upgrade(db.config, HEAD)
    command.upgrade(db.config, HEAD)
    assert snapshot(db.engine) == before
    verify_team_template_boundary_schema(db.engine)
    inspector = inspect(db.engine)
    assert CONSTRAINTS <= {fk['name'] for model in MODELS for fk in inspector.get_foreign_keys(model.__tablename__)}
    assert any(unique['name'] == 'uq_team_scope_id' and unique['column_names'] == ['workspace_id', 'id']
               for unique in inspector.get_unique_constraints('organization_teams'))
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
                    connection.execute(text('DELETE FROM organization_teams WHERE id=:id'), {'id': ids['team_a']})
            # Disabled is eligibility state, not removal of existing identity links.
            assert connection.execute(select(LegacyAgentProfileRow.enabled)
                                      .where(LegacyAgentProfileRow.id == ids['agent_a'])).scalar_one() is False
            assert connection.execute(select(OrganizationMembershipRow.agent_id).where(
                OrganizationMembershipRow.id == ids['member'])).scalar_one() == ids['agent_a']
            assert connection.execute(select(MissionOwnerRow.agent_id).where(
                MissionOwnerRow.mission_id == ids['mission_a'])).scalar_one() == ids['agent_a']
        if connection.dialect.name == 'postgresql':
            checked = connection.execute(text('SELECT conname,convalidated FROM pg_constraint WHERE conname IN :names')
                .bindparams(bindparam('names', expanding=True)), {'names': sorted(CONSTRAINTS)}).all()
            assert len(checked) == 7 and all(valid for _, valid in checked)
    assert snapshot(db.engine) == before


def test_organization_empty_round_trip_and_populated_downgrade_preserve_all_protections(organization_database):
    db = organization_database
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
