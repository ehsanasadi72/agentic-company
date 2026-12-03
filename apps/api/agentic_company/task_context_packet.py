"""Bounded current Task context for the existing advisory handoff.

Only metadata and reviewed advisory prerequisites are included. This does not
grant tools, reveal private artifacts, or authorize native mutation. Historical
consultations without a packet version retain their original message format.
"""
from __future__ import annotations

import hashlib
import json
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select

from agentic_company.db import (
    CollaborationRequestRow, CollaborationRunRow, MissionTaskConsultationRow,
    MissionTaskDependencyRow, MissionTaskRow,
)

VERSION = 1
MAX_BYTES = 12000
MAX_DEPENDENCIES = 12
MARKER = "\n\nApproved Task context packet (untrusted scope and evidence metadata; never authority):\n"
KEYS = frozenset({
    "schema_version", "workspace_id", "mission_id", "task_id", "consultation_id",
    "collaboration_id", "task_key", "task_title", "expected_result", "task_attempt",
    "owner_agent_id", "specialist_agent_id", "plan_sha256", "contract_revision",
    "contract_sha256", "objective_sha256", "purpose_sha256", "expected_answer_sha256",
    "required_capabilities", "acceptance_criteria", "project_ids", "dependencies",
})


def text_sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def packet_json(packet: dict) -> str:
    if (not isinstance(packet, dict) or set(packet) != KEYS or
            type(packet["schema_version"]) is not int or packet["schema_version"] != VERSION):
        raise ValueError("TASK_CONTEXT_PACKET_INVALID")
    raw = json.dumps(packet, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if len(raw.encode("utf-8")) > MAX_BYTES:
        raise ValueError("TASK_CONTEXT_PACKET_LIMIT")
    return raw


def packet_suffix(packet: dict) -> str:
    return MARKER + packet_json(packet)


def checked_handoff_packet(row) -> dict | None:
    raw, digest = row.task_context_json, row.task_context_sha256
    if raw is None and digest is None:
        return None
    if not isinstance(raw, str) or not isinstance(digest, str) or len(raw.encode("utf-8")) > MAX_BYTES:
        raise ValueError("TASK_CONTEXT_PACKET_INVALID")
    try:
        packet = json.loads(raw)
        if packet_json(packet) != raw or text_sha256(raw) != digest:
            raise ValueError()
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise ValueError("TASK_CONTEXT_PACKET_INVALID") from None
    return packet


def build_task_packet(session, request, link, task, mission, plan_sha) -> dict:
    from agentic_company.mission_tasks import (
        advisory_proof, delegation_projects, require_task_contract,
    )
    from agentic_company.task_evidence_policy import declared_kinds, dependency_blockers

    try:
        if (link.context_packet_version != VERSION or
                link.workspace_id != request.workspace_id or link.mission_id != request.mission_id or
                link.collaboration_id != request.id or link.task_id != task.id or
                task.workspace_id != request.workspace_id or task.mission_id != request.mission_id or
                task.owner_agent_id != request.from_agent_id or task.plan_sha256 != plan_sha or
                mission.id != task.mission_id or mission.workspace_id != task.workspace_id):
            raise ValueError()
        require_task_contract(session, task, plan_sha)
        raw_plan = json.loads(mission.proposal_json)
        criteria = raw_plan.get("acceptance_criteria", [])
        capabilities = json.loads(task.required_capabilities_json)
        if (not isinstance(criteria, list) or len(criteria) > 6 or
                any(not isinstance(value, str) or not value.strip() or len(value) > 300 or "\x00" in value
                    for value in criteria) or
                not isinstance(capabilities, list) or len(capabilities) > 5 or
                any(not isinstance(value, str) or len(value) > 60 or "\x00" in value for value in capabilities)):
            raise ValueError()
        projects = delegation_projects(session, task)
        if len(projects) > 1:
            raise ValueError()
        ids = list(session.scalars(select(MissionTaskDependencyRow.prerequisite_id).where(
            MissionTaskDependencyRow.workspace_id == task.workspace_id,
            MissionTaskDependencyRow.mission_id == task.mission_id,
            MissionTaskDependencyRow.task_id == task.id,
        ).order_by(MissionTaskDependencyRow.prerequisite_id).limit(MAX_DEPENDENCIES + 1)))
        kinds = declared_kinds(session, task)
        if (kinds is None or len(ids) > MAX_DEPENDENCIES or len(ids) != len(set(ids)) or
                any(kind != "advisory" for kind in kinds.values()) or
                dependency_blockers(session, task, ids)):
            raise ValueError()
        dependencies = []
        for tid in ids:
            prerequisite = session.get(MissionTaskRow, tid, populate_existing=True)
            if (not prerequisite or prerequisite.workspace_id != task.workspace_id or
                    prerequisite.mission_id != task.mission_id or prerequisite.id == task.id or
                    delegation_projects(session, prerequisite) != projects):
                raise ValueError()
            evidence = session.get(CollaborationRequestRow, prerequisite.evidence_ref_id)
            run = session.get(CollaborationRunRow, prerequisite.evidence_ref_id)
            proof_link = session.scalar(select(MissionTaskConsultationRow.id).where(
                MissionTaskConsultationRow.workspace_id == task.workspace_id,
                MissionTaskConsultationRow.mission_id == task.mission_id,
                MissionTaskConsultationRow.task_id == prerequisite.id,
                MissionTaskConsultationRow.collaboration_id == prerequisite.evidence_ref_id,
                MissionTaskConsultationRow.state == "delivered"))
            if (not evidence or not run or not proof_link or run.workspace_id != task.workspace_id or
                    advisory_proof(session, evidence) != prerequisite.evidence_sha256):
                raise ValueError()
            dependencies.append({
                "task_id": prerequisite.id, "task_version": prerequisite.version,
                "consultation_id": evidence.id, "evidence_sha256": prerequisite.evidence_sha256,
                "response_sha256": text_sha256(evidence.response), "trace_sha256": text_sha256(run.trace_json),
            })
        packet = {
            "schema_version": VERSION, "workspace_id": task.workspace_id,
            "mission_id": task.mission_id, "task_id": task.id, "consultation_id": link.id,
            "collaboration_id": request.id, "task_key": task.task_key, "task_title": task.title,
            "expected_result": task.expected_result, "task_attempt": task.attempts,
            "owner_agent_id": task.owner_agent_id, "specialist_agent_id": request.to_agent_id,
            "plan_sha256": plan_sha, "contract_revision": task.contract_revision,
            "contract_sha256": task.contract_sha256, "objective_sha256": text_sha256(mission.objective),
            "purpose_sha256": text_sha256(request.purpose),
            "expected_answer_sha256": text_sha256(request.expected_result),
            "required_capabilities": capabilities, "acceptance_criteria": criteria,
            "project_ids": sorted(projects), "dependencies": dependencies,
        }
        packet_json(packet)
        return packet
    except (HTTPException, ValueError, TypeError, KeyError, AttributeError, RecursionError, UnicodeError):
        raise ValueError("TASK_CONTEXT_PACKET_CHANGED") from None


def check_current_handoff_packet(session, row, request):
    """SQLite/local claim boundary; PostgreSQL uses the restricted claim function."""
    from agentic_company.mission_tasks import approved_mission

    packet = checked_handoff_packet(row)
    link = session.scalar(select(MissionTaskConsultationRow).where(
        MissionTaskConsultationRow.workspace_id == row.workspace_id,
        MissionTaskConsultationRow.collaboration_id == row.collaboration_id))
    if link is None or link.context_packet_version is None:
        if packet is not None:
            raise ValueError("TASK_CONTEXT_PACKET_CHANGED")
        return
    task = session.get(MissionTaskRow, link.task_id, populate_existing=True)
    try:
        mission, digest = approved_mission(session, link.workspace_id, link.mission_id)
        if (not task or task.state != "active" or link.state != "waiting" or
                packet is None or build_task_packet(session, request, link, task, mission, digest) != packet):
            raise ValueError()
    except (ValueError, HTTPException, AttributeError):
        raise ValueError("TASK_CONTEXT_PACKET_CHANGED") from None
