from __future__ import annotations

import os
from agentic_company.secrets import database_url as resolve_database_url
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from agentic_company.db import Base
from agentic_company import security_models, workspace_invitation_models, work_discussion_models, managed_identity_models, service_identity_models  # noqa: F401
# Register model tables declared in focused modules before Alembic snapshots metadata.
from agentic_company.task_qa_flow import TaskQAJobRow, TaskQAReviewRow  # noqa: F401
from agentic_company.task_qa_registry import TaskQARecipeRow, TaskQAReceiptRow  # noqa: F401
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow  # noqa: F401
from agentic_company.run_events import ModelRunStateEventRow  # noqa: F401
from agentic_company.plan_revisions import PlanRevisionRow  # noqa: F401
from agentic_company import mission_delivery_models, version_control_models, routine_models, workbench_job_models, registry_skill_models, a2a_observation_models, interop_provenance_models, m7_evaluation_models, memory_proposal_models, review_app_session_models, conversation_compaction_models, improvement_change_models, routine_admission_models  # noqa: F401
from agentic_company.process_improvement_models import ProcessImprovementRow  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)
target_metadata = Base.metadata

def database_url() -> str:
    value = resolve_database_url("")
    if not value:
        raise RuntimeError("DATABASE_URL is required for database migrations")
    return value

def run_migrations_offline() -> None:
    url = database_url()
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"}, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    connectable = create_engine(database_url(), poolclass=NullPool)
    try:
        with connectable.begin() as connection:
            if connection.dialect.name == "postgresql":
                locked = connection.exec_driver_sql("SELECT pg_try_advisory_xact_lock(68441032018)").scalar()
                if not locked:
                    raise RuntimeError("Another Agentic Company schema migration is in progress")
            elif connection.dialect.name == "sqlite":
                # sqlite3 legacy transaction mode does not start a SQL transaction
                # for DDL. Enter one before Alembic runs any revision so a later
                # guard can roll back preceding DDL in the same migration command.
                connection.exec_driver_sql("BEGIN IMMEDIATE")
            context.configure(connection=connection, target_metadata=target_metadata,
                              compare_type=True)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
