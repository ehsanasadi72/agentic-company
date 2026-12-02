"""Turn one validated provider proposal into a scoped, durable read result.

This is an internal step, not a complete model loop. A dispatcher must first
reserve and claim its Run, then account for all provider steps before finishing.
"""
import json
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentic_company.db import ModelRunRow
from agentic_company.tool_models import ToolInvocationRow
from agentic_company.provider_results import ReadToolProposal
from agentic_company.tool_invocation import ToolInvocationError, invoke_workspace_read
from agentic_company.tool_registry import READ_TOOL_INPUTS


def tool_invocation_for_call(session, workspace_id: str, run_id: str, call_id: str):
    """Return the deterministic durable receipt for one provider tool-call ID."""
    request_key = str(uuid5(NAMESPACE_URL, f"{run_id}:{call_id}"))
    return session.scalar(select(ToolInvocationRow).where(
        ToolInvocationRow.workspace_id == workspace_id,
        ToolInvocationRow.run_id == run_id,
        ToolInvocationRow.request_key == request_key,
    ))


def execute_read_tool_step(session: Session, workspace_id: str, run_id: str,
                           grant_id: str, proposal: ReadToolProposal) -> dict:
    """Use a dispatcher-selected grant; the model cannot choose or enlarge it.

    The Run/call ID maps to one durable request key. Repeating the exact call
    revalidates source and grant; changed arguments conflict instead of
    consuming another grant call or returning a stale result.
    """
    if not isinstance(proposal, ReadToolProposal) or proposal.tool_key not in READ_TOOL_INPUTS:
        raise ToolInvocationError("TOOL_PROPOSAL_INVALID")
    run = session.scalar(select(ModelRunRow).where(
        ModelRunRow.id == run_id, ModelRunRow.workspace_id == workspace_id
    ).with_for_update().execution_options(populate_existing=True))
    if not run:
        raise ToolInvocationError("TOOL_SCOPE_DENIED")
    if run.stop_requested:
        raise ToolInvocationError(run.stop_reason or "RUN_CANCELLED")
    from agentic_company.native_work_policy import checked_native_work_policy
    from agentic_company.model_runs import ModelRunError
    try:
        policy = checked_native_work_policy(run, require_current=True)
    except ModelRunError as error:
        raise ToolInvocationError(error.code) from None
    if policy is not None:
        pin = next((pin for pin in policy.manifest.capabilities if pin.tool_key == proposal.tool_key), None)
        if pin is None or str(pin.grant_id) != grant_id:
            raise ToolInvocationError("TOOL_SCOPE_DENIED")
    elif run.tool_grant_id != grant_id:
        raise ToolInvocationError("TOOL_SCOPE_DENIED")
    try:
        model_id = json.loads(run.config_snapshot_json)["model_id"]
    except (TypeError, ValueError, KeyError):
        raise ToolInvocationError("TOOL_PROPOSAL_INVALID") from None
    if model_id != proposal.model_id:
        raise ToolInvocationError("TOOL_PROPOSAL_INVALID")
    request_key = str(uuid5(NAMESPACE_URL, run_id + ":" + proposal.call_id))
    result = invoke_workspace_read(session, workspace_id, run_id, grant_id,
                                    request_key, proposal.tool_key, proposal.arguments)
    return {"role": "tool", "tool_call_id": proposal.call_id,
            "content": json.dumps(result, ensure_ascii=False, sort_keys=True,
                                  separators=(",", ":"))}
