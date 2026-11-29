"""Assert legacy retention guards and the current chain without permitting DDL."""
from copy import copy
import json
import re

from alembic import command
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import Column, MetaData, Table, create_engine, inspect, text
from sqlalchemy.orm import registry

from agentic_company.db import (
    AgentProfileRow, Base, ConversationRow, MissionExecutionRow, MissionPatchDraftRow, MissionTaskEventRow, WorkspaceRow,
)
from agentic_company.secrets import database_url


POST_TEAM_TEMPLATE_COLUMNS = {
    "projects": {"aliases"},
    "workspaces": {"version", "archived_at"},
    "conversations": {"assistant_mode"},
    "conversation_messages": {"attachments_json"},
    "memory_revisions": {"message_excerpts_json"},
    "mission_executions": {"control_version"},
    "security_sessions": {"public_id", "created_at"},
    "security_workspace_members": {"worker_lock"},
    "mission_task_consultations": {"review_version"},
    "mission_task_events": {"review_feedback"},
    "mission_patch_drafts": {"requested_by_principal_id", "accepted_by_principal_id"},
    "task_qa_recipe_pins": {"artifact_size_bytes", "artifact_archive"},
    "model_runs": {"dispatch_protocol", "model_call_limit", "budget_microcredits", "attachment_manifest_sha256",
                   "prompt_skill_pins_json"},
    "model_profiles": {"minimum_price_revision", "minimum_capacity_revision", "image_input_enabled", "response_model_id"},
    "model_budgets": {"limit_microcredits", "reserved_microcredits", "spent_microcredits"},
    "model_budget_reservations": {"reserved_microcredits", "actual_microcredits"},
    "model_price_revisions": {"input_microcredits_per_million", "output_microcredits_per_million"},
    "model_unknown_closures": {"charged_microcredits", "receipt_json"},
    "organization_agents": {"knowledge_policy_json", "knowledge_policy_revision"},
}
POST_TEAM_TEMPLATE_TABLES = {"knowledge_import_jobs", "manual_task_goals", "manual_task_dependencies",
                             "goal_observation_review_events", "advisory_model_handoffs",
                             "workspace_sites", "site_environments", "project_site_links",
                             "project_executors", "project_checkouts", "project_conversations",
                             "project_model_runs", "project_model_budgets", "model_run_calls",
                             "external_operations", "goal_schedules", "goal_check_ins", "mission_plan_model_runs",
                             "goal_mission_links", "advisory_project_scopes", "task_tags",
                             "workspace_assistant_settings", "assistant_action_receipts", "skill_improvements",
                             "knowledge_improvements", "process_improvements", "process_evaluation_schedules",
                             "process_evaluations", "assistant_repair_intents", "mission_task_work_reports",
                             "mcp_servers", "task_attention_reads"}
historical_mapper = registry()


def _map_legacy_row(model, current_model):
    current = current_model.__table__
    excluded = POST_TEAM_TEMPLATE_COLUMNS[current.name]
    table = Table(current.name, historical_mapper.metadata, *(
        Column(col.name, col.type, primary_key=col.primary_key, nullable=col.nullable,
               default=copy(col.default), server_default=copy(col.server_default))
        for col in current.columns if col.name not in excluded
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


_map_legacy_row(LegacyWorkspaceRow, WorkspaceRow)
_map_legacy_row(LegacyAgentProfileRow, AgentProfileRow)
_map_legacy_row(LegacyConversationRow, ConversationRow)
_map_legacy_row(LegacyMissionExecutionRow, MissionExecutionRow)
_map_legacy_row(LegacyMissionPatchDraftRow, MissionPatchDraftRow)
_map_legacy_row(LegacyMissionTaskEventRow, MissionTaskEventRow)


def verify_team_template_boundary_schema(engine, *, has_origin_column=False):
    from agentic_company.migration_check import verify_schema

    previous = MetaData()
    for table in Base.metadata.tables.values():
        if table.name in POST_TEAM_TEMPLATE_TABLES:
            continue
        excluded = POST_TEAM_TEMPLATE_COLUMNS.get(table.name, set())
        if table.name == "organization_teams" and not has_origin_column:
            excluded = {"template_application_json"}
        columns = [Column(col.name, col.type) for col in table.columns if col.name not in excluded]
        Table(table.name, previous, *columns)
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
