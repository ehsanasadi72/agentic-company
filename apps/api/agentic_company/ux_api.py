"""Scoped UI read models and plan-bound human clarifications; no execution."""
import hashlib
import json
import time
from collections import defaultdict
from datetime import timezone
from uuid import uuid4
from fastapi import HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from agentic_company.db import (AgentProfileRow, GitWorktreeRow, MissionExecutionRow, MissionPatchDraftRow,
                         MissionRow, MissionTaskRow, ProjectMissionLinkRow, ProjectRow,
                         ProjectTaskLinkRow, RepositoryCheckoutRow, WorkspaceRow)
from agentic_company.task_work_status import current_qa
from agentic_company.ux_models import PlanClarificationRow, WorkerObservationRow
from agentic_company.worker_observation import KINDS, observation_state


def review_projects(session, workspace_id, link, subject, ids):
    projects = defaultdict(dict)
    if ids:
        for subject_id, project_id, name in session.execute(
            select(subject, ProjectRow.id, ProjectRow.name).select_from(link)
            .join(ProjectRow, and_(ProjectRow.workspace_id == link.workspace_id, ProjectRow.id == link.project_id))
            .where(link.workspace_id == workspace_id, subject.in_(ids)).order_by(ProjectRow.name, ProjectRow.id)
        ):
            projects[subject_id][project_id] = name
    return projects


class AnswerCreate(BaseModel):
    plan_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    question_index: int = Field(ge=0, le=4)
    expected_version: int = Field(ge=0, lt=20)
    answer: str = Field(min_length=1, max_length=2000)


