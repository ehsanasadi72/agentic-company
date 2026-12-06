"""Bounded reservation admission shared by every native model Run.

Admission callers hold the Workspace budget fence before counting and reserving.
Unknown provider outcomes retain their slot until authoritative settlement.
Read-only quota projections are snapshots, not permission to dispatch.
"""
from sqlalchemy import and_, func, select

from agentic_company.db import ModelBudgetReservationRow, ModelRunRow
from agentic_company.project_scope_models import ProjectConversationRow, ProjectRunRow

# Installation policy, not user-editable or inferred from money. Each Agent
# and Project occupies part of the Workspace ceiling, never an extra allowance.
MAX_OUTSTANDING_MODEL_RESERVATIONS = 64
MAX_AGENT_MODEL_RESERVATIONS = 16
MAX_PROJECT_MODEL_RESERVATIONS = 32


def _reserved(workspace_id):
    return select(ModelBudgetReservationRow.run_id).where(
        ModelBudgetReservationRow.workspace_id == workspace_id,
        ModelBudgetReservationRow.state == "reserved",
    )


def _project_reservations(statement):
    return (statement.join(ProjectRunRow, and_(
        ProjectRunRow.workspace_id == ModelBudgetReservationRow.workspace_id,
        ProjectRunRow.run_id == ModelBudgetReservationRow.run_id,
    )).outerjoin(ProjectConversationRow, and_(
        ProjectConversationRow.workspace_id == ProjectRunRow.workspace_id,
        ProjectConversationRow.conversation_id == ProjectRunRow.conversation_id,
    )))


def _project_identity():
    return func.coalesce(ProjectRunRow.advisory_project_id, ProjectConversationRow.project_id)


def outstanding_model_reservations(session, workspace_id: str, *, agent_id=None, project_id=None) -> int:
    query = _reserved(workspace_id)
    if agent_id is not None:
        query = query.join(ModelRunRow, and_(
            ModelRunRow.workspace_id == ModelBudgetReservationRow.workspace_id,
            ModelRunRow.id == ModelBudgetReservationRow.run_id,
        )).where(ModelRunRow.agent_id == agent_id)
    if project_id is not None:
        query = _project_reservations(query).where(_project_identity() == project_id)
    return int(session.scalar(select(func.count()).select_from(query.subquery())) or 0)


def model_admission_available(session, workspace_id: str) -> bool:
    return outstanding_model_reservations(session, workspace_id) < MAX_OUTSTANDING_MODEL_RESERVATIONS


def model_admission_blocker(session, workspace_id, *, agent_id=None, project_id=None):
    """Report the first exhausted shared or scoped reservation limit."""
    if not model_admission_available(session, workspace_id):
        return "WORKSPACE_MODEL_QUOTA_EXCEEDED"
    if agent_id is not None and outstanding_model_reservations(
            session, workspace_id, agent_id=agent_id) >= MAX_AGENT_MODEL_RESERVATIONS:
        return "AGENT_MODEL_QUOTA_EXCEEDED"
    if project_id is not None and outstanding_model_reservations(
            session, workspace_id, project_id=project_id) >= MAX_PROJECT_MODEL_RESERVATIONS:
        return "PROJECT_MODEL_QUOTA_EXCEEDED"
    return None


def _group_summary(session, grouped, limit):
    rows = grouped.subquery()
    peak, exhausted = session.execute(select(
        func.max(rows.c.outstanding),
        func.count().filter(rows.c.outstanding >= limit),
    ).select_from(rows)).one()
    return {"limit_per_scope": limit, "peak_outstanding": int(peak or 0),
            "scopes_at_limit": int(exhausted or 0)}


def model_quota_summary(session, workspace_id):
    """Redacted aggregate diagnostics; do not expose private scope identifiers."""
    count = func.count(ModelBudgetReservationRow.run_id).label("outstanding")
    reserved = _reserved(workspace_id)
    agents = reserved.join(ModelRunRow, and_(
        ModelRunRow.workspace_id == ModelBudgetReservationRow.workspace_id,
        ModelRunRow.id == ModelBudgetReservationRow.run_id,
    )).with_only_columns(ModelRunRow.agent_id, count).group_by(ModelRunRow.agent_id)
    project_id = _project_identity()
    projects = (_project_reservations(reserved)
                .where(project_id.is_not(None))
                .with_only_columns(project_id.label("project_id"), count).group_by(project_id))
    outstanding = outstanding_model_reservations(session, workspace_id)
    return {"limit": MAX_OUTSTANDING_MODEL_RESERVATIONS, "outstanding_reservations": outstanding,
            "available": max(0, MAX_OUTSTANDING_MODEL_RESERVATIONS - outstanding),
            "agents": _group_summary(session, agents, MAX_AGENT_MODEL_RESERVATIONS),
            "projects": _group_summary(session, projects, MAX_PROJECT_MODEL_RESERVATIONS)}
