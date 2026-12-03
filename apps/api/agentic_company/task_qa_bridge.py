"""Canonical Task Delivery -> immutable Functional QA job boundary.

All authority comes from the current database transaction. Static QA's
"blocked" means functional tests have not run; only verified byte-integrity
checks from that report can permit a distinct functional QA job.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.db import (
    AgentProfileRow, MissionExecutionRow, MissionPatchDraftRow,
    QAAuditRow, TaskDeliveryRow,
)
from agentic_company.mission_tasks import approved_mission, lock_task_graph, task_or_404
from agentic_company.qa_routes import valid_execution
from agentic_company.task_work_status import current_qa
from agentic_company.task_qa_flow import (
    QAWorkflowBlocked, TaskQAJobRow, TaskQAReviewRow, TrustedQAInputs, job_summary,
    matches_task_qa_generation, queue_task_qa, review_task_qa,
)
from agentic_company.task_qa_gate import UntrustedQAReceipt, _canonical, _valid_hash
from agentic_company.task_qa_registry import TaskQAExpected, TaskQAReceiptRow, TaskQARecipeRow, _pin_expected, recipe_manifest


class TaskQARequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal[True]
    expected_version: int = Field(ge=1)


class TaskQAReviewRequest(TaskQARequest):
    job_id: UUID
    evidence_run_id: str = Field(min_length=8, max_length=128)
    verdict: Literal["accepted", "changes_required"]
    note: str = Field(min_length=4, max_length=4000)


def _verified_static_report(session: Session, delivery: TaskDeliveryRow,
                            execution: MissionExecutionRow) -> str:
    audit = session.get(QAAuditRow, execution.id)
    if (audit is None or audit.state != "blocked" or audit.error_code is not None
            or audit.workspace_id != delivery.workspace_id
            or audit.mission_id != delivery.mission_id
            or audit.worktree_id != delivery.worktree_id
            or audit.file_path != execution.file_path
            or audit.plan_sha256 != delivery.plan_sha256
            or audit.applied_sha256 != execution.replacement_sha256
            or not audit.report_json):
        raise QAWorkflowBlocked("QA_STATIC_EVIDENCE_NOT_READY")
    try:
        report = json.loads(audit.report_json)
        required = {"artifact", "checks", "status", "functional_tests",
                    "release_ready", "evidence_sha256"}
        if not isinstance(report, dict) or set(report) != required:
            raise ValueError("Unexpected report schema")
        if (report["status"] != "blocked" or report["functional_tests"] != "not_run"
                or report["release_ready"] is not False):
            raise ValueError("Static report claimed functional QA")
        raw = {k: v for k, v in report.items() if k != "evidence_sha256"}
        digest = hashlib.sha256(
            json.dumps(raw, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        if (report["evidence_sha256"] != digest or
                delivery.qa_evidence_sha256 != digest):
            raise ValueError("Static report digest changed")
        binding = report["artifact"]
        expected = {
            "workspace_id": delivery.workspace_id,
            "mission_id": delivery.mission_id,
            "execution_id": execution.id,
            "worktree_id": delivery.worktree_id,
            "file_path": delivery.file_path,
            "plan_sha256": delivery.plan_sha256,
            "applied_sha256": execution.replacement_sha256,
            "source_kind": "model",
        }
        if not isinstance(binding, dict) or any(
            binding.get(k) != v for k, v in expected.items()
        ):
            raise ValueError("Static artifact identity changed")
        proposal = session.get(MissionPatchDraftRow, delivery.patch_id)
        if (proposal is None or proposal.state != "accepted"
                or binding.get("proposal_id") != proposal.id
                or binding.get("proposal_sha256") != proposal.replacement_sha256):
            raise ValueError("Static report is not from an accepted proposal")
        checks = report["checks"]
        if (not isinstance(checks, list)
                or not any(isinstance(c, dict) and c.get("name") == "artifact_sha256"
                           and c.get("status") == "pass" for c in checks)
                or any(not isinstance(c, dict) or c.get("status") == "fail"
                       for c in checks)):
            raise ValueError("Static integrity check was not clean")
    except (TypeError, KeyError, ValueError, OverflowError):
        raise QAWorkflowBlocked("QA_STATIC_EVIDENCE_INVALID") from None
    return digest


def trusted_task_inputs(session: Session, wid: str, mid: str, tid: str) -> TrustedQAInputs:
    """The only source for Task QA identity: checked live DB rows."""
    _, plan_sha = approved_mission(session, wid, mid)
    task = task_or_404(session, wid, mid, tid)
    delivery = session.get(TaskDeliveryRow, tid)
    if (delivery is None or delivery.workspace_id != wid
            or delivery.mission_id != mid or delivery.plan_sha256 != plan_sha
            or task.plan_sha256 != plan_sha or task.state != "active"
            or delivery.state != "functional_qa_required"):
        raise QAWorkflowBlocked("QA_ACTIVE_TASK_DELIVERY_REQUIRED")
    if task.owner_agent_id != delivery.owner_agent_id:
        raise QAWorkflowBlocked("QA_TASK_OWNER_CHANGED")
    owner = session.get(AgentProfileRow, delivery.owner_agent_id)
    if (not owner or not owner.enabled or owner.workspace_id != wid
            or owner.version != delivery.owner_profile_version):
        raise QAWorkflowBlocked("QA_OWNER_PROFILE_CHANGED")
    execution = valid_execution(session, wid, mid)
    if (delivery.execution_id != execution.id
            or execution.worktree_id != delivery.worktree_id
            or execution.plan_sha256 != delivery.plan_sha256
            or execution.file_path != delivery.file_path):
        raise QAWorkflowBlocked("QA_EXECUTION_GENERATION_CHANGED")
    static_hash = _verified_static_report(session, delivery, execution)
    expected = TaskQAExpected(
        workspace_id=wid, mission_id=mid, task_id=tid,
        execution_id=execution.id, worktree_id=delivery.worktree_id,
        plan_sha256=plan_sha, source_sha256=execution.replacement_sha256,
        static_qa_evidence_sha256=static_hash,
        owner_agent_id=owner.id, owner_profile_version=owner.version,
    )
    return TrustedQAInputs(
        expected=expected, execution_state=execution.state,
        static_qa_state="integrity_verified", task_state=task.state,
        artifact_path=execution.file_path,
    )


def current_task_qa_proof(session: Session, task) -> tuple[dict | None, str | None]:
    """Rebind a persisted trusted-runner receipt to the live Task generation.

    Signatures are verified at the trusted ingestion boundary. This reader
    checks the append-only receipt hash and every current authority pin; it
    never obtains runner signing keys or treats job status as proof.
    """
    try:
        authority = trusted_task_inputs(session, task.workspace_id, task.mission_id, task.id)
        expected = authority.expected
        pins = _pin_expected(session, expected)
        recipe = session.get(TaskQARecipeRow, (task.id, expected.execution_id))
        recipe_manifest(recipe)
        job = session.scalar(select(TaskQAJobRow).where(
            TaskQAJobRow.workspace_id == task.workspace_id,
            TaskQAJobRow.mission_id == task.mission_id,
            TaskQAJobRow.task_id == task.id,
            TaskQAJobRow.execution_id == expected.execution_id,
        ))
        if not job:
            return None, "QA_TRUSTED_RUN_REQUIRED"
        if not matches_task_qa_generation(job, expected) or any(
            getattr(job, key) != pins[key] for key in (
                "test_revision_sha256", "recipe_sha256", "snapshot_sha256", "sandbox_image_id",
            )
        ):
            return None, "QA_ARTIFACT_STALE"
        if not job.receipt_run_id:
            return None, "QA_VERIFIED_RECEIPT_REQUIRED"
        receipt = session.get(TaskQAReceiptRow, job.receipt_run_id)
        if (not receipt or receipt.workspace_id != task.workspace_id or
                receipt.mission_id != task.mission_id or receipt.task_id != task.id or
                receipt.execution_id != job.execution_id):
            return None, "QA_EVIDENCE_NO_LONGER_PRESENT"
        signed = json.loads(receipt.receipt_json)
        if (not isinstance(signed, dict) or signed.get("run_id") != receipt.run_id or
                hashlib.sha256(_canonical(signed)).hexdigest() != receipt.receipt_sha256 or
                any(signed.get(key) != value for key, value in pins.items()) or
                signed.get("attestation", {}).get("key_id") != receipt.signer_key_id or
                not _valid_hash(signed.get("result_sha256")) or
                receipt.functional_tests != job.functional_tests):
            return None, "QA_RECEIPT_CHANGED"
        counters = tuple(signed.get(key) for key in (
            "tests_collected", "tests_passed", "tests_failed", "tests_skipped",
        ))
        if (any(type(value) is not int or value < 0 for value in counters) or
                counters[0] != sum(counters[1:])):
            return None, "QA_TEST_COUNTERS_INVALID"
        if receipt.functional_tests == "passed" and (
            receipt.result_state != "functional_qa_ready_for_independent_review" or
            signed.get("status") != "passed" or signed.get("exit_code") != 0 or
            counters[0] < 1 or counters[1] != counters[0] or counters[2] or counters[3]
        ):
            return None, "QA_FALSE_TEST_PASS"
        review = session.get(TaskQAReviewRow, job.job_id)
        if review:
            expected_state = {"accepted": "review_accepted", "changes_required": "rework_required"}.get(review.verdict)
            delivery = session.get(TaskDeliveryRow, task.id)
            patch = session.get(MissionPatchDraftRow, delivery.patch_id) if delivery else None
            if (review.receipt_run_id != receipt.run_id or not expected_state or job.state != expected_state or
                    not review.reviewer_subject.startswith("human:") or not patch or
                    not patch.requested_by_principal_id or not patch.accepted_by_principal_id or
                    review.reviewer_subject[6:] in (patch.requested_by_principal_id, patch.accepted_by_principal_id) or
                    (review.verdict == "accepted" and receipt.functional_tests != "passed")):
                return None, "QA_REVIEW_EVIDENCE_CHANGED"
        elif job.state != receipt.result_state:
            return None, "QA_RECEIPT_STATE_CHANGED"
        return {"job": job, "receipt": receipt, "review": review}, None
    except (QAWorkflowBlocked, UntrustedQAReceipt) as exc:
        return None, exc.code
    except (HTTPException, ValueError, TypeError, KeyError, AttributeError):
        return None, "QA_CURRENT_EVIDENCE_UNAVAILABLE"


def _review_blocker(session: Session, job: TaskQAJobRow, actor) -> str | None:
    if actor is None:
        return "QA_AUTHENTICATED_HUMAN_REQUIRED"
    delivery = session.get(TaskDeliveryRow, job.task_id)
    patch = session.get(MissionPatchDraftRow, delivery.patch_id) if delivery else None
    if (not delivery or delivery.execution_id != job.execution_id or
            not patch or not patch.requested_by_principal_id or not patch.accepted_by_principal_id):
        return "QA_PATCH_PARTICIPANTS_UNAVAILABLE"
    if actor.id in (patch.requested_by_principal_id, patch.accepted_by_principal_id):
        return "QA_SELF_REVIEW_FORBIDDEN"
    return None


def _job_evidence(session: Session, job: TaskQAJobRow, actor) -> dict:
    pin = session.get(TaskQARecipeRow, (job.task_id, job.execution_id))
    artifact = None
    if pin and pin.manifest_json:
        if any(getattr(pin, name) != getattr(job, name) for name in (
            "recipe_sha256", "snapshot_sha256", "test_revision_sha256", "sandbox_image_id",
        )):
            raise UntrustedQAReceipt("QA_RECIPE_PIN_CHANGED")
        manifest = recipe_manifest(pin)
        artifact = {
            "schema_version": 1, "revision_sha256": job.snapshot_sha256,
            "recipe_sha256": job.recipe_sha256, "sandbox_image_id": job.sandbox_image_id,
            "storage": "archived" if pin.artifact_size_bytes is not None else "worktree_bound",
            "size_bytes": pin.artifact_size_bytes,
            "source_path": manifest["artifact"], "files": manifest["files"],
        }
    receipt = session.get(TaskQAReceiptRow, job.receipt_run_id) if job.receipt_run_id else None
    result = None
    if receipt:
        signed = json.loads(receipt.receipt_json)
        result = {key: signed[key] for key in (
            "tests_collected", "tests_passed", "tests_failed", "tests_skipped", "result_sha256",
        )}
        result["receipt_sha256"] = receipt.receipt_sha256
    review = session.get(TaskQAReviewRow, job.job_id) if receipt else None
    decision = None
    if review:
        # Keep provider and member identifiers private across workspace boundaries.
        ref = hashlib.sha256(f"{job.workspace_id}:{review.reviewer_subject}".encode()).hexdigest()[:12]
        decision = {"verdict": review.verdict, "note": review.note, "reviewed_at": review.created_at,
                    "reviewer_ref": ref, "reviewer_is_current_user": bool(actor and review.reviewer_subject == f"human:{actor.id}")}
    reviewable = job.state in {"functional_qa_ready_for_independent_review", "functional_qa_failed"}
    return {
        **job_summary(job), "source_sha256": job.source_sha256, "artifact": artifact, "result": result,
        "review": decision,
        "review_blocker": _review_blocker(session, job, actor) if reviewable else None,
    }


def register_task_functional_qa_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{wid}/missions/{mid}/tasks/{tid}/functional-qa"

    @app.get(base)
    def get_task_functional_qa(wid: str, mid: str, tid: str, request: Request, execution_id: UUID | None = None):
        with factory() as session:
            task = task_or_404(session, wid, mid, tid)
            query = select(TaskQAJobRow).where(
                TaskQAJobRow.workspace_id == wid,
                TaskQAJobRow.mission_id == mid,
                TaskQAJobRow.task_id == tid,
            )
            if execution_id is not None:
                row = session.scalar(query.where(TaskQAJobRow.execution_id == str(execution_id)))
                if row is None:
                    raise HTTPException(404, "QA artifact revision not found")
            else:
                current = next(current_qa(session, wid, task_ids=[tid]), None)
                if not current:
                    if session.scalar(query.with_only_columns(TaskQAJobRow.job_id).limit(1)):
                        raise HTTPException(409, "QA evidence belongs to an earlier revision")
                    return None
                row = current[0]
                if row.receipt_run_id:
                    proof, blocker = current_task_qa_proof(session, task)
                    if not proof or proof["job"].job_id != row.job_id:
                        raise HTTPException(409, blocker or "QA_CURRENT_EVIDENCE_UNAVAILABLE")
            proof, blocker = current_task_qa_proof(session, task)
            current = bool(proof and proof["job"].job_id == row.job_id)
            try:
                result = _job_evidence(session, row, getattr(request.state, "principal", None))
                result["evidence_current"] = current
                result["historical_revision"] = execution_id is not None and not current
                result["current_evidence_blocker"] = None if current else blocker or "QA_ARTIFACT_STALE"
                # A historical result can describe its recorded outcome, but
                # cannot be presented as a current functional success.
                if row.receipt_run_id and not current:
                    result["recorded_functional_tests"] = result["functional_tests"]
                    result["functional_tests"] = "not_run"
                    result["review_blocker"] = "QA_ARTIFACT_STALE"
                return result
            except UntrustedQAReceipt as exc:
                raise HTTPException(409, str(exc)) from None

    @app.post(base, status_code=202)
    def request_task_functional_qa(wid: str, mid: str, tid: str,
                                   payload: TaskQARequest):
        if os.environ.get("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA") != "true":
            raise HTTPException(503, "Task Functional QA is disabled by the operator")
        try:
            with factory.begin() as session:
                lock_task_graph(session, mid)
                task = task_or_404(session, wid, mid, tid)
                if task.version != payload.expected_version:
                    raise QAWorkflowBlocked("QA_TASK_VERSION_STALE")
                authority = trusted_task_inputs(session, wid, mid, tid)
                job = queue_task_qa(session, authority=authority)
                return job_summary(job)
        except (QAWorkflowBlocked, UntrustedQAReceipt) as exc:
            raise HTTPException(409, str(exc)) from None
        except IntegrityError:
            raise HTTPException(409, "Concurrent QA job; refresh status") from None

    @app.post(base + "/review")
    def record_task_functional_qa_review(wid: str, mid: str, tid: str, payload: TaskQAReviewRequest, request: Request):
        actor = getattr(request.state, "principal", None)
        if actor is None:
            raise HTTPException(403, "QA_AUTHENTICATED_HUMAN_REQUIRED")
        try:
            with factory.begin() as session:
                lock_task_graph(session, mid)
                task = task_or_404(session, wid, mid, tid)
                job = session.scalar(select(TaskQAJobRow).where(
                    TaskQAJobRow.workspace_id == wid, TaskQAJobRow.mission_id == mid,
                    TaskQAJobRow.task_id == tid, TaskQAJobRow.job_id == str(payload.job_id),
                ).with_for_update())
                if job is None:
                    raise HTTPException(404, "QA job not found")
                blocker = _review_blocker(session, job, actor)
                if blocker:
                    raise HTTPException(403 if blocker == "QA_SELF_REVIEW_FORBIDDEN" else 409, blocker)
                authority = trusted_task_inputs(session, wid, mid, tid)
                proof, blocker = current_task_qa_proof(session, task)
                if (not proof or proof["job"].job_id != job.job_id or
                        proof["receipt"].run_id != payload.evidence_run_id or
                        not matches_task_qa_generation(job, authority.expected)):
                    raise QAWorkflowBlocked(blocker or "QA_ARTIFACT_STALE")
                review_task_qa(
                    session, job_id=job.job_id, expected_version=payload.expected_version,
                    authenticated_reviewer_subject="human:" + actor.id,
                    owner_agent_id=authority.expected.owner_agent_id,
                    verdict=payload.verdict, note=payload.note.strip(),
                )
                return _job_evidence(session, job, actor)
        except (QAWorkflowBlocked, UntrustedQAReceipt) as exc:
            raise HTTPException(409, str(exc)) from None
        except IntegrityError:
            raise HTTPException(409, "Concurrent QA review; refresh status") from None
