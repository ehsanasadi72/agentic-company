"""Pin the Project and human authority behind a consultation."""
from fastapi import HTTPException
from sqlalchemy import select, union

from agentic_company.db import MissionTaskConsultationRow, ProjectMissionLinkRow, ProjectTaskLinkRow
from agentic_company.project_scope import ProjectScopeError, require_project_executor
from agentic_company.project_scope_models import AdvisoryProjectScopeRow
from agentic_company.security_models import WorkspaceMemberRow


def advisory_projects(session, workspace_id, mission_id, task_id):
    return session.scalars(union(
        select(ProjectMissionLinkRow.project_id).where(ProjectMissionLinkRow.workspace_id == workspace_id,
                                                      ProjectMissionLinkRow.mission_id == mission_id),
        select(ProjectTaskLinkRow.project_id).where(ProjectTaskLinkRow.workspace_id == workspace_id,
                                                   ProjectTaskLinkRow.task_id == task_id),
    ).limit(2)).all()


def executor_version(session, workspace_id, project_id, principal_id, *, secured):
    if secured:
        role = session.scalar(select(WorkspaceMemberRow.role).where(
            WorkspaceMemberRow.workspace_id == workspace_id, WorkspaceMemberRow.principal_id == principal_id))
        if role not in {"admin", "editor"}:
            raise ProjectScopeError("PROJECT_EXECUTION_DENIED")
    elif principal_id != "local-operator":
        raise ProjectScopeError("PROJECT_EXECUTION_DENIED")
    return require_project_executor(session, workspace_id, project_id, principal_id).version


def pin_advisory_project(session, request, task_id, principal_id, *, secured):
    projects = advisory_projects(session, request.workspace_id, request.mission_id, task_id)
    if not projects:
        return
    if len(projects) != 1:
        raise HTTPException(409, "Consultation has conflicting Project links")
    project_id = projects[0]
    try:
        version = executor_version(session, request.workspace_id, project_id, principal_id, secured=secured)
    except ProjectScopeError as error:
        raise HTTPException(403, error.code) from None
    session.add(AdvisoryProjectScopeRow(workspace_id=request.workspace_id, collaboration_id=request.id,
                                        project_id=project_id, principal_id=principal_id, executor_version=version))


def task_for_consultation(session, request):
    return session.scalar(select(MissionTaskConsultationRow.task_id).where(
        MissionTaskConsultationRow.workspace_id == request.workspace_id,
        MissionTaskConsultationRow.mission_id == request.mission_id,
        MissionTaskConsultationRow.collaboration_id == request.id))


def validate_advisory_project(session, request, *, secured):
    scope = session.get(AdvisoryProjectScopeRow, (request.workspace_id, request.id))
    projects = advisory_projects(session, request.workspace_id, request.mission_id,
                                 task_for_consultation(session, request))
    if projects != ([scope.project_id] if scope else []):
        raise ProjectScopeError("ADVISORY_PROJECT_SCOPE_CHANGED")
    if scope is None:
        return None
    try:
        version = executor_version(session, scope.workspace_id, scope.project_id, scope.principal_id, secured=secured)
    except ProjectScopeError:
        raise ProjectScopeError("ADVISORY_PROJECT_ACCESS_CHANGED") from None
    if version != scope.executor_version:
        raise ProjectScopeError("ADVISORY_PROJECT_ACCESS_CHANGED")
    return scope.project_id, version
