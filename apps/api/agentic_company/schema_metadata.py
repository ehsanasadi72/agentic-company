"""Canonical ORM metadata for migrations and standalone database checks."""

from agentic_company.db import Base
from agentic_company import (  # noqa: F401
    a2a_observation_models,
    conversation_compaction_models,
    external_operation_models,
    goal_schedule_models,
    improvement_change_models,
    interop_provenance_models,
    m7_evaluation_models,
    managed_identity_models,
    memory_proposal_models,
    mission_delivery_models,
    model_unknown_close,
    plan_revisions,
    process_improvement_models,
    project_scope_models,
    registry_skill_models,
    review_app_session_models,
    routine_admission_models,
    routine_models,
    run_events,
    security_models,
    service_identity_models,
    site_models,
    task_native_models,
    task_qa_flow,
    task_qa_registry,
    tool_models,
    ux_models,
    version_control_models,
    work_discussion_models,
    workbench_job_models,
    workspace_invitation_models,
)

metadata = Base.metadata
