"""Pure, action-specific prerequisite snapshots; never a dispatch permission or quote."""

from datetime import datetime, timedelta, timezone
import os
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from agentic_company.assistant_images import DEFAULT_IMAGE_OUTPUT_TOKENS, quote_assistant_images
from agentic_company.assistant_intake import routed_agent
from agentic_company.authorized_routes import ROLES
from agentic_company.chat_admission import admission_for_agent
from agentic_company.chat_tool_grant import require_active_chat_grant
from agentic_company.chat_transcript import ChatTranscriptError, build_chat_transcript
from agentic_company.conversation_context import ConversationContextError
from agentic_company.db import (AgentProfileRow, ConversationRow, ConversationTurnRow, MissionRow,
    ProjectMissionLinkRow, WorkspaceAssistantRow, WorkspaceRow)
from agentic_company.mission_plan_model import latest_plan_outcome, plan_prompt, quote_plan
from agentic_company.mission_tasks import (MAX_ATTEMPTS, MAX_CONSULTATIONS_PER_TASK, agent_or_409,
    approved_mission, consultation_count, latest_consultation, pending_dependencies,
    require_task_capabilities, task_or_404)
from agentic_company.missions_api import MAX_PLAN_ATTEMPTS, require_new_attempt
from agentic_company.model_budgets import ModelBudgetError
from agentic_company.model_runs import ModelRunError
from agentic_company.model_runtime_config import ModelResolutionError
from agentic_company.project_advisory import advisory_projects, executor_version
from agentic_company.project_scope import (ProjectScopeError, require_project_executor,
    require_project_member, validate_project_conversation, visible_project_scope)
from agentic_company.security import request_principal
from agentic_company.runtime_prompt_skills import prompt_skills_for_agent
from agentic_company.skill_improvements import check_improvement_admission
from agentic_company.task_qa_bridge import trusted_task_inputs
from agentic_company.task_qa_flow import QAWorkflowBlocked
from agentic_company.task_qa_gate import UntrustedQAReceipt
from agentic_company.tool_models import ToolGrantRow


class ReadinessQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["save_task", "assistant_reply", "plan_mission", "consult_specialist",
                    "execute_task", "review_delivery"]
    agent_id: UUID | None = None
    conversation_id: UUID | None = None
    turn_id: UUID | None = None
    mission_id: UUID | None = None
    task_id: UUID | None = None
    tool_grant_id: UUID | None = None
    delivery_id: UUID | None = None
    revision: int | None = Field(default=None, ge=1)
    execution_kind: Literal["advisory", "code", "functional_qa"] | None = None

    @model_validator(mode="after")
    def valid_scope(self):
        permitted = {
            "save_task": set(),
            "assistant_reply": {"agent_id", "conversation_id", "turn_id", "tool_grant_id"},
            "plan_mission": {"mission_id", "agent_id"},
            "consult_specialist": {"mission_id", "task_id", "agent_id"},
            "execute_task": {"mission_id", "task_id", "execution_kind"},
            "review_delivery": {"delivery_id", "revision"},
        }[self.action]
        supplied = {key for key, value in self.model_dump(exclude={"action"}).items() if value is not None}
        if supplied - permitted:
            raise ValueError("Invalid action scope")
        if self.action == "assistant_reply":
            if ((self.turn_id or self.tool_grant_id) and not self.conversation_id
                    or self.conversation_id and self.agent_id):
                raise ValueError("Use the saved conversation scope")
        if self.action in {"plan_mission", "consult_specialist", "execute_task"} and not self.mission_id:
            raise ValueError("Mission required")
        if self.action in {"consult_specialist", "execute_task"} and not self.task_id:
            raise ValueError("Task required")
        if self.action == "execute_task" and not self.execution_kind:
            raise ValueError("Execution family required")
        if bool(self.delivery_id) != bool(self.revision):
            raise ValueError("Delivery revision pair required")
        return self


