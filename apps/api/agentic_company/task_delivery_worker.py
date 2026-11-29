"""Reconcile Task-bound model patch -> accepted execution -> independent static QA.

This is a DB-only coordinator. Human approval is required before the executor
can change source. Static QA never releases the Task or substitutes for pytest.
"""
from __future__ import annotations

import json
import logging
import os
from agentic_company.secrets import database_url as resolve_database_url
import time

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from agentic_company.db import (
    AgentProfileRow, MissionExecutionRow, MissionPatchDraftRow, QAAuditRow,
    TaskDeliveryRow, make_session_factory,
)
from agentic_company.mission_tasks import approved_mission, task_or_404
from agentic_company.qa_routes import valid_execution

LOG = logging.getLogger("agentic_company.task_delivery_worker")


def process_one(factory: sessionmaker) -> bool:
    with factory.begin() as session:
        waiting = session.scalars(select(TaskDeliveryRow).where(
            TaskDeliveryRow.state.in_([
                "proposal_queued", "awaiting_patch_approval", "awaiting_execution",
                "qa_queued", "proposal_blocked", "execution_blocked",
            ])
        ).order_by(TaskDeliveryRow.created_at, TaskDeliveryRow.task_id)
        .with_for_update(skip_locked=True).limit(30)).all()
        for delivery in waiting:
            try:
                _, plan_sha = approved_mission(
                    session, delivery.workspace_id, delivery.mission_id
                )
                task = task_or_404(session, delivery.workspace_id, delivery.mission_id,
                                   delivery.task_id)
            except HTTPException:
                delivery.state = "invalid"
                delivery.error_code = "TASK_DELIVERY_SCOPE_INVALID"
                return True
            owner = session.get(AgentProfileRow, delivery.owner_agent_id)
            if (task.plan_sha256 != plan_sha or
                    delivery.plan_sha256 != plan_sha or
                    task.owner_agent_id != delivery.owner_agent_id or
                    task.state in {"reviewed", "cancelled"} or
                    not owner or not owner.enabled or
                    owner.workspace_id != delivery.workspace_id or
                    owner.version != delivery.owner_profile_version):
                delivery.state = "invalid"
                delivery.error_code = "TASK_DELIVERY_AUTHORITY_CHANGED"
                return True
            patch = session.get(MissionPatchDraftRow, delivery.patch_id)
            if (not patch or patch.workspace_id != delivery.workspace_id or
                    patch.mission_id != delivery.mission_id or
                    patch.plan_sha256 != plan_sha or
                    patch.worktree_id != delivery.worktree_id or
                    patch.file_path != delivery.file_path):
                delivery.state = "invalid"
                delivery.error_code = "TASK_DELIVERY_PATCH_CHANGED"
                return True
            if patch.state in {"failed", "invalid", "interrupted", "blocked"}:
                if delivery.state != "proposal_blocked" or delivery.error_code != "PATCH_NOT_READY":
                    delivery.state = "proposal_blocked"
                    delivery.error_code = "PATCH_NOT_READY"
                    return True
                continue
            if delivery.state == "proposal_blocked":
                delivery.state = "proposal_queued"
                delivery.error_code = None
                return True

            if patch.state == "proposed" and delivery.state == "proposal_queued":
                delivery.state = "awaiting_patch_approval"
                return True
            if patch.state != "accepted":
                continue  # Snapshot/model worker still active or human approval pending.
            execution = session.scalar(select(MissionExecutionRow).where(
                MissionExecutionRow.mission_id == delivery.mission_id,
                MissionExecutionRow.workspace_id == delivery.workspace_id,
            ))
            if (not execution or execution.worktree_id != delivery.worktree_id or
                    execution.file_path != delivery.file_path or
                    execution.plan_sha256 != plan_sha or
                    execution.replacement_sha256 != patch.replacement_sha256 or
                    execution.expected_sha256 != patch.snapshot_sha256):
                delivery.state = "invalid"
                delivery.error_code = "TASK_DELIVERY_EXECUTION_CHANGED"
                return True
            if delivery.execution_id and delivery.execution_id != execution.id:
                delivery.state = "invalid"
                delivery.error_code = "TASK_DELIVERY_REBOUND"
                return True
            delivery.execution_id = execution.id
            if execution.state in {"failed", "interrupted", "cancelled"}:
                reason = ("EXECUTION_CANCELLED_BEFORE_CLAIM" if execution.state == "cancelled"
                          else "EXECUTION_NOT_READY")
                if delivery.state != "execution_blocked" or delivery.error_code != reason:
                    delivery.state = "execution_blocked"
                    delivery.error_code = reason
                    return True
                continue
            if execution.state not in {"review_ready", "reviewed"}:
                if delivery.state != "awaiting_execution":
                    delivery.state = "awaiting_execution"
                    delivery.error_code = None
                    return True
                continue
            try:
                validated = valid_execution(
                    session, delivery.workspace_id, delivery.mission_id
                )
                if validated.id != execution.id:
                    raise ValueError("Execution ID differs")
            except (HTTPException, ValueError):
                delivery.state = "invalid"
                delivery.error_code = "TASK_DELIVERY_EVIDENCE_INVALID"
                return True
            audit = session.get(QAAuditRow, execution.id)
            if audit is None:
                session.add(QAAuditRow(
                    execution_id=execution.id, workspace_id=delivery.workspace_id,
                    mission_id=delivery.mission_id,
                    worktree_id=delivery.worktree_id,
                    plan_sha256=plan_sha, file_path=delivery.file_path,
                    applied_sha256=execution.replacement_sha256, state="queued",
                ))
                delivery.state = "qa_queued"
                return True
            if (audit.workspace_id != delivery.workspace_id or
                    audit.mission_id != delivery.mission_id or
                    audit.worktree_id != delivery.worktree_id or
                    audit.plan_sha256 != plan_sha or
                    audit.file_path != delivery.file_path or
                    audit.applied_sha256 != execution.replacement_sha256):
                delivery.state = "invalid"
                delivery.error_code = "TASK_DELIVERY_QA_REBOUND"
                return True
            if audit.state == "blocked" and audit.report_json:
                try:
                    report = json.loads(audit.report_json)
                    artifact = report["artifact"]
                    if (artifact["execution_id"] != execution.id or
                            artifact["worktree_id"] != delivery.worktree_id or
                            artifact["applied_sha256"] != execution.replacement_sha256 or
                            artifact["plan_sha256"] != plan_sha or
                            report["status"] != "blocked" or
                            report["functional_tests"] != "not_run" or
                            report["release_ready"] is not False or
                            not isinstance(report["evidence_sha256"], str) or
                            len(report["evidence_sha256"]) != 64):
                        raise ValueError("Mismatched static evidence")
                except (KeyError, TypeError, ValueError):
                    delivery.state = "invalid"
                    delivery.error_code = "TASK_DELIVERY_QA_REPORT_INVALID"
                    return True
                delivery.state = "functional_qa_required"
                delivery.qa_evidence_sha256 = report["evidence_sha256"]
                delivery.error_code = None
                return True
            if audit.state in {"failed", "invalid"}:
                delivery.state = "static_qa_failed"
                delivery.error_code = "STATIC_QA_FAILED"
                return True
            if delivery.state != "qa_queued":
                delivery.state = "qa_queued"
                delivery.error_code = None
                return True
        return False


from agentic_company.worker_observation import observed_worker


@observed_worker('task_delivery', None)
def main() -> None:
    logging.basicConfig(level=logging.INFO)
    url = resolve_database_url()
    if not url.startswith("postgresql"):
        raise RuntimeError("Task Delivery coordinator requires PostgreSQL")
    engine, factory = make_session_factory(url, expected_role=os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"))
    try:
        LOG.info("Task Delivery coordinator ready; only exact human accepted code can reach QA")
        while True:
            if not process_one(factory):
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
