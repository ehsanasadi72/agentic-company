"""The effective Knowledge sources an Agent may use in a conversation."""
from dataclasses import dataclass
import json
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator
from sqlalchemy import select, update

from agentic_company.db import AgentProfileRow, ProjectRow
from agentic_company.knowledge_search import shared_source_ids

WORKSPACE = "workspace"
MAX_POLICY_SCOPES = 33


class KnowledgePolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_ids: list[UUID] = Field(max_length=32)
    suggest_references: StrictBool = False

    @field_validator("source_ids")
    @classmethod
    def unique_sources(cls, ids):
        if len(ids) != len(set(ids)):
            raise ValueError("Sources must be unique")
        return sorted(ids)


class KnowledgePolicyEdit(KnowledgePolicy):
    expected_revision: StrictInt = Field(ge=0)


@dataclass(frozen=True)
class EffectiveKnowledge:
    sources: frozenset[str] | None
    project_reviewed: bool = False
    suggest_references: bool = False

    def permits(self, source_ids) -> bool:
        return self.sources is None or all(str(source) in self.sources for source in source_ids)


def effective_knowledge(session, workspace_id: str, agent_id: str, project_id: str | None = None) -> EffectiveKnowledge:
    stored = session.execute(select(AgentProfileRow.knowledge_policy_json).where(
        AgentProfileRow.workspace_id == workspace_id, AgentProfileRow.id == agent_id)).first()
    if not stored:
        return EffectiveKnowledge(frozenset())
    try:
        policies = _policies(stored[0])
        workspace = policies.get(WORKSPACE)
        project = policies.get(project_id) if project_id else None
        selected = project or workspace
        if selected is None:
            return EffectiveKnowledge(None)
        ids = set(map(str, selected.source_ids))
        if project and workspace:
            ids.intersection_update(map(str, workspace.source_ids))
        # An unconfigured Project never inherits automatic attachment.
        return EffectiveKnowledge(frozenset(ids), project is not None,
                                  bool(ids and selected.suggest_references and (not project_id or project)))
    except (TypeError, ValueError):
        return EffectiveKnowledge(frozenset())


def _policies(raw):
    values = json.loads(raw) if raw is not None else {}
    if not isinstance(values, dict) or len(values) > MAX_POLICY_SCOPES:
        raise ValueError("Invalid Agent knowledge policy")
    if any(key != WORKSPACE and str(UUID(key)) != key for key in values):
        raise ValueError("Invalid Project key")
    return {key: KnowledgePolicy.model_validate(value) for key, value in values.items()}


def register_agent_knowledge_policy_routes(app, factory):
    route = "/api/workspaces/{workspace_id}/organization/agents/{agent_id}/knowledge-policy"

    def scope_for(session, workspace_id, agent_id, project_id):
        profile = session.get(AgentProfileRow, str(agent_id))
        if not profile or profile.workspace_id != workspace_id:
            raise HTTPException(404, "Agent not found")
        if project_id:
            project = session.get(ProjectRow, str(project_id))
            if not project or project.workspace_id != workspace_id or project.status != "active":
                raise HTTPException(404, "Project not found")
        try:
            policies = _policies(profile.knowledge_policy_json)
        except (TypeError, ValueError):
            raise HTTPException(409, "Stored knowledge policy is unavailable") from None
        return profile, policies, str(project_id) if project_id else WORKSPACE

    def view(profile, policies, key):
        policy = policies.get(key)
        return {"revision": profile.knowledge_policy_revision,
                "policy": policy.model_dump(mode="json") if policy is not None else None}

    @app.get(route)
    def read_policy(workspace_id: str, agent_id: UUID, project_id: UUID | None = None):
        with factory() as session:
            return view(*scope_for(session, workspace_id, agent_id, project_id))

    @app.put(route)
    def save_policy(workspace_id: str, agent_id: UUID, payload: KnowledgePolicyEdit, project_id: UUID | None = None):
        with factory.begin() as session:
            profile, policies, key = scope_for(session, workspace_id, agent_id, project_id)
            ids = set(map(str, payload.source_ids))
            if shared_source_ids(session, workspace_id, ids) != ids:
                raise HTTPException(404, "One or more knowledge sources are unavailable")
            if key not in policies and len(policies) >= MAX_POLICY_SCOPES:
                raise HTTPException(409, "Agent knowledge policy limit reached")
            policies[key] = KnowledgePolicy(source_ids=payload.source_ids,
                                            suggest_references=payload.suggest_references and bool(ids))
            result = session.execute(update(AgentProfileRow).where(
                AgentProfileRow.id == profile.id, AgentProfileRow.workspace_id == workspace_id,
                AgentProfileRow.knowledge_policy_revision == payload.expected_revision).values(
                    knowledge_policy_json=json.dumps({k: v.model_dump(mode="json") for k, v in policies.items()},
                                                     separators=(",", ":"), sort_keys=True),
                    knowledge_policy_revision=payload.expected_revision + 1))
            if result.rowcount != 1:
                raise HTTPException(409, "Knowledge policy changed. Refresh and review the scope.")
            session.refresh(profile)
            return view(profile, policies, key)