# This vocabulary is owned by the server. Exceptions and credentials never become UI copy.
CHECK_CODES = frozenset({
    "ACTION_ALLOWED", "WORKSPACE_ACTIVE", "PREREQUISITES_AVAILABLE", "ACTION_NOT_ALLOWED",
    "WORKSPACE_INACTIVE", "REQUEST_SCOPE_REQUIRED", "AGENT_REQUIRED", "AGENT_UNAVAILABLE",
    "MODEL_SETUP_REQUIRED", "CAPACITY_NOT_CONFIGURED", "PRICE_NOT_CONFIGURED",
    "BUDGET_NOT_CONFIGURED", "BUDGET_EXCEEDED", "PROJECT_EXECUTION_UNAVAILABLE",
    "PLAN_REVIEW_REQUIRED", "TASK_DEPENDENCIES_PENDING", "ATTEMPTS_EXHAUSTED",
    "OUTCOME_UNKNOWN", "EXACT_PREFLIGHT_REQUIRED", "CAPABILITY_NOT_IMPLEMENTED",
    "WORKSPACE_MODEL_QUOTA_EXCEEDED", "AGENT_MODEL_QUOTA_EXCEEDED", "PROJECT_MODEL_QUOTA_EXCEEDED",
})
LABEL_KEYS = {code: "readiness." + code.lower() for code in CHECK_CODES}
CONFIG_CODES = frozenset({"MODEL_SETUP_REQUIRED", "CAPACITY_NOT_CONFIGURED", "PRICE_NOT_CONFIGURED",
                         "BUDGET_NOT_CONFIGURED", "BUDGET_EXCEEDED", "WORKSPACE_INACTIVE"})
MODEL_ERRORS = {
    "AGENT_NOT_FOUND": "AGENT_UNAVAILABLE", "AGENT_DISABLED": "AGENT_UNAVAILABLE",
    **{code: "MODEL_SETUP_REQUIRED" for code in (
        "MODEL_NOT_CONFIGURED", "MODEL_DISABLED", "MODEL_INVALID", "CONNECTION_NOT_CONFIGURED",
        "CONNECTION_DISABLED", "CONNECTION_INVALID", "MODEL_CONNECTION_CHANGED", "TRANSPORT_UNSUPPORTED",
        "CREDENTIAL_UNAVAILABLE", "ATTACHMENT_MODEL_UNVERIFIED")},
    **{code: "CAPACITY_NOT_CONFIGURED" for code in ("CAPACITY_NOT_CONFIGURED", "CAPACITY_INVALID",
                                                  "TOKEN_BOUND_INVALID", "OUTPUT_LIMIT_INVALID")},
    "PRICE_NOT_CONFIGURED": "PRICE_NOT_CONFIGURED",
    "BUDGET_NOT_CONFIGURED": "BUDGET_NOT_CONFIGURED", "BUDGET_EXCEEDED": "BUDGET_EXCEEDED",
    "PROJECT_BUDGET_NOT_CONFIGURED": "BUDGET_NOT_CONFIGURED",
    "PROJECT_BUDGET_EXCEEDED": "BUDGET_EXCEEDED",
    **{code: code for code in ("WORKSPACE_MODEL_QUOTA_EXCEEDED", "AGENT_MODEL_QUOTA_EXCEEDED",
                              "PROJECT_MODEL_QUOTA_EXCEEDED")},
    "SKILL_AGENT_UNAVAILABLE": "AGENT_UNAVAILABLE",
    **{code: "EXACT_PREFLIGHT_REQUIRED" for code in ("TOOL_GRANT_UNAVAILABLE", "ATTACHMENT_INVALID",
        "ATTACHMENT_TYPE_UNSUPPORTED", "ATTACHMENT_INPUT_TOO_LARGE",
        "ACTIVE_SKILL_INTEGRITY_FAILED", "SKILL_CONTEXT_TOO_LARGE")},
}
PREFLIGHT = {"save_task": None, "assistant_reply": "conversation", "plan_mission": "mission_plan",
             "consult_specialist": "task_consultation", "review_delivery": "document_review"}
