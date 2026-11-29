"""Queue a new plan from exact, human-supplied clarification revisions."""
import hashlib
import json
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import MissionPlanningJobRow, MissionRow
from agentic_company.conversations import principal
from agentic_company.mission_plan_model import (
    PlanModelConfirmation, PlanModelQuote, latest_plan_outcome, plan_prompt, queue_model_turn, quote_plan,
)
from agentic_company.missions_api import MAX_PLAN_ATTEMPTS, MissionRead, mission_view
from agentic_company.plan_revisions import PlanRevisionRow
from agentic_company.ux_models import PlanClarificationRow


class PlanRevisionRequest(BaseModel):
    request_id: UUID
    source_plan_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    clarifications_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    model: PlanModelQuote | None = None

    @model_validator(mode="after")
    def confirmed_revision(self):
        if (self.model is None) != (self.clarifications_sha256 is None):
            raise ValueError("Confirm the model estimate and clarification snapshot together")
        return self


class PlanRevisionQuote(PlanModelQuote):
    source_plan_sha256: str
    clarifications_sha256: str
    answer_versions: list[int]


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _request_sha(mission_id: str, source_sha: str, answers_json: str, model: PlanModelQuote | None) -> str:
    intent = [mission_id, source_sha, answers_json]
    if model is not None:
        intent.append(model.model_dump(mode="json"))
    return _digest(json.dumps(intent, separators=(",", ":")))


def _current_answers(session, mission: MissionRow) -> str:
    plan = json.loads(mission.proposal_json)
    questions = plan.get("open_questions", [])
    if not questions:
        raise HTTPException(409, "Plan has no questions to clarify")
    source_sha = _digest(mission.proposal_json)
    notes = session.scalars(select(PlanClarificationRow).where(
        PlanClarificationRow.workspace_id == mission.workspace_id,
        PlanClarificationRow.mission_id == mission.id,
        PlanClarificationRow.plan_sha256 == source_sha)
        .order_by(PlanClarificationRow.question_index, PlanClarificationRow.version)).all()
    latest = {note.question_index: note for note in notes}
    if set(latest) != set(range(len(questions))):
        raise HTTPException(409, "Answer every plan question before requesting a revision")
    return json.dumps([{"index": index, "question": question,
                        "answer": latest[index].answer, "answer_version": latest[index].version}
                       for index, question in enumerate(questions)], ensure_ascii=False,
                      sort_keys=True, separators=(",", ":"))


def _check_revision(session, mission: MissionRow, *, legacy: bool = False):
    if mission.state not in {"proposed", "revision_failed", "interrupted"}:
        raise HTTPException(409, "Plan cannot be revised in its current state")
    if mission.attempts >= MAX_PLAN_ATTEMPTS:
        raise HTTPException(409, "Planning attempt budget exhausted")
    outcome = latest_plan_outcome(session, mission)
    if outcome in {"pending", "unknown", "invalid"}:
        raise HTTPException(409, "Previous plan model outcome requires reconciliation")
    if legacy and outcome:
        raise HTTPException(409, "Refresh and confirm a model estimate for this revision")


