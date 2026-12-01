"""Recheck membership and a reviewed Project resource at execution boundaries."""
from sqlalchemy import select

from agentic_company.db import ProjectRow, RepositoryCheckoutRow
from agentic_company.project_scope_models import ProjectCheckoutRow, ProjectConversationRow, ProjectExecutorRow, ProjectRunRow
from agentic_company.security_models import WorkspaceMemberRow
from agentic_company.tool_registry import (KNOWLEDGE_READ_KEYS, REPOSITORY_INSPECT, WOO_CATALOG_READ,
                                    granted_catalog_target, granted_checkout_snapshot, granted_knowledge_scope)
from agentic_company.woo_catalog import agent_catalog_configured, agent_catalog_origin, read_credential


class ProjectScopeError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def get_project(session, workspace_id: str, project_id: str) -> ProjectRow:
    project = session.get(ProjectRow, project_id, populate_existing=True)
    if not project or project.workspace_id != workspace_id:
        raise ProjectScopeError("PROJECT_NOT_FOUND")
    return project


def require_project_executor(session, workspace_id: str, project_id: str, actor: str) -> ProjectExecutorRow:
    if get_project(session, workspace_id, project_id).status != "active":
        raise ProjectScopeError("PROJECT_ARCHIVED")
    return require_project_member(session, workspace_id, project_id, actor)


def require_project_member(session, workspace_id: str, project_id: str, actor: str) -> ProjectExecutorRow:
    from agentic_company.company_constitution import POLICY_VERSION, PolicyLayer, evaluate_policy

    membership = session.get(ProjectExecutorRow, (workspace_id, project_id, actor), populate_existing=True)
    workspace_member = session.get(WorkspaceMemberRow, (workspace_id, actor), populate_existing=True)
    # Local mode has one reserved operator principal; OIDC principals must retain a live Workspace grant.
    workspace_role = workspace_member.role if workspace_member else ("admin" if actor == "local-operator" else None)
    platform = PolicyLayer(
        level="platform", version=POLICY_VERSION,
        allow_actions=frozenset({"project.execute"}),
    )
    workspace = PolicyLayer(
        level="workspace", version="workspace-role-map/v1",
        allow_actions=frozenset({"project.execute"})
            if workspace_role in {"editor", "reviewer", "admin"} else frozenset(),
        scope_constraints=(("workspace_id", workspace_id),),
    )
    project = PolicyLayer(
        level="project", version="project-executor-live/v1",
        allow_actions=frozenset({"project.execute"}) if membership and membership.enabled else frozenset(),
        scope_constraints=(("workspace_id", workspace_id), ("project_id", project_id)),
    )
    decision = evaluate_policy(
        (platform, workspace, project), "project.execute",
        scope={"workspace_id": workspace_id, "project_id": project_id},
    )
    if not membership or not decision.allowed:
        raise ProjectScopeError("PROJECT_EXECUTION_DENIED")
    return membership


def checkout_revision(session, workspace_id: str, checkout_id: str) -> str | None:
    # Select only scope and binding metadata. This process never loads Git credentials.
    row = session.execute(select(RepositoryCheckoutRow.state, RepositoryCheckoutRow.revision_sha).where(
        RepositoryCheckoutRow.workspace_id == workspace_id, RepositoryCheckoutRow.id == checkout_id)).first()
    return row.revision_sha if row and row.state == "ready" else None


def require_project_checkout(session, workspace_id: str, project_id: str, checkout_id: str) -> ProjectCheckoutRow:
    link = session.get(ProjectCheckoutRow, (workspace_id, project_id, checkout_id), populate_existing=True)
    if not link or not link.enabled or link.revision_sha != checkout_revision(session, workspace_id, checkout_id):
        raise ProjectScopeError("PROJECT_TARGET_UNAVAILABLE")
    return link


def visible_project_scope(session, workspace_id: str, conversation_id: str) -> ProjectConversationRow | None:
    scope = session.get(ProjectConversationRow, conversation_id, populate_existing=True)
    if scope and scope.workspace_id != workspace_id:
        raise ProjectScopeError("PROJECT_EXECUTION_DENIED")
    return scope