EXECUTION_PREFLIGHT = {"advisory": "task_dispatch", "code": "task_development",
                      "functional_qa": "task_functional_qa"}


def check(code, status="blocked", *, preflight=None, scope=None):
    result = {"code": code, "status": status, "label_key": LABEL_KEYS[code]}
    if status in {"blocked", "unknown"}:
        if code in CONFIG_CODES or code == "ACTION_NOT_ALLOWED":
            result["remediation"] = {"kind": "ask_admin"}
        elif code in {"AGENT_REQUIRED", "AGENT_UNAVAILABLE"}:
            result["remediation"] = {"kind": "select_agent"}
        elif preflight and code != "CAPABILITY_NOT_IMPLEMENTED":
            result["remediation"] = {"kind": "open_route", "route_key": preflight, "scope": dict(scope or {})}
    return result


def model_check(error, *, preflight, scope):
    code = MODEL_ERRORS.get(error.code)
    return check(code or "EXACT_PREFLIGHT_REQUIRED", "blocked" if code else "unknown",
                 preflight=preflight, scope=scope)


def scoped_row(session, row_type, row_id, wid):
    row = session.get(row_type, str(row_id))
    if row is None or row.workspace_id != wid:
        raise HTTPException(404, "Readiness resource not found")
    return row


def load_scope(session, wid, query, actor):
    """Authorize object scope even though conversation IDs are query parameters here."""
    scope = {"workspace_id": wid}
    targets = {}
    for field, row_type in (("agent_id", AgentProfileRow), ("mission_id", MissionRow),
                            ("conversation_id", ConversationRow)):
        if value := getattr(query, field):
            targets[field] = row = scoped_row(session, row_type, value, wid)
            scope[field] = row.id
    conversation = targets.get("conversation_id")
    if conversation:
        if conversation.owner_principal_id != actor:
            raise HTTPException(404, "Readiness resource not found")
        try:
            binding = visible_project_scope(session, wid, conversation.id)
            if binding:
                require_project_member(session, wid, binding.project_id, actor)
                scope["project_id"] = binding.project_id
        except ProjectScopeError:
            raise HTTPException(404, "Readiness resource not found") from None
        if query.turn_id:
            turn = scoped_row(session, ConversationTurnRow, query.turn_id, wid)
            if turn.conversation_id != conversation.id:
                raise HTTPException(404, "Readiness resource not found")
            scope["turn_id"], targets["turn_id"] = turn.id, turn
        if query.tool_grant_id:
            grant = scoped_row(session, ToolGrantRow, query.tool_grant_id, wid)
            if grant.agent_id != conversation.agent_id:
                raise HTTPException(404, "Readiness resource not found")
            scope["tool_grant_id"] = grant.id
    if query.task_id:
        task = task_or_404(session, wid, str(query.mission_id), str(query.task_id))
        scope["task_id"], targets["task_id"] = task.id, task
    return scope, targets


