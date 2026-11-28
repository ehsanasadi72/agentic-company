"""Counts for the resources this caller can actually open in a Workspace."""
from collections import defaultdict

from fastapi import FastAPI, HTTPException, Request
from sqlalchemy import and_, func, or_, select, union
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import (AgentProfileRow, ConversationRow, KnowledgeSourceRow, MissionTaskRow,
                         ProjectMissionLinkRow, ProjectRow, ProjectTaskLinkRow, WorkspaceRow)
from agentic_company.site_models import ProjectSiteLinkRow, SiteEnvironmentRow, SiteRow

SITE_PREVIEW_LIMIT = 8
LINK_PREVIEW_LIMIT = 48
OWNER_PREVIEW_LIMIT = 96


def site_overview(session, workspace_id):
    scope = (SiteRow.workspace_id == workspace_id, SiteRow.status == 'active')
    total = session.scalar(select(func.count()).select_from(SiteRow).where(*scope))
    sites = list(session.scalars(select(SiteRow).where(*scope).order_by(SiteRow.slug).limit(SITE_PREVIEW_LIMIT))) if total else []
    if not sites:
        return {'total': total, 'items': [], 'truncated': False}

    site_ids = [site.id for site in sites]
    environments = {(site_id, kind): count for site_id, kind, count in session.execute(select(
        SiteEnvironmentRow.site_id, SiteEnvironmentRow.kind, func.count()).where(
        SiteEnvironmentRow.workspace_id == workspace_id, SiteEnvironmentRow.status == 'active',
        SiteEnvironmentRow.site_id.in_(site_ids)).group_by(SiteEnvironmentRow.site_id, SiteEnvironmentRow.kind))}
    links = list(session.execute(select(ProjectSiteLinkRow.site_id, ProjectRow.id, ProjectRow.name).join(ProjectRow, and_(
        ProjectRow.workspace_id == ProjectSiteLinkRow.workspace_id, ProjectRow.id == ProjectSiteLinkRow.project_id)).where(
        ProjectSiteLinkRow.workspace_id == workspace_id, ProjectSiteLinkRow.site_id.in_(site_ids),
        ProjectRow.status == 'active').order_by(ProjectSiteLinkRow.site_id, ProjectRow.name, ProjectRow.id).limit(LINK_PREVIEW_LIMIT + 1)))
    project_ids = {project_id for _, project_id, _ in links[:LINK_PREVIEW_LIMIT]}
    owners = defaultdict(list)
    owner_truncated = False
    if project_ids:
        task_scope = (MissionTaskRow.workspace_id == workspace_id, MissionTaskRow.owner_agent_id.is_not(None))
        direct = select(ProjectTaskLinkRow.project_id, MissionTaskRow.owner_agent_id).join(MissionTaskRow, and_(
            MissionTaskRow.workspace_id == ProjectTaskLinkRow.workspace_id, MissionTaskRow.id == ProjectTaskLinkRow.task_id)).where(
            ProjectTaskLinkRow.workspace_id == workspace_id, ProjectTaskLinkRow.project_id.in_(project_ids), *task_scope)
        inherited = select(ProjectMissionLinkRow.project_id, MissionTaskRow.owner_agent_id).join(MissionTaskRow, and_(
            MissionTaskRow.workspace_id == ProjectMissionLinkRow.workspace_id, MissionTaskRow.mission_id == ProjectMissionLinkRow.mission_id)).where(
            ProjectMissionLinkRow.workspace_id == workspace_id, ProjectMissionLinkRow.project_id.in_(project_ids), *task_scope)
        assignments = union(direct, inherited).subquery()
        roster = list(session.execute(select(assignments.c.project_id, AgentProfileRow.id, AgentProfileRow.name).join(
            AgentProfileRow, AgentProfileRow.id == assignments.c.owner_agent_id).where(
            AgentProfileRow.workspace_id == workspace_id).order_by(assignments.c.project_id, AgentProfileRow.name,
                AgentProfileRow.id).limit(OWNER_PREVIEW_LIMIT + 1)))
        owner_truncated = len(roster) > OWNER_PREVIEW_LIMIT
        for project_id, agent_id, name in roster[:OWNER_PREVIEW_LIMIT]:
            owners[project_id].append({'id': agent_id, 'name': name})

    projects = defaultdict(list)
    for site_id, project_id, name in links[:LINK_PREVIEW_LIMIT]:
        projects[site_id].append({'id': project_id, 'name': name, 'agents': owners[project_id]})
    return {
        'total': total,
        'truncated': total > SITE_PREVIEW_LIMIT or len(links) > LINK_PREVIEW_LIMIT or owner_truncated,
        'items': [{
            'id': site.id, 'name': site.name,
            'staging_count': environments.get((site.id, 'staging'), 0),
            'production_count': environments.get((site.id, 'production'), 0),
            'projects': projects[site.id],
        } for site in sites],
    }


