"""Immutable mission contracts, dependency coverage and criterion-linked evidence."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import (
    ManagedArtifactRow, MissionApprovalRow, MissionRow, MissionTaskRow,
    MissionTaskWorkReportRow, ModelBudgetReservationRow, ModelRunRow,
    QAAuditRow, TaskDeliveryRow,
)
from agentic_company.conversations import principal
from agentic_company.managed_artifacts import verified_content, visible_artifact
from agentic_company.security_models import WorkspaceMemberRow


ID_PATTERN = r"^[A-Z][A-Z0-9_-]{1,63}$"
SHA_PATTERN = r"^[0-9a-f]{64}$"


from agentic_company.mission_delivery_models import MissionContractRevisionRow, MissionCriterionEvidenceRow


class Requirement(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(pattern=ID_PATTERN)
    statement: str = Field(min_length=4, max_length=1200)
    mandatory: bool = True


class Criterion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(pattern=ID_PATTERN)
    requirement_id: str = Field(pattern=ID_PATTERN)
    check_id: str = Field(pattern=ID_PATTERN)
    description: str = Field(min_length=4, max_length=1200)
    evidence_class: Literal["artifact", "static_qa", "functional_qa", "human_review", "task_report", "model_run"]
    mandatory: bool = True


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(pattern=ID_PATTERN)
    statement: str = Field(min_length=4, max_length=1200)
    check_id: str = Field(pattern=ID_PATTERN)
    mandatory: bool = True


class Assumption(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(pattern=ID_PATTERN)
    statement: str = Field(min_length=4, max_length=1200)
    impact: str = Field(default="", max_length=600)


class SourceReference(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["knowledge", "artifact", "skill", "repository", "decision"]
    object_id: str = Field(min_length=1, max_length=128)
    revision: str = Field(min_length=1, max_length=128)
    sha256: str = Field(pattern=SHA_PATTERN)


class MissionContract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    schema_version: Literal[1] = 1
    original_request: str = Field(min_length=4, max_length=2400)
    objective: str = Field(min_length=4, max_length=2400)
    requirements: list[Requirement] = Field(min_length=1, max_length=80)
    criteria: list[Criterion] = Field(min_length=1, max_length=120)
    decisions: list[Decision] = Field(default_factory=list, max_length=40)
    assumptions: list[Assumption] = Field(default_factory=list, max_length=40)
    constraints: list[str] = Field(default_factory=list, max_length=40)
    non_goals: list[str] = Field(default_factory=list, max_length=40)
    source_refs: list[SourceReference] = Field(default_factory=list, max_length=32)
    output_contract: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def unique_and_linked(self):
        requirements = [item.id for item in self.requirements]
        criteria = [item.id for item in self.criteria]
        decisions = [item.id for item in self.decisions]
        checks = [item.check_id for item in self.criteria] + [item.check_id for item in self.decisions]
        if (len(set(requirements)) != len(requirements) or
                len(set(criteria)) != len(criteria) or
                len(set(decisions)) != len(decisions) or len(set(checks)) != len(checks)):
            raise ValueError("Mission contract identifiers must be unique")
        if any(item.requirement_id not in set(requirements) for item in self.criteria):
            raise ValueError("Every criterion must reference a declared requirement")
        if len(set((item.kind, item.object_id, item.revision) for item in self.source_refs)) != len(self.source_refs):
            raise ValueError("Duplicate source reference")
        if len(_canonical(self.model_dump(mode="json"))) > 64 * 1024:
            raise ValueError("Mission contract exceeds the supported size")
        return self


class ContractCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    expected_revision: int = Field(ge=0)
    source_plan_sha256: str = Field(pattern=SHA_PATTERN)
    parent_revision: int | None = Field(default=None, ge=1)
    change_summary: str = Field(min_length=4, max_length=1200)
    contract: MissionContract


class CoverageItem(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    target_kind: Literal["requirement", "decision", "criterion"]
    target_id: str = Field(pattern=ID_PATTERN)
    task_ids: list[UUID] = Field(min_length=1, max_length=40)
    check_ids: list[str] = Field(min_length=1, max_length=40)


class ContractCoverage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_contract_sha256: str = Field(pattern=SHA_PATTERN)
    items: list[CoverageItem] = Field(min_length=1, max_length=240)


class CriterionEvidenceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    task_id: UUID | None = None
    evidence_type: Literal["task_report", "artifact", "static_qa", "functional_qa", "model_run", "document_review"]
    evidence_ref_id: UUID
    evidence_sha256: str = Field(pattern=SHA_PATTERN)
    check_identity: str | None = Field(default=None, max_length=160)
    source_revision: str | None = Field(default=None, max_length=64)


def _hash(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _mission_and_plan(session, workspace_id: str, mission_id: str, *, lock=False):
    query = select(MissionRow).where(
        MissionRow.id == mission_id, MissionRow.workspace_id == workspace_id)
    mission = session.scalar(query.with_for_update() if lock else query)
    if not mission or not mission.proposal_json:
        raise HTTPException(404, "Approved Mission plan not found")
    approval = session.get(MissionApprovalRow, mission_id)
    plan_sha = _hash(mission.proposal_json.encode("utf-8"))
    if not approval or approval.workspace_id != workspace_id or approval.plan_sha256 != plan_sha:
        raise HTTPException(409, "Mission plan is not currently approved")
    return mission, plan_sha


def _contract(row: MissionContractRevisionRow) -> MissionContract:
    try:
        raw = row.contract_json.encode("utf-8")
        contract = MissionContract.model_validate_json(row.contract_json)
        if _hash(raw) != row.contract_sha256 or contract.original_request != row.original_request:
            raise ValueError("stored contract digest or original request changed")
        return contract
    except (ValueError, UnicodeError):
        raise HTTPException(503, "Stored Mission contract is invalid") from None


def _validate_coverage(session, workspace_id: str, mission_id: str, plan_sha: str,
                       contract: MissionContract, items: list[CoverageItem]) -> list[dict]:
    requirements = {item.id: item for item in contract.requirements}
    decisions = {item.id: item for item in contract.decisions}
    criteria = {item.id: item for item in contract.criteria}
    check_ids = {item.check_id for item in contract.criteria} | {item.check_id for item in contract.decisions}
    normalized = []
    seen = set()
    for item in items:
        key = (item.target_kind, item.target_id)
        if key in seen:
            raise HTTPException(422, "Duplicate contract coverage target")
        seen.add(key)
        if item.target_kind == "requirement":
            target = requirements.get(item.target_id)
            expected_checks = {c.check_id for c in contract.criteria if c.requirement_id == item.target_id}
        elif item.target_kind == "decision":
            target = decisions.get(item.target_id)
            expected_checks = {target.check_id} if target else set()
        else:
            target = criteria.get(item.target_id)
            expected_checks = {target.check_id} if target else set()
        if target is None or not set(item.check_ids).issubset(check_ids) or not set(item.check_ids).intersection(expected_checks):
            raise HTTPException(422, "Coverage target or check identity is invalid")
        task_ids = [str(value) for value in item.task_ids]
        rows = session.scalars(select(MissionTaskRow).where(
            MissionTaskRow.workspace_id == workspace_id,
            MissionTaskRow.mission_id == mission_id,
            MissionTaskRow.id.in_(task_ids),
        )).all()
        if len(rows) != len(set(task_ids)) or any(row.plan_sha256 != plan_sha for row in rows):
            raise HTTPException(409, "Coverage references a Task outside the approved plan")
        normalized.append({
            "target_kind": item.target_kind, "target_id": item.target_id,
            "task_ids": sorted(task_ids), "check_ids": sorted(set(item.check_ids)),
        })
    mandatory = (
        [("requirement", item.id) for item in contract.requirements if item.mandatory] +
        [("decision", item.id) for item in contract.decisions if item.mandatory] +
        [("criterion", item.id) for item in contract.criteria if item.mandatory]
    )
    if any(key not in seen for key in mandatory):
        raise HTTPException(409, "Every mandatory requirement, decision and criterion needs explicit coverage")
    return sorted(normalized, key=lambda item: (item["target_kind"], item["target_id"]))


def _bind_approved_tasks(session, mission, plan_sha, contract_row, coverage, prior_pin):
    """Bind the existing reviewed Task inventory without replacing manual work.

    Typed plans keep their exact materialized graph contract. A historical
    steps-only plan can instead use its explicitly covered, bounded manual
    Task graph. The independent contract decision binds that existing graph;
    it does not invent new Task IDs, accept execution, or rewrite the plan.
    """
    from agentic_company.db import TaskDispatchRow
    from agentic_company.mission_tasks import (
        MAX_DEPS, MAX_TASKS, materialize_approved_tasks, move, prerequisite_ids, would_cycle,
    )

    tasks = list(session.scalars(select(MissionTaskRow).where(
        MissionTaskRow.workspace_id == mission.workspace_id,
        MissionTaskRow.mission_id == mission.id,
    ).order_by(MissionTaskRow.id).with_for_update().execution_options(populate_existing=True)))
    if (len(tasks) > MAX_TASKS or any(
            task.plan_sha256 != plan_sha or task.state != "pending" or task.attempts > 0 or
            (task.contract_revision, task.contract_sha256) != prior_pin or
            session.get(TaskDispatchRow, task.id) is not None for task in tasks)):
        raise HTTPException(409, "Contract approval requires current unstarted Tasks")
    try:
        raw = json.loads(mission.proposal_json)
    except (ValueError, TypeError):
        raise HTTPException(409, "Approved Mission plan is invalid") from None
    if not isinstance(raw, dict):
        raise HTTPException(409, "Approved Mission plan is invalid")
    covered_ids = {task_id for item in coverage for task_id in item["task_ids"]}
    task_ids = {task.id for task in tasks}
    if (raw.get("tasks", []) != [] or not tasks or task_ids != covered_ids):
        return materialize_approved_tasks(session, mission, plan_sha)
    # An existing steps-only graph may have human-selected Task identifiers
    # rather than generated step-01 keys. Do not silently substitute them.
    steps = raw.get("steps")
    if (not isinstance(steps, list) or not 1 <= len(steps) <= 12 or
            any(not isinstance(step, str) or not 3 <= len(step.strip()) <= 400 for step in steps)):
        raise HTTPException(409, "Approved legacy Mission plan is invalid")
    if len({task.task_key for task in tasks}) != len(tasks):
        raise HTTPException(409, "Current Task graph is invalid")
    for task in tasks:
        dependencies = prerequisite_ids(session, task.id)
        if (len(dependencies) > MAX_DEPS or len(set(dependencies)) != len(dependencies) or
                not set(dependencies).issubset(task_ids) or
                any(would_cycle(session, task.id, depid) for depid in dependencies)):
            raise HTTPException(409, "Current Task graph is invalid")
    for task in tasks:
        if (task.contract_revision, task.contract_sha256) != (contract_row.revision, contract_row.contract_sha256):
            move(session, task, task.version, "contract_bound",
                 contract_revision=contract_row.revision, contract_sha256=contract_row.contract_sha256)
    return tasks


def _require_reviewer(request: Request, workspace_id: str) -> None:
    security = request.app.state.security
    if not security.enabled:
        return
    who = request.state.principal
    if security.role(workspace_id, who) not in {"reviewer", "admin"}:
        raise HTTPException(403, "Reviewer role required")


def _evidence_type_matches(criterion, evidence_type):
    return criterion.evidence_class == evidence_type or (
        criterion.evidence_class in {"human_review", "artifact"} and evidence_type == "document_review"
    )


def _verify_evidence(session, workspace_id, mission_id, plan_sha, task_id, payload, actor):
    from agentic_company.mission_documents import MissionDocumentOutputRow, MissionDocumentReviewRow
    from agentic_company.task_qa_bridge import current_task_qa_proof

    if payload.evidence_type == "task_report":
        row = session.get(MissionTaskWorkReportRow, str(payload.evidence_ref_id))
        if (not row or row.workspace_id != workspace_id or row.mission_id != mission_id or
                row.task_id != task_id or row.plan_sha256 != plan_sha or
                row.artifact_sha256 != payload.evidence_sha256):
            raise HTTPException(404, "Task report evidence not found")
        artifact = visible_artifact(session, workspace_id, row.artifact_id, actor)
        verified_content(artifact)
        return "reported", row.artifact_sha256, row.source_revision
    if payload.evidence_type == "artifact":
        artifact = visible_artifact(session, workspace_id, str(payload.evidence_ref_id), actor, owner_only=True)
        verified_content(artifact)
        if artifact.sha256 != payload.evidence_sha256:
            raise HTTPException(409, "Artifact evidence hash changed")
        return "available", artifact.sha256, payload.source_revision
    if payload.evidence_type == "static_qa":
        audit = session.get(QAAuditRow, str(payload.evidence_ref_id))
        delivery = session.scalar(select(TaskDeliveryRow).where(
            TaskDeliveryRow.workspace_id == workspace_id, TaskDeliveryRow.mission_id == mission_id,
            TaskDeliveryRow.task_id == task_id, TaskDeliveryRow.execution_id == str(payload.evidence_ref_id),
            TaskDeliveryRow.plan_sha256 == plan_sha,
        ))
        if (not audit or not delivery or audit.workspace_id != workspace_id or
                audit.plan_sha256 != plan_sha or not audit.report_json):
            raise HTTPException(404, "Static QA evidence not found")
        digest = _hash(audit.report_json.encode("utf-8"))
        if digest != payload.evidence_sha256:
            raise HTTPException(409, "Static QA evidence hash changed")
        verdict = "pass" if audit.state == "passed" else "fail" if audit.state in {"failed", "invalid"} else "partial"
        return verdict, digest, audit.applied_sha256
    if payload.evidence_type == "functional_qa":
        task = session.get(MissionTaskRow, task_id) if task_id else None
        if (not task or task.workspace_id != workspace_id or task.mission_id != mission_id or
                task.plan_sha256 != plan_sha):
            raise HTTPException(404, "Functional QA Task not found")
        proof, blocker = current_task_qa_proof(session, task)
        if not proof:
            raise HTTPException(409, blocker or "QA_CURRENT_EVIDENCE_UNAVAILABLE")
        job, receipt, review = proof["job"], proof["receipt"], proof["review"]
        if job.job_id != str(payload.evidence_ref_id) or receipt.receipt_sha256 != payload.evidence_sha256:
            raise HTTPException(409, "Functional QA receipt does not match the current generation")
        if not review:
            return "reported", receipt.receipt_sha256, job.test_revision_sha256
        verdict = "pass" if review.verdict == "accepted" and receipt.functional_tests == "passed" else "fail"
        return verdict, receipt.receipt_sha256, job.test_revision_sha256
    if payload.evidence_type == "document_review":
        output = session.get(MissionDocumentOutputRow, str(payload.evidence_ref_id))
        if (not output or output.workspace_id != workspace_id or output.mission_id != mission_id or
                output.task_id != task_id or (task_id and output.task_plan_sha256 != plan_sha)):
            raise HTTPException(404, "Document review evidence not found")
        latest = session.scalar(select(MissionDocumentReviewRow).where(
            MissionDocumentReviewRow.workspace_id == workspace_id,
            MissionDocumentReviewRow.output_id == output.id,
        ).order_by(MissionDocumentReviewRow.review_version.desc()).limit(1))
        if (not latest or latest.artifact_sha256 != payload.evidence_sha256 or
                latest.artifact_sha256 != output.content_sha256 or latest.expected_revision != output.revision or
                latest.review_version != output.review_version or
                (output.created_by != "local-operator" and latest.reviewer == output.created_by)):
            raise HTTPException(409, "Document review does not match the current revision")
        artifact = visible_artifact(session, workspace_id, output.artifact_id, actor)
        from agentic_company.mission_documents import authorize_document_artifact
        authorize_document_artifact(session, artifact, actor)
        return ("pass" if latest.decision == "accepted" else "fail"), latest.artifact_sha256, str(output.revision)
    run = session.get(ModelRunRow, str(payload.evidence_ref_id))
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == workspace_id,
        ModelBudgetReservationRow.run_id == str(payload.evidence_ref_id),
    ))
    if (not run or run.workspace_id != workspace_id or run.state != "completed" or
            not reservation or reservation.state != "settled"):
        raise HTTPException(404, "Settled Model Run evidence not found")
    digest = _hash(run.config_snapshot_json.encode("utf-8"))
    if digest != payload.evidence_sha256:
        raise HTTPException(409, "Model Run evidence hash changed")
    from agentic_company.db import ConversationTurnRow
    from agentic_company.mission_documents import _context_snapshot
    turn = session.scalar(select(ConversationTurnRow).where(
        ConversationTurnRow.workspace_id == workspace_id,
        ConversationTurnRow.run_id == run.id,
        ConversationTurnRow.state == "completed",
    ).order_by(ConversationTurnRow.created_at.desc()).limit(1))
    if not turn or turn.response_text is None:
        raise HTTPException(409, "Model Run has no current completed response")
    _context_snapshot(session, turn, run, actor)
    return "reported", digest, payload.source_revision


def register_mission_contract_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{workspace_id}/missions/{mission_id}/contracts"

    @app.get(base)
    def list_contracts(workspace_id: str, mission_id: str):
        with factory() as session:
            _mission_and_plan(session, workspace_id, mission_id)
            rows = session.scalars(select(MissionContractRevisionRow).where(
                MissionContractRevisionRow.workspace_id == workspace_id,
                MissionContractRevisionRow.mission_id == mission_id,
            ).order_by(MissionContractRevisionRow.revision)).all()
            return {"items": [{
                "id": row.id, "revision": row.revision, "parent_revision": row.parent_revision,
                "source_plan_sha256": row.source_plan_sha256, "contract_sha256": row.contract_sha256,
                "state": row.state, "change_summary": row.change_summary,
                "contract": json.loads(row.contract_json),
                "coverage": json.loads(row.coverage_json) if row.coverage_json else None,
                "created_by": row.created_by, "approved_by": row.approved_by,
                "approved_at": row.approved_at, "created_at": row.created_at,
            } for row in rows]}

    @app.post(base, status_code=201)
    def create_contract(workspace_id: str, mission_id: str, payload: ContractCreate, request: Request):
        actor = principal(request)
        with factory.begin() as session:
            mission, plan_sha = _mission_and_plan(session, workspace_id, mission_id, lock=True)
            if payload.contract.original_request != mission.objective:
                raise HTTPException(409, "The original Mission request must be preserved exactly")
            existing = session.scalar(select(MissionContractRevisionRow).where(
                MissionContractRevisionRow.workspace_id == workspace_id,
                MissionContractRevisionRow.request_key == str(payload.request_id),
            ))
            encoded = _canonical(payload.contract.model_dump(mode="json")).decode("utf-8")
            digest = _hash(encoded.encode("utf-8"))
            if existing:
                if (existing.mission_id != mission_id or existing.source_plan_sha256 != plan_sha or
                        existing.source_plan_sha256 != payload.source_plan_sha256 or
                        existing.parent_revision != payload.parent_revision or
                        existing.change_summary != payload.change_summary or
                        existing.contract_sha256 != digest or existing.created_by != actor):
                    raise HTTPException(409, "Contract request ID already used for different content")
                return {"id": existing.id, "revision": existing.revision,
                        "contract_sha256": existing.contract_sha256, "state": existing.state}
            latest = session.scalar(select(MissionContractRevisionRow).where(
                MissionContractRevisionRow.workspace_id == workspace_id,
                MissionContractRevisionRow.mission_id == mission_id,
            ).order_by(MissionContractRevisionRow.revision.desc()).limit(1))
            latest_revision = latest.revision if latest else 0
            approved = session.scalar(select(MissionContractRevisionRow).where(
                MissionContractRevisionRow.workspace_id == workspace_id,
                MissionContractRevisionRow.mission_id == mission_id,
                MissionContractRevisionRow.state == "approved",
            ).order_by(MissionContractRevisionRow.revision.desc()).limit(1))
            if (payload.expected_revision != latest_revision or payload.source_plan_sha256 != plan_sha or
                    (approved and payload.parent_revision != approved.revision) or
                    (not approved and payload.parent_revision is not None)):
                raise HTTPException(409, "Contract base changed; refresh the current approved revision")
            if latest and latest.state == "draft":
                raise HTTPException(409, "The preceding contract revision still requires review")
            row = MissionContractRevisionRow(
                workspace_id=workspace_id, mission_id=mission_id, revision=latest_revision + 1,
                original_request=mission.objective, request_key=str(payload.request_id), parent_revision=payload.parent_revision,
                source_plan_sha256=plan_sha, contract_sha256=digest, contract_json=encoded,
                coverage_json=None, state="draft", change_summary=payload.change_summary,
                created_by=actor,
            )
            session.add(row)
            session.flush()
            return {"id": row.id, "revision": row.revision,
                    "contract_sha256": row.contract_sha256, "state": row.state}

    @app.post(base + "/{revision}/coverage")
    def save_contract_coverage(workspace_id: str, mission_id: str, revision: int,
                               payload: ContractCoverage, request: Request):
        actor = principal(request)
        with factory.begin() as session:
            mission, plan_sha = _mission_and_plan(session, workspace_id, mission_id, lock=True)
            row = session.scalar(select(MissionContractRevisionRow).where(
                MissionContractRevisionRow.workspace_id == workspace_id,
                MissionContractRevisionRow.mission_id == mission_id,
                MissionContractRevisionRow.revision == revision,
            ).with_for_update())
            if not row or row.state != "draft" or row.created_by != actor:
                raise HTTPException(404, "Draft contract not found")
            if row.source_plan_sha256 != plan_sha or row.contract_sha256 != payload.expected_contract_sha256:
                raise HTTPException(409, "Contract or approved Mission plan changed")
            contract = _contract(row)
            coverage = _validate_coverage(session, workspace_id, mission_id, plan_sha,
                                          contract, payload.items)
            row.coverage_json = _canonical(coverage).decode("utf-8")
            return {"revision": row.revision, "contract_sha256": row.contract_sha256,
                    "coverage": coverage, "state": "draft"}

    @app.post(base + "/{revision}/approve")
    def approve_contract(workspace_id: str, mission_id: str, revision: int,
                         payload: dict, request: Request):
        _require_reviewer(request, workspace_id)
        actor = principal(request)
        expected = payload.get("expected_contract_sha256") if isinstance(payload, dict) else None
        if not isinstance(expected, str) or not __import__("re").fullmatch(SHA_PATTERN, expected):
            raise HTTPException(422, "Exact contract hash is required")
        with factory.begin() as session:
            from agentic_company.mission_documents import _require_write_authority
            from agentic_company.mission_tasks import lock_task_graph

            _require_write_authority(session, request, workspace_id, actor, "review")
            lock_task_graph(session, mission_id)
            mission, plan_sha = _mission_and_plan(session, workspace_id, mission_id, lock=True)
            row = session.scalar(select(MissionContractRevisionRow).where(
                MissionContractRevisionRow.workspace_id == workspace_id,
                MissionContractRevisionRow.mission_id == mission_id,
                MissionContractRevisionRow.revision == revision,
            ).with_for_update())
            if not row or row.state != "draft":
                raise HTTPException(404, "Draft contract not found")
            if request.app.state.security.enabled and row.created_by == actor:
                raise HTTPException(403, "A separate reviewer must approve the Mission contract")
            if row.source_plan_sha256 != plan_sha or row.contract_sha256 != expected or not row.coverage_json:
                raise HTTPException(409, "Contract, coverage or approved plan changed")
            contract = _contract(row)
            try:
                coverage_items = [CoverageItem.model_validate(item) for item in json.loads(row.coverage_json)]
            except (ValueError, TypeError):
                raise HTTPException(503, "Stored contract coverage is invalid") from None
            coverage = _validate_coverage(session, workspace_id, mission_id, plan_sha, contract, coverage_items)
            from agentic_company.contract_consistency import require_consistent_output_cardinality
            require_consistent_output_cardinality(contract)
            # Do not approve or bind any Task until every declared input is
            # resolved in the reviewer's current scope and exact revision.
            from agentic_company.contract_sources import require_contract_sources
            require_contract_sources(session, workspace_id, mission, contract, actor,
                                     allow_private=not request.app.state.security.enabled)
            previous = session.scalar(select(MissionContractRevisionRow).where(
                MissionContractRevisionRow.workspace_id == workspace_id,
                MissionContractRevisionRow.mission_id == mission_id,
                MissionContractRevisionRow.state == "approved",
            ).order_by(MissionContractRevisionRow.revision.desc()).limit(1).with_for_update())
            if row.parent_revision != (previous.revision if previous else None):
                raise HTTPException(409, "Contract approval base changed")
            prior_pin = ((previous.revision, previous.contract_sha256) if previous else (None, None))
            if previous:
                from agentic_company.db import TaskDispatchRow
                tasks = session.scalars(select(MissionTaskRow).where(
                    MissionTaskRow.workspace_id == workspace_id,
                    MissionTaskRow.mission_id == mission_id,
                ).with_for_update()).all()
                if any(task.state != "pending" or task.attempts > 0 or
                       session.get(TaskDispatchRow, task.id) is not None
                       for task in tasks):
                    raise HTTPException(409, "A changed Mission contract requires a new plan before execution has begun")
            row.state = "approved"
            row.approved_by = actor
            row.approved_at = datetime.now(timezone.utc)
            session.flush()
            materialized = _bind_approved_tasks(session, mission, plan_sha, row, coverage, prior_pin)
            if previous:
                previous.state = "superseded"
            return {"revision": row.revision, "contract_sha256": row.contract_sha256,
                    "state": row.state, "approved_at": row.approved_at,
                    "bound_task_count": len(materialized)}

    @app.get(base + "/{revision}/evidence")
    def list_criterion_evidence(workspace_id: str, mission_id: str, revision: int, request: Request):
        with factory() as session:
            _, current_plan_sha = _mission_and_plan(session, workspace_id, mission_id)
            row = session.scalar(select(MissionContractRevisionRow).where(
                MissionContractRevisionRow.workspace_id == workspace_id,
                MissionContractRevisionRow.mission_id == mission_id,
                MissionContractRevisionRow.revision == revision,
            ))
            if not row:
                raise HTTPException(404, "Contract revision not found")
            contract = _contract(row)
            evidence = session.scalars(select(MissionCriterionEvidenceRow).where(
                MissionCriterionEvidenceRow.workspace_id == workspace_id,
                MissionCriterionEvidenceRow.mission_id == mission_id,
                MissionCriterionEvidenceRow.contract_revision == revision,
            ).order_by(MissionCriterionEvidenceRow.created_at, MissionCriterionEvidenceRow.id)).all()
            current_verdicts = {}
            coverage = json.loads(row.coverage_json) if row.coverage_json else []
            criteria_by_id = {criterion.id: criterion for criterion in contract.criteria}
            criterion_tasks = {item["target_id"]: set(item["task_ids"]) for item in coverage
                               if item["target_kind"] == "criterion"}
            viewer = principal(request)
            for item in evidence:
                try:
                    criterion = criteria_by_id.get(item.criterion_id)
                    if (row.state != "approved" or row.source_plan_sha256 != current_plan_sha or
                            not criterion or item.check_identity != criterion.check_id or
                            item.task_id not in criterion_tasks.get(item.criterion_id, set()) or
                            not _evidence_type_matches(criterion, item.evidence_type)):
                        current_verdicts[item.id] = "unknown"
                        continue
                    task = session.get(MissionTaskRow, item.task_id)
                    if (not task or task.workspace_id != workspace_id or task.mission_id != mission_id or
                            task.contract_revision != row.revision or task.contract_sha256 != row.contract_sha256):
                        current_verdicts[item.id] = "unknown"
                        continue
                    owner = session.get(WorkspaceMemberRow, (workspace_id, item.actor))
                    if item.actor != "local-operator" and owner is None:
                        current_verdicts[item.id] = "unknown"
                        continue
                    evidence_payload = CriterionEvidenceCreate(
                        request_id=UUID(item.request_key),
                        task_id=UUID(item.task_id) if item.task_id else None,
                        evidence_type=item.evidence_type,
                        evidence_ref_id=UUID(item.evidence_ref_id),
                        evidence_sha256=item.evidence_sha256,
                        check_identity=item.check_identity,
                        source_revision=item.source_revision,
                    )
                    verdict, digest, source_revision = _verify_evidence(
                        session, workspace_id, mission_id, current_plan_sha,
                        item.task_id, evidence_payload, item.actor,
                    )
                    # An earlier submitter's access does not confer visibility
                    # on a different reader of the criterion ledger.
                    if viewer != item.actor:
                        _verify_evidence(session, workspace_id, mission_id, current_plan_sha,
                                         item.task_id, evidence_payload, viewer)
                    if (digest != item.evidence_sha256 or verdict != item.verdict or
                            (item.source_revision and source_revision != item.source_revision)):
                        current_verdicts[item.id] = "unknown"
                    else:
                        current_verdicts[item.id] = verdict
                except (HTTPException, ValueError, TypeError, AttributeError):
                    current_verdicts[item.id] = "unknown"
            items = [{
                "id": item.id, "criterion_id": item.criterion_id, "task_id": item.task_id,
                "evidence_type": item.evidence_type, "evidence_ref_id": item.evidence_ref_id,
                "evidence_sha256": item.evidence_sha256, "verdict": item.verdict,
                "current_verdict": current_verdicts.get(item.id, "unknown"),
                "check_identity": item.check_identity, "source_revision": item.source_revision,
                "actor": item.actor, "created_at": item.created_at,
            } for item in evidence]
            summaries = []
            for criterion in contract.criteria:
                rows = [item for item in evidence if item.criterion_id == criterion.id]
                target = next((item for item in coverage if item["target_kind"] == "criterion" and
                               item["target_id"] == criterion.id), None)
                expected_tasks = set(target["task_ids"]) if target else set()
                latest_by_task = {}
                for item in rows:
                    key = item.task_id or item.evidence_ref_id
                    if key not in latest_by_task or item.created_at > latest_by_task[key].created_at:
                        latest_by_task[key] = item
                current = {key: current_verdicts.get(item.id, "unknown")
                           for key, item in latest_by_task.items()}
                if any(value == "unknown" for value in current.values()):
                    status = "blocked"
                elif any(value == "fail" for value in current.values()):
                    status = "failed"
                elif any(value in {"skipped", "not_run", "partial"} for value in current.values()):
                    status = "blocked"
                elif not rows or (expected_tasks and not expected_tasks.issubset(set(latest_by_task))):
                    status = "missing"
                elif all(value == "pass" for value in current.values()):
                    status = "satisfied"
                else:
                    status = "recorded_unverified"
                summaries.append({"criterion_id": criterion.id, "check_id": criterion.check_id,
                                  "mandatory": criterion.mandatory, "status": status,
                                  "expected_task_count": len(expected_tasks), "evidence_count": len(rows)})
            return {"revision": revision, "state": row.state,
                    "criteria": summaries, "items": items,
                    "verified_completion": bool(summaries) and all(
                        not item["mandatory"] or item["status"] == "satisfied" for item in summaries
                    )}

    @app.post(base + "/{revision}/criteria/{criterion_id}/evidence", status_code=201)
    def add_criterion_evidence(workspace_id: str, mission_id: str, revision: int,
                               criterion_id: str, payload: CriterionEvidenceCreate, request: Request):
        actor = principal(request)
        with factory.begin() as session:
            _, plan_sha = _mission_and_plan(session, workspace_id, mission_id, lock=True)
            contract_row = session.scalar(select(MissionContractRevisionRow).where(
                MissionContractRevisionRow.workspace_id == workspace_id,
                MissionContractRevisionRow.mission_id == mission_id,
                MissionContractRevisionRow.revision == revision,
                MissionContractRevisionRow.state == "approved",
            ).with_for_update())
            if not contract_row or contract_row.source_plan_sha256 != plan_sha:
                raise HTTPException(409, "Current approved contract revision required")
            contract = _contract(contract_row)
            criterion = next((item for item in contract.criteria if item.id == criterion_id), None)
            if criterion is None:
                raise HTTPException(404, "Contract criterion not found")
            task_id = str(payload.task_id) if payload.task_id else None
            if payload.evidence_type == "document_review":
                from agentic_company.mission_documents import MissionDocumentOutputRow
                output = session.get(MissionDocumentOutputRow, str(payload.evidence_ref_id))
                if not output or output.workspace_id != workspace_id or output.mission_id != mission_id:
                    raise HTTPException(404, "Document review evidence not found")
                if task_id is None:
                    task_id = output.task_id
                elif task_id != output.task_id:
                    raise HTTPException(409, "Document review Task scope changed")
            if not _evidence_type_matches(criterion, payload.evidence_type):
                raise HTTPException(422, "Evidence type does not match the criterion contract")
            if payload.check_identity is not None and payload.check_identity != criterion.check_id:
                raise HTTPException(422, "Evidence check identity does not match the criterion")
            coverage = json.loads(contract_row.coverage_json or "[]")
            covered_tasks = next((set(item["task_ids"]) for item in coverage
                                  if item["target_kind"] == "criterion" and item["target_id"] == criterion.id), set())
            if task_id not in covered_tasks:
                raise HTTPException(409, "Evidence must belong to a Task mapped to this criterion")
            if task_id:
                task = session.scalar(select(MissionTaskRow).where(
                    MissionTaskRow.workspace_id == workspace_id,
                    MissionTaskRow.mission_id == mission_id,
                    MissionTaskRow.id == task_id,
                ))
                if (not task or task.plan_sha256 != plan_sha or task.contract_revision != revision or
                        task.contract_sha256 != contract_row.contract_sha256):
                    raise HTTPException(404, "Evidence Task not bound to the approved contract")
            verdict, evidence_sha, source_revision = _verify_evidence(
                session, workspace_id, mission_id, plan_sha, task_id, payload, actor)
            if evidence_sha != payload.evidence_sha256:
                raise HTTPException(409, "Evidence hash does not match its authoritative source")
            if payload.source_revision is not None and source_revision != payload.source_revision:
                raise HTTPException(409, "Evidence revision does not match its authoritative source")
            existing = session.scalar(select(MissionCriterionEvidenceRow).where(
                MissionCriterionEvidenceRow.workspace_id == workspace_id,
                MissionCriterionEvidenceRow.request_key == str(payload.request_id),
            ))
            if existing:
                if (existing.mission_id != mission_id or existing.contract_revision != revision or
                        existing.criterion_id != criterion_id or existing.evidence_ref_id != str(payload.evidence_ref_id) or
                        existing.actor != actor or existing.task_id != task_id or
                        existing.evidence_type != payload.evidence_type or
                        existing.evidence_sha256 != evidence_sha or
                        existing.check_identity != criterion.check_id or
                        existing.source_revision != source_revision):
                    raise HTTPException(409, "Evidence request ID already used for another record")
                return {"id": existing.id, "verdict": existing.verdict, "evidence_sha256": existing.evidence_sha256}
            row = MissionCriterionEvidenceRow(
                workspace_id=workspace_id, mission_id=mission_id, contract_revision=revision,
                criterion_id=criterion_id, task_id=task_id, request_key=str(payload.request_id),
                evidence_type=payload.evidence_type, evidence_ref_id=str(payload.evidence_ref_id),
                evidence_sha256=evidence_sha, verdict=verdict,
                check_identity=payload.check_identity or criterion.check_id,
                source_revision=payload.source_revision or source_revision,
                actor=actor, observed_at=datetime.now(timezone.utc),
            )
            session.add(row)
            session.flush()
            return {"id": row.id, "criterion_id": row.criterion_id,
                    "verdict": row.verdict, "evidence_sha256": row.evidence_sha256}
