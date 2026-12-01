"""One read-only Workspace inbox over standalone and Mission business Tasks."""

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import (ManualTaskDependencyRow, MissionTaskDependencyRow, MissionTaskRow,
                         ProjectMissionLinkRow, ProjectRow, ProjectTaskLinkRow, TaskAttentionReadRow, TaskTagRow, WorkspaceRow)
from agentic_company.manual_task_relationships import count_unfinished_prerequisites
from agentic_company.mission_tasks import MAX_ATTEMPTS, pending_dependencies
from agentic_company.task_work_status import QA_REVIEW_STATES, approved_plans, assignment_issues, qa_summaries, work_readiness
from agentic_company.task_tags import register_task_tag_routes, tags_by_task, task_tag
from agentic_company.workspace_work_summary import prepare_summary_snapshot, summarize_work


ATTENTION_STATES = {"blocked", "needs_changes"}
SCAN_SIZE = 200


class ReadAttentionCue(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    cue: str = Field(pattern=r"^[a-f0-9]{64}$")


def attention_cue(row, readiness, waits, assignment, qa):
    if not (readiness in {"earlier_plan", "plan_review", "attempts_exhausted"} or
            row.state in ATTENTION_STATES or waits or assignment or
            (qa and qa["state"] in QA_REVIEW_STATES | {"rework_required", "blocked"})):
        return None
    basis = [row.id, row.version, row.state, readiness, waits, assignment, qa]
    return hashlib.sha256(json.dumps(basis, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inbox_waits(session: Session, workspace_id: str, rows: list[MissionTaskRow]) -> dict[str, int]:
    pending_missions = {row.id: row for row in rows if row.mission_id and row.state == "pending"}
    counts = count_unfinished_prerequisites(session, workspace_id, [
        row.id for row in rows if not row.mission_id and row.state in {"pending", "human_in_progress"}
    ])
    if pending_missions:
        edge = MissionTaskDependencyRow
        dependencies: dict[str, list[str]] = defaultdict(list)
        for task_id, prerequisite_id in session.execute(
            select(edge.task_id, edge.prerequisite_id).where(
                edge.workspace_id == workspace_id, edge.task_id.in_(pending_missions))
        ):
            dependencies[task_id].append(prerequisite_id)
        for task_id, prerequisite_ids in dependencies.items():
            counts[task_id] = len(pending_dependencies(session, pending_missions[task_id], prerequisite_ids))
    return counts


def inbox_projects(session: Session, workspace_id: str, page: list[MissionTaskRow]) -> dict[str, list[dict]]:
    if not page:
        return {}
    task_projects, mission_projects = defaultdict(list), defaultdict(list)
    for link, subject, ids, output in (
        (ProjectTaskLinkRow, ProjectTaskLinkRow.task_id, [row.id for row in page], task_projects),
        (ProjectMissionLinkRow, ProjectMissionLinkRow.mission_id,
         [row.mission_id for row in page if row.mission_id], mission_projects),
    ):
        if not ids:
            continue
        for subject_id, project_id, name in session.execute(select(subject, ProjectRow.id, ProjectRow.name)
            .join(ProjectRow, (ProjectRow.workspace_id == link.workspace_id) & (ProjectRow.id == link.project_id))
            .where(link.workspace_id == workspace_id, subject.in_(ids)).order_by(ProjectRow.name, ProjectRow.id)):
            output[subject_id].append({"id": project_id, "name": name})
    return {row.id: list({project["id"]: project for project in [
        *task_projects[row.id], *mission_projects[row.mission_id],
    ]}.values()) for row in page}


def register_task_inbox_routes(app: FastAPI, factory: sessionmaker) -> None:
    register_task_tag_routes(app, factory)

    @app.put("/api/workspaces/{workspace_id}/work-inbox/{task_id}/attention-read")
    def mark_attention_read(workspace_id: str, task_id: UUID, payload: ReadAttentionCue, request: Request):
        actor = principal(request)
        tid = str(task_id)
        with factory.begin() as session:
            row = session.scalar(select(MissionTaskRow).where(MissionTaskRow.id == tid,
                MissionTaskRow.workspace_id == workspace_id).with_for_update())
            if not row:
                raise HTTPException(404, "Task not found")
            waits = inbox_waits(session, workspace_id, [row]).get(tid, 0)
            assignment = assignment_issues(session, workspace_id, [row]).get(tid)
            qa = qa_summaries(session, workspace_id, [row]).get(tid)
            readiness = work_readiness(row, approved_plans(session, workspace_id, [row]), assignment, waits, MAX_ATTEMPTS)
            cue = attention_cue(row, readiness, waits, assignment, qa)
            if cue != payload.cue:
                raise HTTPException(409, "Task attention changed. Refresh to see its current state.")
            receipt = session.get(TaskAttentionReadRow, (workspace_id, tid, actor))
            if receipt is None:
                receipt = TaskAttentionReadRow(workspace_id=workspace_id, task_id=tid, principal_id=actor,
                                               cue=cue, read_at=datetime.now(timezone.utc))
                session.add(receipt)
            elif receipt.cue != cue:
                receipt.cue = cue
                receipt.read_at = datetime.now(timezone.utc)
            return {"cue": cue, "read": True}

    @app.get("/api/workspaces/{workspace_id}/work-inbox")
    def list_work(workspace_id: str, request: Request, response: Response,
                  limit: int = Query(default=25, ge=1, le=100),
                  after: UUID | None = None,
                  kind: Literal["standalone", "mission"] | None = None,
                  owner: Literal["mine", "agent", "unassigned"] | None = None,
                  attention: bool = False,
                  project_id: UUID | None = None,
                  tag: str | None = Query(default=None, min_length=1, max_length=80),
                  q: str | None = Query(default=None, min_length=1, max_length=120),
                  include_summary: bool = False):
        actor = principal(request)
        if include_summary and after is not None:
            raise HTTPException(422, "Request the work summary on the first page.")
        with factory() as session:
            if include_summary:
                prepare_summary_snapshot(session)
                response.headers["Cache-Control"] = "no-store"
            observed_at = datetime.now(timezone.utc)
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            statement = select(MissionTaskRow).where(MissionTaskRow.workspace_id == workspace_id)
            if kind == "standalone":
                statement = statement.where(MissionTaskRow.mission_id.is_(None))
            elif kind == "mission":
                statement = statement.where(MissionTaskRow.mission_id.is_not(None))
            if owner == "mine":
                statement = statement.where(MissionTaskRow.owner_principal_id == actor)
            elif owner == "agent":
                statement = statement.where(MissionTaskRow.owner_agent_id.is_not(None),
                                            MissionTaskRow.owner_principal_id.is_(None))
            elif owner == "unassigned":
                statement = statement.where(MissionTaskRow.owner_agent_id.is_(None),
                                            MissionTaskRow.owner_principal_id.is_(None))
            if project_id is not None:
                project = str(project_id)
                direct = select(ProjectTaskLinkRow.task_id).where(
                    ProjectTaskLinkRow.workspace_id == workspace_id, ProjectTaskLinkRow.project_id == project)
                via_mission = select(ProjectMissionLinkRow.mission_id).where(
                    ProjectMissionLinkRow.workspace_id == workspace_id, ProjectMissionLinkRow.project_id == project)
                statement = statement.where(or_(MissionTaskRow.id.in_(direct), MissionTaskRow.mission_id.in_(via_mission)))
            if tag is not None:
                key, _ = task_tag(tag)
                tagged = select(TaskTagRow.task_id).where(TaskTagRow.workspace_id == workspace_id,
                                                         TaskTagRow.tag_key == key)
                statement = statement.where(MissionTaskRow.id.in_(tagged))
            if q and q.strip():
                query = q.strip()
                statement = statement.where(or_(MissionTaskRow.title.icontains(query, autoescape=True),
                                                MissionTaskRow.expected_result.icontains(query, autoescape=True)))
            if after is not None:
                cursor = session.get(MissionTaskRow, str(after))
                if cursor is None or cursor.workspace_id != workspace_id:
                    raise HTTPException(404, "Inbox cursor not found")
                statement = statement.where(or_(MissionTaskRow.created_at < cursor.created_at,
                    and_(MissionTaskRow.created_at == cursor.created_at,
                         MissionTaskRow.id < cursor.id)))
            statement = statement.order_by(MissionTaskRow.created_at.desc(), MissionTaskRow.id.desc())
            if attention:
                # Only these rows can need attention. Verify dependency evidence with the
                # same checks as task detail, and advance past only rows already checked.
                statement = statement.where(or_(
                    MissionTaskRow.state.in_(ATTENTION_STATES),
                    MissionTaskRow.mission_id.is_not(None),
                    and_(MissionTaskRow.state.in_({"pending", "human_in_progress"}),
                         MissionTaskRow.id.in_(select(ManualTaskDependencyRow.task_id).where(
                             ManualTaskDependencyRow.workspace_id == workspace_id))),
                ))
                rows = list(session.scalars(statement.limit(SCAN_SIZE + 1)))
                checked = rows[:SCAN_SIZE]
                counts = inbox_waits(session, workspace_id, checked)
                assignments = assignment_issues(session, workspace_id, checked)
                qa = qa_summaries(session, workspace_id, checked)
                plans = approved_plans(session, workspace_id, checked)
                readiness_by_task = {row.id: work_readiness(
                    row, plans, assignments.get(row.id), counts.get(row.id, 0), MAX_ATTEMPTS
                ) for row in checked}
                all_cues = {row.id: attention_cue(
                    row, readiness_by_task[row.id], counts.get(row.id, 0),
                    assignments.get(row.id), qa.get(row.id)
                ) for row in checked}
                page, cues, next_cursor = [], {}, None
                for index, row in enumerate(checked):
                    cue = all_cues[row.id]
                    if cue:
                        page.append(row)
                        cues[row.id] = cue
                    if len(page) == limit or index + 1 == SCAN_SIZE:
                        next_cursor = row.id if index + 1 < len(rows) else None
                        break
            else:
                scan_limit = SCAN_SIZE if include_summary else limit
                rows = list(session.scalars(statement.limit(scan_limit + 1)))
                checked = rows[:scan_limit]
                page = checked[:limit]
                counts = inbox_waits(session, workspace_id, checked)
                assignments = assignment_issues(session, workspace_id, checked)
                qa = qa_summaries(session, workspace_id, checked)
                next_cursor = page[-1].id if len(rows) > limit else None
                plans = approved_plans(session, workspace_id, checked)
                readiness_by_task = {row.id: work_readiness(
                    row, plans, assignments.get(row.id), counts.get(row.id, 0), MAX_ATTEMPTS
                ) for row in checked}
            summary = None
            if include_summary:
                matched = [row for row in checked if not attention or all_cues[row.id]]
                summary = summarize_work(
                    session, workspace_id, matched, readiness_by_task, counts, assignments, qa,
                    actor_principal_id=actor, scanned_count=len(checked), complete=len(rows) <= SCAN_SIZE,
                    scan_limit=SCAN_SIZE, observed_at=observed_at,
                    filters={"kind": kind, "owner": owner, "attention": attention,
                             "project_id": str(project_id) if project_id else None,
                             "tag": tag, "q": q.strip() if q and q.strip() else None},
                )
            projects = inbox_projects(session, workspace_id, page)
            labels = tags_by_task(session, workspace_id, [row.id for row in page])
            if attention and cues:
                receipts = {task_id: cue for task_id, cue in session.execute(select(
                    TaskAttentionReadRow.task_id, TaskAttentionReadRow.cue).where(
                    TaskAttentionReadRow.workspace_id == workspace_id, TaskAttentionReadRow.principal_id == actor,
                    TaskAttentionReadRow.task_id.in_(cues)))}
            else:
                receipts = {}
            return {"items": [{
                "id": row.id, "kind": "mission" if row.mission_id else "standalone",
                "mission_id": row.mission_id, "title": row.title,
                "expected_result": row.expected_result, "state": row.state,
                "unfinished_prerequisites": counts.get(row.id, 0),
                "work_readiness": readiness_by_task[row.id],
                "tags": labels.get(row.id, []), "owner_issue": assignments.get(row.id), "functional_qa": qa.get(row.id),
                "projects": projects[row.id],
                "owner_agent_id": row.owner_agent_id,
                "owner_type": "human" if row.owner_principal_id else
                              "agent" if row.owner_agent_id else "unassigned",
                "owner_is_current_user": bool(row.owner_principal_id == actor),
                "priority": row.priority or "normal",
                "due_on": row.due_on.isoformat() if row.due_on else None,
                "created_at": row.created_at,
                **({"attention": {"cue": cues[row.id], "read": receipts.get(row.id) == cues[row.id]}} if attention else {}),
            } for row in page],
                "next_cursor": next_cursor,
                **({"summary": summary} if include_summary else {})}