def register_workspace_overview_routes(app: FastAPI, factory: sessionmaker) -> None:
    @app.get('/api/workspaces/{workspace_id}/overview/resources')
    def resource_counts(workspace_id: str, request: Request):
        actor = principal(request)
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, 'Workspace not found')
            def count(model, *conditions):
                return session.scalar(select(func.count()).select_from(model).where(
                    model.workspace_id == workspace_id, *conditions))
            project_rows = list(session.scalars(select(ProjectRow).where(
                ProjectRow.workspace_id == workspace_id, ProjectRow.status == 'active').order_by(
                ProjectRow.created_at.desc(), ProjectRow.id.desc()).limit(5)))
            project_ids = [row.id for row in project_rows[:4]]
            mission_links = list(session.execute(select(
                ProjectMissionLinkRow.project_id, ProjectMissionLinkRow.mission_id).where(
                ProjectMissionLinkRow.workspace_id == workspace_id,
                ProjectMissionLinkRow.project_id.in_(project_ids)).order_by(
                ProjectMissionLinkRow.project_id, ProjectMissionLinkRow.mission_id).limit(81))) if project_ids else []
            task_links = list(session.execute(select(
                ProjectTaskLinkRow.project_id, ProjectTaskLinkRow.task_id).where(
                ProjectTaskLinkRow.workspace_id == workspace_id,
                ProjectTaskLinkRow.project_id.in_(project_ids)).order_by(
                ProjectTaskLinkRow.project_id, ProjectTaskLinkRow.task_id).limit(81))) if project_ids else []
            activity = dict(session.execute(select(MissionTaskRow.state, func.count()).where(
                MissionTaskRow.workspace_id == workspace_id,
                MissionTaskRow.state.in_(('active', 'human_in_progress', 'blocked'))).group_by(MissionTaskRow.state)).all())
            return {
                'my_conversations': count(ConversationRow, ConversationRow.owner_principal_id == actor),
                'standalone_tasks': count(MissionTaskRow, MissionTaskRow.mission_id.is_(None)),
                'visible_knowledge_sources': count(KnowledgeSourceRow,
                    KnowledgeSourceRow.status == 'active',
                    or_(KnowledgeSourceRow.owner_principal_id == actor,
                        KnowledgeSourceRow.visibility == 'workspace')),
                'work_projects': [{
                    'id': row.id, 'workspace_id': row.workspace_id, 'name': row.name, 'status': row.status,
                    'mission_ids': [mission_id for project_id, mission_id in mission_links[:80] if project_id == row.id],
                    'task_ids': [task_id for project_id, task_id in task_links[:80] if project_id == row.id],
                } for row in project_rows[:4]],
                'project_preview_truncated': len(project_rows) > 4 or len(mission_links) > 80 or len(task_links) > 80,
                'task_activity': {'in_progress': activity.get('active', 0) + activity.get('human_in_progress', 0),
                                  'blocked': activity.get('blocked', 0)},
                'sites': site_overview(session, workspace_id),
            }
