"""Read-only, reauthorized provenance for one Task consultation model call."""
import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select

from agentic_company.advisory_payload import advisory_messages, advisory_messages_sha256
from agentic_company.call_context import checked_call_context
from agentic_company.db import (
    AdvisoryModelHandoffRow, AgentProfileRow, CollaborationRequestRow,
    MissionTaskConsultationRow, ModelRunRow, WorkspaceRow,
)
from agentic_company.model_run_calls import call_rows
from agentic_company.project_advisory import validate_advisory_project
from agentic_company.project_scope import ProjectScopeError, require_project_member
from agentic_company.project_scope_models import ProjectRunRow
from agentic_company.runtime_prompt_skills import select_prompt_skills
from agentic_company.task_context_packet import checked_handoff_packet


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def _unavailable(result, reason):
    return {**result, "availability": "unavailable", "reason": reason}


def consultation_context_view(session, workspace_id, mission_id, task_id,
                              collaboration_id, run_id, actor, *, secured):
    """Expose metadata only after exact work, current Project, and source checks.

    The route's existing Workspace read authorization is required. An earlier
    handoff is never substituted for the requested Run. Current source values
    are compared to the exact recorded digest before any source IDs or hashes
    are exposed. A changed input is not a reason to run the model again.
    """
    from agentic_company.collaboration_worker import _load_advisory_context
    from agentic_company.mission_tasks import approved_mission, task_or_404

    workspace = session.get(WorkspaceRow, workspace_id)
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    task = task_or_404(session, workspace_id, mission_id, task_id)
    link = session.scalar(select(MissionTaskConsultationRow).where(
        MissionTaskConsultationRow.workspace_id == workspace_id,
        MissionTaskConsultationRow.mission_id == mission_id,
        MissionTaskConsultationRow.task_id == task_id,
        MissionTaskConsultationRow.collaboration_id == collaboration_id,
    ))
    consultation = session.get(CollaborationRequestRow, collaboration_id)
    handoff = session.scalar(select(AdvisoryModelHandoffRow).where(
        AdvisoryModelHandoffRow.workspace_id == workspace_id,
        AdvisoryModelHandoffRow.collaboration_id == collaboration_id,
        AdvisoryModelHandoffRow.model_run_id == run_id,
    ))
    run = session.get(ModelRunRow, run_id)
    if (link is None or consultation is None or consultation.workspace_id != workspace_id or
            consultation.mission_id != mission_id or consultation.kind != "consult" or
            handoff is None or run is None or run.workspace_id != workspace_id or
            run.agent_id != handoff.agent_id or consultation.to_agent_id != handoff.agent_id):
        raise HTTPException(404, "Consultation Run not found")

    try:
        scope = validate_advisory_project(session, consultation, secured=secured)
        if scope is not None:
            require_project_member(session, workspace_id, scope[0], actor)
    except ProjectScopeError:
        raise HTTPException(404, "Consultation Run not found") from None
    binding = session.get(ProjectRunRow, run_id)
    if ((scope is None) != (binding is None) or
            (binding is not None and (binding.workspace_id != workspace_id or
                binding.conversation_id is not None or binding.advisory_project_id != scope[0] or
                binding.executor_version != scope[1]))):
        raise HTTPException(404, "Consultation Run not found")

    result = {
        "schema_version": 1,
        "kind": "consultation_context",
        "scope": {"workspace_id": workspace_id, "mission_id": mission_id,
                  "task_id": task_id, "collaboration_id": collaboration_id,
                  "run_id": run_id, "project_id": scope[0] if scope else None},
        "model_context_granted": False,
        "provider_receipt_proven_by_manifest": False,
    }
    calls = call_rows(session, run)
    if not calls:
        return {**result, "availability": "not_recorded"}
    if len(calls) != 1 or calls[0].sequence != 1:
        return _unavailable(result, "CALL_CONTEXT_INVALID")
    call = calls[0]
    result["send_state"] = "unknown" if call.state == "started" and run.state == "unknown" else call.state
    try:
        manifest = checked_call_context(run, call)
    except (ValueError, TypeError, AttributeError):
        return _unavailable(result, "CALL_CONTEXT_CHANGED")
    if manifest is None:
        return {**result, "availability": "not_recorded"}
    if (manifest.kind != "consultation" or manifest.tool_inputs or manifest.tool_count or
            manifest.messages_sha256 != handoff.payload_sha256 or
            manifest.context_sha256 != handoff.payload_sha256):
        return _unavailable(result, "HANDOFF_CONTEXT_CHANGED")

    try:
        mission, approved_sha = approved_mission(session, workspace_id, mission_id)
        agent = session.get(AgentProfileRow, run.agent_id, populate_existing=True)
        if (task.plan_sha256 != approved_sha or task.owner_agent_id != consultation.from_agent_id or
                agent is None or agent.workspace_id != workspace_id or not agent.enabled or
                agent.version != handoff.agent_version):
            raise ValueError("Current context changed")
        current = _load_advisory_context(session, consultation, agent, inspection=True)
        messages = advisory_messages(current)
        if advisory_messages_sha256(messages) != manifest.messages_sha256:
            raise ValueError("Current messages differ")
        packet = checked_handoff_packet(handoff)
        if packet != current.get("task_context_packet"):
            raise ValueError("Current Task context packet differs")
        # Resolve exact activated skill identities; never expose instructions.
        revisions, _ = select_prompt_skills(session, agent, "consultation")
        selected = [(row.slug, row.version, row.content_sha256) for row, _, _ in revisions]
        if selected != [(item["slug"], item["version"], item["content_sha256"])
                        for item in current["active_skills"]]:
            raise ValueError("Skill selection changed")
        sources = [
            {"kind": "mission_objective", "object_id": mission_id,
             "content_sha256": _digest(current["mission_objective"])},
            {"kind": "consultation_request", "object_id": collaboration_id,
             "content_sha256": _digest([current["purpose"], current["expected_result"]])},
            {"kind": "specialist_profile", "object_id": agent.id, "revision": agent.version,
             "content_sha256": _digest([current["specialist_role"], current["capabilities"]])},
        ]
        for revision, _, generation in revisions:
            sources.append({"kind": "skill", "object_id": revision.id,
                            "revision": revision.version, "current_generation": generation,
                            "content_sha256": revision.content_sha256})
        if current.get("delegated_return"):
            returned = current["delegated_return"]
            sources.append({"kind": "reviewed_child_return", "object_id": returned["child_task_id"],
                            "content_sha256": returned["receipt_sha256"]})
        if current.get("rework"):
            sources.append({"kind": "review_feedback", "object_id": task_id,
                            "revision": current["rework"]["version"],
                            "content_sha256": _digest(current["rework"])})
    except (HTTPException, ValueError, TypeError, AttributeError, KeyError, ProjectScopeError):
        return _unavailable(result, "CONSULTATION_SOURCES_CHANGED")

    return {**result, "availability": "current",
            "current_task_version": task.version,
            "current_approved_plan_sha256": approved_sha,
            "manifest_sha256": call.context_manifest_sha256,
            "task_context": ({"schema_version": packet["schema_version"],
                "sha256": handoff.task_context_sha256, "task_attempt": packet["task_attempt"],
                "contract_revision": packet["contract_revision"],
                "contract_sha256": packet["contract_sha256"],
                "dependency_count": len(packet["dependencies"])} if packet else None),
            "call": manifest.model_dump(mode="json"), "sources": sources}
