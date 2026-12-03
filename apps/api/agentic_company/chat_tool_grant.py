"""Validate the explicit read grant selected for one conversation Run."""
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from agentic_company.knowledge_search import shared_source_ids
from agentic_company.model_runs import ModelRunError
from agentic_company.model_run_calls import MAX_MODEL_CALLS
from agentic_company.tool_models import ToolGrantRow
from agentic_company.tool_registry import KNOWLEDGE_READ_KEYS, TOOLS, granted_knowledge_scope, valid_read_scope


def admitted_call_limit(grant: ToolGrantRow | None) -> int:
    return min(MAX_MODEL_CALLS, 1 + grant.max_calls - grant.used_calls) if grant else 1


def require_active_chat_grant(session: Session, workspace_id: str, agent_id: str,
                              grant_id: str, *, allow_exhausted: bool = False) -> ToolGrantRow:
    row = session.get(ToolGrantRow, grant_id, populate_existing=True)
    spec = TOOLS.get(row.tool_key) if row else None
    if (not row or row.workspace_id != workspace_id or row.agent_id != agent_id or
            row.state != "active" or spec is None or spec.effect != "read" or
            row.tool_version != spec.version or not valid_read_scope(row.tool_key, row.scope_json) or
            (not allow_exhausted and row.used_calls >= row.max_calls)):
        raise ModelRunError("TOOL_GRANT_UNAVAILABLE")
    if row.tool_key == "mcp.read":
        from agentic_company.mcp_read_invocation import granted_mcp_target, current_mcp_target
        target = granted_mcp_target(row.scope_json)
        if not target or not current_mcp_target(session, workspace_id, target):
            raise ModelRunError("TOOL_GRANT_UNAVAILABLE")
    expires = row.expires_at.replace(tzinfo=timezone.utc) if row.expires_at.tzinfo is None else row.expires_at
    if expires <= datetime.now(timezone.utc):
        raise ModelRunError("TOOL_GRANT_UNAVAILABLE")
    if row.tool_key in KNOWLEDGE_READ_KEYS and (scope := granted_knowledge_scope(row.scope_json)):
        sources = set(map(str, scope.source_ids))
        if shared_source_ids(session, workspace_id, sources) != sources:
            raise ModelRunError("TOOL_GRANT_UNAVAILABLE")
    return row