def register_ux_routes(app, factory):
    def workspace(session, wid):
        if session.get(WorkspaceRow, wid) is None:
            raise HTTPException(404, "Workspace not found")
    def mission(session, wid, mid, *, lock=False):
        query = select(MissionRow).where(MissionRow.id == mid, MissionRow.workspace_id == wid)
        row = session.scalar(query.with_for_update() if lock else query)
        if row is None:
            raise HTTPException(404, "Mission not found")
        return row
    def questions(session, row):
        if not row.proposal_json:
            return {"plan_sha256": None, "questions": []}
        sha = hashlib.sha256(row.proposal_json.encode()).hexdigest()
        notes = session.scalars(select(PlanClarificationRow).where(
            PlanClarificationRow.mission_id == row.id, PlanClarificationRow.workspace_id == row.workspace_id,
            PlanClarificationRow.plan_sha256 == sha).order_by(PlanClarificationRow.version)).all()
        return {"plan_sha256": sha, "questions": [{"index": i, "question": text,
            "revisions": [{"answer": n.answer, "version": n.version} for n in notes if n.question_index == i]}
            for i, text in enumerate(json.loads(row.proposal_json).get("open_questions", []))]}

    @app.get("/api/workspaces/{workspace_id}/setup")
    def setup(workspace_id: str):
        with factory() as session:
            workspace(session, workspace_id)
            now = int(time.time())
            rows = {r.kind: r for r in session.scalars(select(WorkerObservationRow))}
            def count(model, *conditions):
                return session.scalar(select(func.count()).select_from(model).where(model.workspace_id == workspace_id, *conditions))
            return {"enabled_agents": count(AgentProfileRow, AgentProfileRow.enabled.is_(True)),
                "ready_checkouts": count(RepositoryCheckoutRow, RepositoryCheckoutRow.state == "ready"),
                "ready_worktrees": count(GitWorktreeRow, GitWorktreeRow.state == "ready"),
                "workers": [{"kind": kind, "observation": observation_state(rows.get(kind), now),
                    "seen_at": rows[kind].seen_at if kind in rows else None,
                    "model_configuration": rows[kind].model_configuration if kind in rows else "unknown"} for kind in KINDS],
                "provider_connectivity": "not_checked", "execution_isolation": "not_verified", "release_ready": False}

    @app.get("/api/workspaces/{workspace_id}/reviews")
    def reviews(workspace_id: str, limit: int = Query(default=100, ge=1, le=100), offset: int = Query(default=0, ge=0, le=100000)):
        with factory() as session:
            workspace(session, workspace_id)
            rows, total, skip = [], 0, offset
            for model, states, kind in [(MissionRow, ["proposed"], "plan"), (MissionPatchDraftRow, ["proposed"], "patch"),
                (MissionRow, ["review_ready"], "execution"), (MissionTaskRow, ["review_ready"], "task")]:
                clause = (model.workspace_id == workspace_id, model.state.in_(states))
                count = session.scalar(select(func.count()).select_from(model).where(*clause))
                total += count
                if skip >= count:
                    skip -= count
                    continue
                available = limit - len(rows)
                if not available:
                    continue
                query_offset = skip
                skip = 0
                stamp = model.created_at if kind == "patch" else model.updated_at
                rows.extend((kind, row) for row in session.scalars(select(model).where(*clause)
                    .order_by(stamp.desc(), model.id).offset(query_offset).limit(available)))
            mission_ids = {row.id if isinstance(row, MissionRow) else row.mission_id for _, row in rows}
            task_ids = {row.id for kind, row in rows if kind == "task"}
            qa_page = []
            for job, title, _ in current_qa(session, workspace_id, awaiting_review=True):
                total += 1
                if skip:
                    skip -= 1
                elif len(rows) + len(qa_page) < limit:
                    qa_page.append((job, title))
                    mission_ids.add(job.mission_id)
                    task_ids.add(job.task_id)
            execution_ids = {row.id for kind, row in rows if kind == "execution"}
            executions = {}
            if execution_ids:
                executions = {row.mission_id: row for row in session.scalars(select(MissionExecutionRow).where(
                    MissionExecutionRow.workspace_id == workspace_id, MissionExecutionRow.mission_id.in_(execution_ids)))}
            mission_projects = review_projects(session, workspace_id, ProjectMissionLinkRow, ProjectMissionLinkRow.mission_id, mission_ids)
            task_projects = review_projects(session, workspace_id, ProjectTaskLinkRow, ProjectTaskLinkRow.task_id, task_ids)
            items = []
            for kind, row in rows:
                mid = row.id if isinstance(row, MissionRow) else row.mission_id
                tid = row.id if kind == "task" else None
                task_version, evidence_sha = None, None
                if kind == "plan" and row.proposal_json:
                    evidence_sha = hashlib.sha256(row.proposal_json.encode()).hexdigest()
                elif kind == "execution" and mid in executions:
                    evidence_sha = executions[mid].replacement_sha256
                elif kind == "task":
                    task_version, evidence_sha = row.version, row.evidence_sha256
                elif kind == "patch":
                    evidence_sha = row.replacement_sha256
                projects = {**mission_projects[mid], **task_projects[tid]}
                when = row.created_at if kind == "patch" else row.updated_at
                items.append({"kind": kind, "mission_id": mid, "task_id": tid, "review_id": row.id,
                    "title": (row.objective if isinstance(row, MissionRow) else row.title if kind == "task" else row.file_path)[:400],
                    "state": row.state, "projects": [{"id": pid, "name": name} for pid, name in projects.items()],
                    "recorded_at": (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).isoformat(),
                    "evidence_sha256": evidence_sha, "task_version": task_version})
            for job, title in qa_page:
                projects = {**mission_projects[job.mission_id], **task_projects[job.task_id]}
                when = job.created_at
                items.append({"kind": "functional_qa", "mission_id": job.mission_id, "task_id": job.task_id,
                    "review_id": job.job_id, "receipt_id": job.receipt_run_id, "qa_version": job.version,
                    "title": title[:400], "state": job.state,
                    "projects": [{"id": pid, "name": name} for pid, name in projects.items()],
                    "recorded_at": (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).isoformat(),
                    "evidence_sha256": job.source_sha256, "task_version": None})
            return {"items": items, "total": total, "truncated": offset + len(items) < total, "offset": offset, "release_ready": False}

    @app.get("/api/workspaces/{workspace_id}/missions/{mission_id}/questions")
    def get_questions(workspace_id: str, mission_id: str):
        with factory() as session:
            return questions(session, mission(session, workspace_id, mission_id))

    @app.put("/api/workspaces/{workspace_id}/missions/{mission_id}/questions")
    def answer_question(workspace_id: str, mission_id: str, payload: AnswerCreate):
        try:
            payload.answer.encode("utf-8")
        except UnicodeError:
            raise HTTPException(422, "Answer must be valid UTF-8 text") from None
        if "\x00" in payload.answer:
            raise HTTPException(422, "Answer must not contain NUL characters")
        if not payload.answer.strip():
            raise HTTPException(422, "Answer must contain text")
        with factory() as session:
            row = mission(session, workspace_id, mission_id, lock=True)
            snapshot = questions(session, row)
            if row.state not in {"proposed", "revision_failed", "interrupted"} or snapshot["plan_sha256"] != payload.plan_sha256:
                raise HTTPException(409, "Plan changed or is no longer proposed; refresh")
            if payload.question_index >= len(snapshot["questions"]):
                raise HTTPException(409, "Question is not in this plan")
            revisions = snapshot["questions"][payload.question_index]["revisions"]
            current = revisions[-1]["version"] if revisions else 0
            if current != payload.expected_version:
                raise HTTPException(409, "Clarification changed; refresh before saving")
            session.add(PlanClarificationRow(id=str(uuid4()), workspace_id=workspace_id, mission_id=mission_id,
                plan_sha256=payload.plan_sha256, question_index=payload.question_index, version=current + 1,
                answer=payload.answer.strip(), created_at=int(time.time())))
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent clarification; refresh") from None
            return questions(session, row)