def check_project_tool(session, workspace_id: str, link: ProjectCheckoutRow | None, grant, project_id: str) -> None:
    if grant is None:
        return
    if grant.tool_key == WOO_CATALOG_READ.key:
        target = granted_catalog_target(grant.scope_json)
        if not target or str(target.project_id) != project_id:
            raise ProjectScopeError("PROJECT_TOOL_SCOPE_DENIED")
        if not agent_catalog_configured():
            raise ProjectScopeError("PROJECT_CATALOG_CREDENTIAL_UNAVAILABLE")
        origin = agent_catalog_origin(session, workspace_id, target)
        if not origin:
            raise ProjectScopeError("PROJECT_TARGET_CHANGED")
        if not read_credential(workspace_id, str(target.environment_id), origin, for_agent=True):
            raise ProjectScopeError("PROJECT_CATALOG_CREDENTIAL_UNAVAILABLE")
        return
    if grant.tool_key in KNOWLEDGE_READ_KEYS:
        knowledge = granted_knowledge_scope(grant.scope_json)
        if knowledge and knowledge.project_id is not None and str(knowledge.project_id) == project_id:
            return
        raise ProjectScopeError("PROJECT_TOOL_SCOPE_DENIED")
    snapshot = granted_checkout_snapshot(grant.scope_json) if grant.tool_key == REPOSITORY_INSPECT.key else None
    if not snapshot or not link or str(snapshot.checkout_id) != link.checkout_id or snapshot.revision_sha != link.revision_sha:
        raise ProjectScopeError("PROJECT_TOOL_SCOPE_DENIED")


def reject_unscoped_project_tool(session, workspace_id: str, grant) -> None:
    if grant and grant.tool_key == WOO_CATALOG_READ.key:
        raise ProjectScopeError("PROJECT_TOOL_SCOPE_DENIED")
    if grant and grant.tool_key in KNOWLEDGE_READ_KEYS:
        knowledge = granted_knowledge_scope(grant.scope_json)
        if knowledge and knowledge.project_id is not None:
            raise ProjectScopeError("PROJECT_TOOL_SCOPE_DENIED")
    snapshot = granted_checkout_snapshot(grant.scope_json) if grant and grant.tool_key == REPOSITORY_INSPECT.key else None
    if snapshot and session.scalar(select(ProjectCheckoutRow.checkout_id).where(
            ProjectCheckoutRow.workspace_id == workspace_id,
            ProjectCheckoutRow.checkout_id == str(snapshot.checkout_id)).limit(1)):
        raise ProjectScopeError("PROJECT_TOOL_SCOPE_DENIED")


def validate_project_conversation(session, workspace_id: str, conversation_id: str, actor: str, *, grant=None):
    scope = visible_project_scope(session, workspace_id, conversation_id)
    if not scope:
        reject_unscoped_project_tool(session, workspace_id, grant)
        return None, None
    member = require_project_executor(session, workspace_id, scope.project_id, actor)
    link = None
    if scope.checkout_id:
        link = require_project_checkout(session, workspace_id, scope.project_id, scope.checkout_id)
        if link.version != scope.checkout_version or link.revision_sha != scope.checkout_revision_sha:
            raise ProjectScopeError("PROJECT_TARGET_CHANGED")
    check_project_tool(session, workspace_id, link, grant, scope.project_id)
    return scope, member


def validate_project_run(session, workspace_id: str, run_id: str, conversation_id: str, actor: str, *, grant=None):
    scope, member = validate_project_conversation(session, workspace_id, conversation_id, actor, grant=grant)
    binding = session.get(ProjectRunRow, run_id, populate_existing=True)
    if binding is None and scope is None:
        return
    if (not binding or not scope or not member or binding.workspace_id != workspace_id or
            binding.conversation_id != conversation_id or binding.executor_version != member.version):
        raise ProjectScopeError("PROJECT_RUN_SCOPE_CHANGED")
    return scope
