"""Assert legacy retention guards and the current chain without permitting DDL."""
from copy import copy
import json
from pathlib import Path
import re

from alembic import command
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import Column, MetaData, String, Table, create_engine, inspect, text
from sqlalchemy.orm import registry

from agentic_company.db import (
    AgentProfileRow, ConversationRow, MissionExecutionRow, MissionPatchDraftRow, MissionTaskEventRow,
    MissionTaskRow, TaskDispatchRow, WorkspaceRow,
)
from agentic_company.secrets import database_url


# Captured from the immutable team_template_origin revision. New application
# models must not change what an older migration fixture expects or inserts.
TEAM_TEMPLATE_SCHEMA = json.loads(
    (Path(__file__).parent / "fixtures" / "team_template_schema.json").read_text()
)
historical_mapper = registry()


def _map_legacy_row(model, current_model):
    current = current_model.__table__
    included = TEAM_TEMPLATE_SCHEMA[current.name]
    table = Table(current.name, historical_mapper.metadata, *(
        Column(col.name, col.type, primary_key=col.primary_key, nullable=col.nullable,
               default=copy(col.default), server_default=copy(col.server_default))
        for col in current.columns if col.name in included
    ))
    historical_mapper.map_imperatively(model, table)


class LegacyWorkspaceRow:
    """Workspace fixture before the lifecycle columns were created."""

    __tablename__ = "workspaces"


class LegacyAgentProfileRow:
    """Agent fixture before the knowledge policy revision was stored."""

    __tablename__ = "organization_agents"


class LegacyConversationRow:
    """Conversation fixture before Workspace Assistant mode was stored."""

    __tablename__ = "conversations"


class LegacyMissionExecutionRow:
    """Execution fixture before control generation was tracked."""

    __tablename__ = "mission_executions"


class LegacyMissionPatchDraftRow:
    """Patch fixture before the requesting and accepting principals were pinned."""

    __tablename__ = "mission_patch_drafts"


class LegacyMissionTaskEventRow:
    """Task event fixture before review feedback was stored on the event."""

    __tablename__ = "mission_task_events"


class LegacyMissionTaskRow:
    """Task fixture before exact Mission contract binding."""

    __tablename__ = "mission_tasks"


class LegacyTaskDispatchRow:
    """Dispatch fixture before exact Mission contract binding."""

    __tablename__ = "mission_task_dispatches"


_map_legacy_row(LegacyTaskDispatchRow, TaskDispatchRow)
_map_legacy_row(LegacyWorkspaceRow, WorkspaceRow)
_map_legacy_row(LegacyAgentProfileRow, AgentProfileRow)
_map_legacy_row(LegacyConversationRow, ConversationRow)
_map_legacy_row(LegacyMissionExecutionRow, MissionExecutionRow)
_map_legacy_row(LegacyMissionPatchDraftRow, MissionPatchDraftRow)
_map_legacy_row(LegacyMissionTaskEventRow, MissionTaskEventRow)
_map_legacy_row(LegacyMissionTaskRow, MissionTaskRow)


def verify_team_template_boundary_schema(engine, *, has_origin_column=False):
    from agentic_company.migration_check import verify_schema

    previous = MetaData()
    for name, definition in TEAM_TEMPLATE_SCHEMA.items():
        columns = [
            Column(column, String(length))
            for column, length in definition.items()
            if has_origin_column or (name, column) != ("organization_teams", "template_application_json")
        ]
        Table(name, previous, *columns)
    return verify_schema(engine, metadata=previous)


def schema_signature(engine):
    inspector = inspect(engine)
    # SQLite batch recreation can reorder independent table constraints.
    def sorted_constraints(constraints):
        return sorted(constraints, key=lambda constraint: json.dumps(constraint, sort_keys=True))

    return json.dumps({name: {'columns': inspector.get_columns(name),
                             'primary_key': inspector.get_pk_constraint(name),
                             'foreign_keys': sorted_constraints(inspector.get_foreign_keys(name)),
                             'unique': sorted_constraints(inspector.get_unique_constraints(name)),
                             'indexes': inspector.get_indexes(name),
                             'checks': inspector.get_check_constraints(name)}
                       for name in inspector.get_table_names()}, sort_keys=True, default=str)


def assert_legacy_and_current_downgrade_guards(config, legacy_revision, target, legacy_reason,
                                               *, current_reason='application data exists'):
    """Exercise the old guard directly, then the stricter head-chain preflight.

    The current head may stop before the legacy migration is reached. Prove
    both protections independently against the same real populated test schema,
    including SQLite's non-transactional constraint/index DDL behavior.
    """
    engine = create_engine(database_url())
    try:
        before = schema_signature(engine)
        with engine.connect() as connection:
            version = connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one()
        legacy = ScriptDirectory.from_config(config).get_revision(legacy_revision).module
        with engine.begin() as connection:
            error = None
            with Operations.context(MigrationContext.configure(connection)):
                try:
                    legacy.downgrade()
                except BaseException as cause:
                    # Remove Alembic's operation proxy before propagating an
                    # unexpected failure, including an interrupted test.
                    error = cause
            if error is not None and not isinstance(error, RuntimeError):
                raise error
            assert isinstance(error, RuntimeError), 'Legacy guard did not refuse populated data'
            assert re.search(legacy_reason, str(error)), str(error)
        assert schema_signature(engine) == before, 'Legacy refusal changed schema'
        with pytest.raises(RuntimeError, match=current_reason):
            command.downgrade(config, target)
        assert schema_signature(engine) == before, 'Current refusal changed schema'
        with engine.connect() as connection:
            assert connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one() == version
    finally:
        engine.dispose()