def register_plan_revision_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/missions/{mission_id}/plan/revisions"

    def get_mission(session, workspace_id, mission_id, *, lock=False):
        query = select(MissionRow).where(MissionRow.id == mission_id, MissionRow.workspace_id == workspace_id)
        mission = session.scalar(query.with_for_update() if lock else query)
        if not mission:
            raise HTTPException(404, "Mission not found")
        return mission

    @app.get(base)
    def revisions(workspace_id: str, mission_id: str):
        with factory() as session:
            get_mission(session, workspace_id, mission_id)
            rows = session.scalars(select(PlanRevisionRow).where(
                PlanRevisionRow.workspace_id == workspace_id,
                PlanRevisionRow.mission_id == mission_id).order_by(PlanRevisionRow.number)).all()
            return {"items": [{"number": row.number, "state": row.state,
                "source_plan_sha256": row.source_sha256,
                "result_plan_sha256": row.result_sha256,
                "source": json.loads(row.source_json),
                "answers": json.loads(row.answers_json),
                "result": json.loads(row.result_json) if row.result_json else None}
                for row in rows]}

    @app.get(base + "/readiness", response_model=PlanRevisionQuote)
    def revision_readiness(workspace_id: str, mission_id: str, agent_id: UUID, request: Request):
        with factory() as session:
            mission = get_mission(session, workspace_id, mission_id)
            _check_revision(session, mission)
            if not mission.proposal_json:
                raise HTTPException(409, "A current plan is required")
            answers_json = _current_answers(session, mission)
            prompt = plan_prompt(mission.objective, prior_plan_json=mission.proposal_json, answers_json=answers_json)
            quote, _ = quote_plan(session, mission, principal(request), agent_id, prompt=prompt)
            return PlanRevisionQuote(**quote.model_dump(), source_plan_sha256=_digest(mission.proposal_json),
                                     clarifications_sha256=_digest(answers_json),
                                     answer_versions=[answer["answer_version"] for answer in json.loads(answers_json)])

    @app.post(base, status_code=202, response_model=MissionRead)
    def queue_revision(workspace_id: str, mission_id: str, request: Request, payload: PlanRevisionRequest):
        actor = principal(request)
        with factory() as session:
            mission = get_mission(session, workspace_id, mission_id, lock=True)
            existing = session.scalar(select(PlanRevisionRow).where(
                PlanRevisionRow.workspace_id == workspace_id,
                PlanRevisionRow.request_key == str(payload.request_id)))
            if existing:
                if (existing.mission_id != mission_id or existing.source_sha256 != payload.source_plan_sha256 or
                        existing.requested_by_principal_id != actor or
                        existing.request_sha256 != _request_sha(mission_id, existing.source_sha256,
                                                               existing.answers_json, payload.model) or
                        (payload.model and payload.clarifications_sha256 != _digest(existing.answers_json))):
                    raise HTTPException(409, "Revision request conflicts")
                return mission_view(session, mission)
            if not mission.proposal_json:
                raise HTTPException(409, "A current plan is required")
            source_sha = _digest(mission.proposal_json)
            if source_sha != payload.source_plan_sha256:
                raise HTTPException(409, "Plan changed; refresh")
            _check_revision(session, mission, legacy=payload.model is None)
            answers_json = _current_answers(session, mission)
            if payload.model and payload.clarifications_sha256 != _digest(answers_json):
                raise HTTPException(409, "Saved clarifications changed; refresh the model estimate")
            latest = session.scalar(select(PlanRevisionRow).where(
                PlanRevisionRow.workspace_id == workspace_id,
                PlanRevisionRow.mission_id == mission_id)
                .order_by(PlanRevisionRow.number.desc()).limit(1))
            if latest and latest.state not in {"completed", "failed", "interrupted"}:
                raise HTTPException(409, "Previous revision is still running")
            row = PlanRevisionRow(id=str(uuid4()), workspace_id=workspace_id,
                mission_id=mission_id, number=(latest.number + 1 if latest else 2),
                request_key=str(payload.request_id), request_sha256=_request_sha(mission_id, source_sha, answers_json, payload.model),
                requested_by_principal_id=actor,
                source_sha256=source_sha, source_json=mission.proposal_json,
                answers_json=answers_json, state="queued")
            job = session.get(MissionPlanningJobRow, mission_id)
            if not job or job.workspace_id != workspace_id or job.state == "running":
                raise HTTPException(409, "Planning job is unavailable")
            try:
                changed = session.execute(update(MissionRow).where(
                    MissionRow.workspace_id == workspace_id, MissionRow.id == mission_id,
                    MissionRow.state == mission.state, MissionRow.proposal_json == mission.proposal_json,
                    MissionRow.attempts == mission.attempts,
                ).values(state="queued", error_code=None))
                if changed.rowcount != 1:
                    raise HTTPException(409, "Plan changed; refresh before requesting a revision")
                session.add(row)
                job.state, job.claim_token, job.lease_until = "queued", None, None
                if payload.model:
                    prompt = plan_prompt(mission.objective, prior_plan_json=row.source_json, answers_json=row.answers_json)
                    confirmation = PlanModelConfirmation(**payload.model.model_dump(), request_key=payload.request_id)
                    session.flush()
                    queue_model_turn(session, mission, actor, request.app.state.security.settings,
                                     confirmation, revision_prompt=prompt)
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent revision; refresh") from None
            return mission_view(session, mission)