def assistant_checks(session, wid, query, actor, scope, targets):
    conversation, turn = targets.get("conversation_id"), targets.get("turn_id")
    agent = targets.get("agent_id")
    if conversation:
        if not conversation.agent_id:
            return [check("AGENT_REQUIRED")]
        agent = session.get(AgentProfileRow, conversation.agent_id)
    elif agent is None:
        agents = session.scalars(select(AgentProfileRow).where(AgentProfileRow.workspace_id == wid)).all()
        try:
            chosen = routed_agent(session, wid, agents)
            agent = next(row for row in agents if row.id == chosen)
        except HTTPException:
            default = session.get(WorkspaceAssistantRow, wid)
            code = ("AGENT_UNAVAILABLE" if default and default.agent_id else
                    "MODEL_SETUP_REQUIRED" if any(row.enabled for row in agents) else "AGENT_REQUIRED")
            return [check(code)]
    if not agent or agent.workspace_id != wid or not agent.enabled:
        return [check("AGENT_UNAVAILABLE")]
    scope["agent_id"] = agent.id
    try:
        grant = (require_active_chat_grant(session, wid, agent.id, str(query.tool_grant_id))
                 if query.tool_grant_id else None)
        if conversation:
            validate_project_conversation(session, wid, conversation.id, actor, grant=grant)
        if turn and (turn.state != "blocked" or turn.run_id):
            return [check("OUTCOME_UNKNOWN" if turn.state == "unknown" else "EXACT_PREFLIGHT_REQUIRED",
                          preflight="conversation", scope=scope)]
        images = quote_assistant_images(session, conversation, turn) if turn else None
        if images and grant:
            return [check("EXACT_PREFLIGHT_REQUIRED", preflight="conversation", scope=scope)]
        transcript = None
        if turn:
            check_improvement_admission(session, wid, turn.id, extra_context=bool(grant or images))
            transcript = build_chat_transcript(session, wid, conversation.id, actor, turn.message_id)
        admission = admission_for_agent(session, wid, agent.id,
            tool_grant_id=str(query.tool_grant_id) if grant else None, project_id=scope.get("project_id"),
            **({"default_output_tokens": DEFAULT_IMAGE_OUTPUT_TOKENS} if images else {}))
        skills = prompt_skills_for_agent(session, wid, agent.id, "conversation")
        if transcript:
            skills.messages([{"role": item.role, "content": item.content} for item in transcript.items],
                            admission.input_token_bound // admission.model_call_limit)
    except ProjectScopeError:
        return [check("PROJECT_EXECUTION_UNAVAILABLE", preflight="conversation", scope=scope)]
    except (ModelResolutionError, ModelRunError, ModelBudgetError) as error:
        return [model_check(error, preflight="conversation", scope=scope)]
    except (ChatTranscriptError, ConversationContextError, HTTPException):
        return [check("EXACT_PREFLIGHT_REQUIRED", preflight="conversation", scope=scope)]
    checks = [check("PREREQUISITES_AVAILABLE", "passed")]
    if not turn:
        checks.append(check("REQUEST_SCOPE_REQUIRED", "unknown", preflight="conversation", scope=scope))
    return checks


def plan_checks(session, wid, query, actor, scope, targets):
    mission = targets["mission_id"]
    try:
        require_new_attempt(session, mission)
    except HTTPException:
        outcome = latest_plan_outcome(session, mission)
        code = ("OUTCOME_UNKNOWN" if outcome == "unknown" else
                "ATTEMPTS_EXHAUSTED" if mission.attempts >= MAX_PLAN_ATTEMPTS else
                "PLAN_REVIEW_REQUIRED" if mission.proposal_json else "EXACT_PREFLIGHT_REQUIRED")
        return [check(code, preflight="mission_plan", scope=scope)]
    if not query.agent_id:
        return [check("AGENT_REQUIRED")]
    if not targets["agent_id"].enabled:
        return [check("AGENT_UNAVAILABLE")]
    projects = session.scalars(select(ProjectMissionLinkRow.project_id).where(
        ProjectMissionLinkRow.workspace_id == wid, ProjectMissionLinkRow.mission_id == mission.id).limit(2)).all()
    try:
        if len(projects) > 1:
            raise ProjectScopeError("PROJECT_EXECUTION_DENIED")
        if projects:
            require_project_executor(session, wid, projects[0], actor)
            scope["project_id"] = projects[0]
        _, admission = quote_plan(session, mission, actor, query.agent_id)
        prompt_skills_for_agent(session, wid, str(query.agent_id), "planning").messages(
            [{"role": "user", "content": plan_prompt(mission.objective)}],
            admission.input_token_bound // admission.model_call_limit)
    except ProjectScopeError:
        return [check("PROJECT_EXECUTION_UNAVAILABLE", preflight="mission_plan", scope=scope)]
    except ModelRunError as error:
        return [model_check(error, preflight="mission_plan", scope=scope)]
    except HTTPException as error:
        code = MODEL_ERRORS.get(error.detail) if isinstance(error.detail, str) else None
        if error.detail == "Agent model or budget is unavailable":
            code = "MODEL_SETUP_REQUIRED"
        return [check(code or "EXACT_PREFLIGHT_REQUIRED", "blocked" if code or error.status_code == 413 else "unknown",
                      preflight="mission_plan", scope=scope)]
    return [check("PREREQUISITES_AVAILABLE", "passed")]


def task_checks(session, wid, query, actor, scope, targets, *, secured):
    task = targets["task_id"]
    preflight = ("task_consultation" if query.action == "consult_specialist"
                 else EXECUTION_PREFLIGHT[query.execution_kind])
    def blocked(code, status="blocked"):
        return [check(code, status, preflight=preflight, scope=scope)]
    try:
        mission, plan_sha = approved_mission(session, wid, task.mission_id)
    except HTTPException:
        return blocked("PLAN_REVIEW_REQUIRED")
    if task.plan_sha256 != plan_sha:
        return blocked("PLAN_REVIEW_REQUIRED")
    if query.action == "consult_specialist":
        if task.state != "active":
            return blocked("EXACT_PREFLIGHT_REQUIRED")
        if not task.owner_agent_id:
            return blocked("AGENT_REQUIRED")
        try:
            owner = agent_or_409(session, wid, task.owner_agent_id)
        except HTTPException:
            return blocked("AGENT_UNAVAILABLE")
        if not query.agent_id:
            return blocked("AGENT_REQUIRED")
        specialist = targets["agent_id"]
        if not specialist.enabled or specialist.id == owner.id:
            return blocked("AGENT_UNAVAILABLE")
        latest = latest_consultation(session, task.id)
        if latest and latest.error_code == "CONSULTATION_OUTCOME_UNKNOWN":
            return blocked("OUTCOME_UNKNOWN")
        if latest and latest.state == "waiting":
            return blocked("EXACT_PREFLIGHT_REQUIRED")
        if consultation_count(session, task) >= MAX_CONSULTATIONS_PER_TASK:
            return blocked("ATTEMPTS_EXHAUSTED")
        projects = advisory_projects(session, wid, task.mission_id, task.id)
        try:
            if len(projects) > 1:
                raise ProjectScopeError("PROJECT_EXECUTION_DENIED")
            if projects:
                executor_version(session, wid, projects[0], actor, secured=secured)
                scope["project_id"] = projects[0]
            admission_for_agent(session, wid, specialist.id, project_id=scope.get("project_id"))
        except ProjectScopeError:
            return blocked("PROJECT_EXECUTION_UNAVAILABLE")
        except (ModelResolutionError, ModelRunError, ModelBudgetError) as error:
            return [model_check(error, preflight=preflight, scope=scope)]
        # A continuation needs exact rework/return evidence supplied to the existing mutation.
        return blocked("EXACT_PREFLIGHT_REQUIRED", "unknown") if latest else [check("PREREQUISITES_AVAILABLE", "passed")]
    if query.execution_kind == "functional_qa":
        if os.environ.get("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA") != "true":
            return blocked("EXACT_PREFLIGHT_REQUIRED")
        try:
            trusted_task_inputs(session, wid, task.mission_id, task.id)
        except (QAWorkflowBlocked, UntrustedQAReceipt, HTTPException):
            return blocked("EXACT_PREFLIGHT_REQUIRED")
    elif query.execution_kind == "code":
        if task.state != "active" or mission.state != "approved":
            return blocked("EXACT_PREFLIGHT_REQUIRED")
        if not task.owner_agent_id:
            return blocked("AGENT_REQUIRED")
        try:
            agent_or_409(session, wid, task.owner_agent_id)
        except HTTPException:
            return blocked("AGENT_UNAVAILABLE")
    else:
        if task.state != "pending":
            return blocked("EXACT_PREFLIGHT_REQUIRED")
        if task.attempts >= MAX_ATTEMPTS:
            return blocked("ATTEMPTS_EXHAUSTED")
        if pending_dependencies(session, task):
            return blocked("TASK_DEPENDENCIES_PENDING")
        latest = latest_consultation(session, task.id)
        if latest:
            return blocked("OUTCOME_UNKNOWN" if latest.error_code == "CONSULTATION_OUTCOME_UNKNOWN"
                           else "EXACT_PREFLIGHT_REQUIRED")
        # The dispatcher can assign an owner using the requested capability policy.
        # With no such payload, an unassigned pending task is unresolved, not denied.
        if task.owner_agent_id:
            try:
                require_task_capabilities(agent_or_409(session, wid, task.owner_agent_id), task)
            except HTTPException:
                return blocked("AGENT_UNAVAILABLE")
    # Dispatch needs a chosen specialist capability; development needs an exact file/worktree;
    # QA also needs a pinned recipe/worker. None is provided by this summary's scope.
    return blocked("EXACT_PREFLIGHT_REQUIRED", "unknown")


def action_readiness(session, wid, query, *, actor, role, secured):
    workspace = session.get(WorkspaceRow, wid)
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    scope, targets = load_scope(session, wid, query, actor)
    preflight = EXECUTION_PREFLIGHT[query.execution_kind] if query.action == "execute_task" else PREFLIGHT[query.action]
    supported = query.action != "review_delivery"
    required_role = "review" if query.action == "review_delivery" else "edit"
    authorization = "allowed" if role in ROLES[required_role] else "denied"
    if authorization == "denied":
        checks = [check("ACTION_NOT_ALLOWED")]
    elif not supported:
        authorization = "unknown"
        checks = [check("CAPABILITY_NOT_IMPLEMENTED", "unknown")]
    elif workspace.archived_at is not None:
        checks = [check("WORKSPACE_INACTIVE")]
    else:
        checks = [check("ACTION_ALLOWED", "passed"), check("WORKSPACE_ACTIVE", "passed")]
        if query.action == "assistant_reply":
            checks += assistant_checks(session, wid, query, actor, scope, targets)
        elif query.action == "plan_mission":
            checks += plan_checks(session, wid, query, actor, scope, targets)
        elif query.action in {"consult_specialist", "execute_task"}:
            checks += task_checks(session, wid, query, actor, scope, targets, secured=secured)
        if any(item["code"] == "REQUEST_SCOPE_REQUIRED" for item in checks):
            authorization = "unknown"
    readiness = ("blocked" if any(item["status"] == "blocked" for item in checks) else
                 "unknown" if any(item["status"] == "unknown" for item in checks) else "ready")
    now = datetime.now(timezone.utc)
    result = {"schema_version": 1, "action": query.action, "scope": scope, "supported": supported,
              "authorization": authorization, "readiness": readiness, "observed_at": now,
              "stale_after": now + timedelta(seconds=30), "checks": checks, "preflight_kind": preflight}
    if query.execution_kind:
        result["execution_kind"] = query.execution_kind
    return result


def register_action_readiness_routes(app: FastAPI, factory: sessionmaker):
    @app.get("/api/workspaces/{workspace_id}/action-readiness")
    def readiness(workspace_id: str, request: Request, response: Response):
        # Reject repeated parameters as well as unknown keys; never reflect submitted values.
        try:
            if len(request.query_params.multi_items()) != len(request.query_params):
                raise ValueError("Repeated parameter")
            query = ReadinessQuery.model_validate(dict(request.query_params))
        except (ValidationError, ValueError):
            raise HTTPException(422, {"code": "INVALID_READINESS_SCOPE"},
                                headers={"Cache-Control": "no-store"}) from None
        security = request.app.state.security
        actor = request_principal(request)
        role = security.role(workspace_id, request.state.principal) if security.enabled else "admin"
        response.headers["Cache-Control"] = "no-store"
        with factory() as session, session.no_autoflush:
            try:
                return action_readiness(session, workspace_id, query, actor=actor, role=role, secured=security.enabled)
            except HTTPException as error:
                error.headers = {**(error.headers or {}), "Cache-Control": "no-store"}
                raise
