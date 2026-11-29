"""Workspace-visible work reports pinned to Task plan and attachment revisions."""
from datetime import timezone
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, select

from agentic_company.db import ManagedArtifactRow, MissionTaskWorkReportRow

WORK_REPORT_LIMIT = 12


class NewWorkReport(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    expected_plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_version: int = Field(ge=1)
    kind: Literal["reproduction", "patch_candidate", "local_validation"]
    summary: str = Field(min_length=10, max_length=1800)
    source_revision: str | None = Field(default=None, pattern=r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
    artifact_id: UUID
    artifact_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("summary")
    @classmethod
    def validate_summary(cls, value: str) -> str:
        from agentic_company.conversations import valid_text

        return valid_text(value)


def reports_for_task(session, task):
    if task.mission_id is None or task.plan_sha256 is None:
        return []
    report = MissionTaskWorkReportRow
    artifact = ManagedArtifactRow
    rows = session.execute(select(report, artifact.filename).outerjoin(artifact, and_(
        artifact.workspace_id == report.workspace_id,
        artifact.id == report.artifact_id,
        artifact.visibility == "workspace",
        artifact.status == "active",
        artifact.sha256 == report.artifact_sha256,
    )).where(
        report.workspace_id == task.workspace_id, report.mission_id == task.mission_id,
        report.task_id == task.id, report.plan_sha256 == task.plan_sha256,
    ).order_by(report.created_at.desc(), report.id.desc()).limit(WORK_REPORT_LIMIT))
    return [{
        "id": row.id, "kind": row.kind, "summary": row.summary,
        "created_at": row.created_at.replace(tzinfo=timezone.utc) if row.created_at.tzinfo is None else row.created_at,
        "source_revision": row.source_revision,
        "task_version": row.task_version, "artifact_sha256": row.artifact_sha256,
        "artifact": {"id": row.artifact_id, "filename": filename} if filename is not None else None,
    } for row, filename in rows]


def record_work_report(session, task, plan_sha, actor, payload: NewWorkReport):
    from agentic_company.managed_artifacts import verified_content, visible_artifact

    if task.plan_sha256 != plan_sha or payload.expected_plan_sha256 != plan_sha:
        raise HTTPException(409, "Approved Task plan changed; reload before recording evidence")
    reports = reports_for_task(session, task)
    values = {
        "plan_sha256": plan_sha, "task_version": payload.expected_version,
        "kind": payload.kind, "summary": payload.summary, "source_revision": payload.source_revision,
        "artifact_id": str(payload.artifact_id), "artifact_sha256": payload.artifact_sha256,
    }
    prior = session.scalar(select(MissionTaskWorkReportRow).where(
        MissionTaskWorkReportRow.task_id == task.id, MissionTaskWorkReportRow.submitted_by == actor,
        MissionTaskWorkReportRow.request_key == str(payload.request_id)))
    if prior:
        if any(getattr(prior, field) != value for field, value in values.items()):
            raise HTTPException(409, "Request ID already used for different evidence")
        return next(report for report in reports if report["id"] == prior.id)
    if task.version != payload.expected_version:
        raise HTTPException(409, "Task version changed; reload before recording evidence")
    if len(reports) >= WORK_REPORT_LIMIT:
        raise HTTPException(409, "Task work report limit reached")
    artifact = visible_artifact(session, task.workspace_id, str(payload.artifact_id), actor,
                                owner_only=True, lock=True)
    if artifact.visibility != "workspace" or artifact.sha256 != payload.artifact_sha256:
        raise HTTPException(409, "A matching workspace-visible attachment is required")
    verified_content(artifact)
    row = MissionTaskWorkReportRow(workspace_id=task.workspace_id, mission_id=task.mission_id,
                                  task_id=task.id, submitted_by=actor, request_key=str(payload.request_id), **values)
    session.add(row)
    session.flush()
    return next(report for report in reports_for_task(session, task) if report["id"] == row.id)
