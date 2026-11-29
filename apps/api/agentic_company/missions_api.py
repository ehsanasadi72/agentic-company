"""Canonical mission intent and safe, idempotent queueing of planning jobs.

A request to draft a plan never invokes the LLM or modifies a repository.
Model execution and plan validation are handled by workers.
"""

import json
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import and_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import (AssistantActionReceiptRow, ConversationRow, ConversationTurnRow, GoalMissionLinkRow, MissionPlanningJobRow,
    MissionPlanModelRunRow, MissionRow, WorkspaceRow)
from agentic_company.mission_delivery import digest
from agentic_company.mission_graph import PlanDraft
from agentic_company.mission_plan_model import (
    PlanModelConfirmation, PlanModelQuote,
    latest_plan_outcome, queue_model_turn, quote_plan,
)

MAX_PLAN_ATTEMPTS = 3


class MissionCreate(BaseModel):
    objective: str = Field(min_length=10, max_length=5000)

    @field_validator("objective")
    @classmethod
    def trimmed_objective(cls, value: str) -> str:
        normalized = valid_text(value).strip()
        if len(normalized) < 10:
            raise ValueError("Mission objective must contain at least 10 characters")
        return normalized


class AssistantOrigin(BaseModel):
    conversation_id: str
    turn_id: str


class MissionRead(BaseModel):
    id: str
    workspace_id: str
    goal_id: str | None = None
    objective: str
    state: str
    proposal: PlanDraft | None
    plan_sha256: str | None
    error_code: str | None
    attempts: int
    assistant_repair: bool = False
    assistant_origin: AssistantOrigin | None = None

    @classmethod
    def from_row(cls, row: MissionRow, goal_id: str | None = None, assistant_repair: bool = False) -> "MissionRead":
        return cls(
            id=row.id, workspace_id=row.workspace_id, goal_id=goal_id, objective=row.objective,
            state=row.state,
            proposal=PlanDraft.model_validate(json.loads(row.proposal_json)) if row.proposal_json else None,
            plan_sha256=digest(row.proposal_json) if row.proposal_json else None,
            error_code=row.error_code, attempts=row.attempts, assistant_repair=assistant_repair,
        )


def mission_view(session: Session, mission: MissionRow) -> MissionRead:
    link = session.get(GoalMissionLinkRow, (mission.workspace_id, mission.id))
    associated = session.scalar(select(assistant_repair_exists()).where(MissionRow.id == mission.id))
    return MissionRead.from_row(mission, link.goal_id if link else None, bool(associated))


def assistant_repair_exists():
    return select(AssistantActionReceiptRow.target_id).where(
        AssistantActionReceiptRow.workspace_id == MissionRow.workspace_id,
        AssistantActionReceiptRow.target_id == MissionRow.id).correlate(MissionRow).exists()


def assistant_origins(session: Session, workspace_id: str, owner: str, mission_id: str | None = None):
    receipt, turn, conversation = AssistantActionReceiptRow, ConversationTurnRow, ConversationRow
    query = (select(receipt.target_id, turn.conversation_id, turn.id).select_from(receipt)
             .join(turn, and_(turn.workspace_id == receipt.workspace_id, turn.id == receipt.turn_id))
             .join(conversation, and_(conversation.workspace_id == turn.workspace_id, conversation.id == turn.conversation_id))
             .where(receipt.workspace_id == workspace_id, conversation.owner_principal_id == owner,
                    conversation.assistant_mode.is_(True)).order_by(turn.created_at, turn.id))
    if mission_id is not None:
        query = query.where(receipt.target_id == mission_id)
    origins = {}
    for target_id, conversation_id, turn_id in session.execute(query):
        origins.setdefault(target_id, AssistantOrigin(conversation_id=conversation_id, turn_id=turn_id))
    return origins


def register_mission_routes(app: FastAPI, factory: sessionmaker, database_url: str):
    """HTTP endpoints operate only on canonical business state and the durable queue."""

    def require_workspace(session: Session, workspace_id: str) -> WorkspaceRow:
        workspace = session.get(WorkspaceRow, workspace_id)
        if workspace is None:
            raise HTTPException(404, "Workspace not found")
        return workspace

    def require_mission(session: Session, workspace_id: str, mission_id: str, *, lock=False) -> MissionRow:
        query = select(MissionRow).where(MissionRow.id == mission_id, MissionRow.workspace_id == workspace_id)
        mission = session.scalar(query.with_for_update() if lock else query)
        if mission is None:
            raise HTTPException(404, "Mission not found")
        return mission

    @app.get("/api/workspaces/{workspace_id}/missions", response_model=list[MissionRead])
    def list_missions(workspace_id: str, request: Request):
        with factory() as session:
            require_workspace(session, workspace_id)
            rows = session.execute(
                select(MissionRow, GoalMissionLinkRow.goal_id, assistant_repair_exists())
                .outerjoin(GoalMissionLinkRow, and_(GoalMissionLinkRow.workspace_id == MissionRow.workspace_id,
                                                   GoalMissionLinkRow.mission_id == MissionRow.id))
                .where(MissionRow.workspace_id == workspace_id)
                .order_by(MissionRow.created_at.desc())
            ).all()
            origins = assistant_origins(session, workspace_id, principal(request))
            results = []
            for row, goal_id, assistant_repair in rows:
                result = MissionRead.from_row(row, goal_id, assistant_repair)
                result.assistant_origin = origins.get(row.id)
                results.append(result)
            return results

    @app.post("/api/workspaces/{workspace_id}/missions", response_model=MissionRead, status_code=201)
    def create_mission(workspace_id: str, payload: MissionCreate):
        with factory() as session:
            require_workspace(session, workspace_id)
            row = MissionRow(workspace_id=workspace_id, objective=payload.objective, state="draft", attempts=0)
            session.add(row)
            session.commit()
            session.refresh(row)
            return MissionRead.from_row(row)

    @app.get("/api/workspaces/{workspace_id}/missions/{mission_id}", response_model=MissionRead)
    def get_mission(workspace_id: str, mission_id: str, request: Request):
        with factory() as session:
            result = mission_view(session, require_mission(session, workspace_id, mission_id))
            if result.assistant_repair:
                result.assistant_origin = assistant_origins(session, workspace_id, principal(request), mission_id).get(mission_id)
            return result

    plan_path = "/api/workspaces/{workspace_id}/missions/{mission_id}/plan"

    @app.get(plan_path + "/readiness", response_model=PlanModelQuote)
    def plan_readiness(workspace_id: str, mission_id: str, agent_id: UUID, request: Request):
        with factory() as session:
            mission = require_mission(session, workspace_id, mission_id)
            require_new_attempt(session, mission)
            quote, _ = quote_plan(session, mission, principal(request), agent_id)
            return quote

    def require_new_attempt(session: Session, mission: MissionRow, *, legacy: bool = False):
        if mission.proposal_json or mission.state not in {"draft", "failed", "blocked", "interrupted"}:
            raise HTTPException(409, "Mission cannot be queued for planning")
        if mission.attempts >= MAX_PLAN_ATTEMPTS:
            raise HTTPException(409, "Planning attempt budget exhausted")
        outcome = latest_plan_outcome(session, mission)
        if outcome in {"pending", "unknown", "invalid"}:
            raise HTTPException(409, "Previous plan model outcome requires reconciliation")
        if outcome and legacy:
            raise HTTPException(409, "Refresh and confirm a new plan model estimate")

    def queued_request(session: Session, mission: MissionRow, confirmation: PlanModelConfirmation) -> bool:
        return session.scalar(select(MissionPlanModelRunRow.attempt).where(
            MissionPlanModelRunRow.workspace_id == mission.workspace_id,
            MissionPlanModelRunRow.mission_id == mission.id,
            MissionPlanModelRunRow.request_key == str(confirmation.request_key),
        )) is not None

    @app.post(plan_path, response_model=MissionRead, status_code=202)
    def queue_plan(workspace_id: str, mission_id: str, request: Request,
                   confirmation: PlanModelConfirmation | None = None):
        # A mission can only be requeued by an explicit user action. In-flight
        # requests and already-proposed plans remain logically idempotent.
        with factory() as session:
            require_workspace(session, workspace_id)
            mission = require_mission(session, workspace_id, mission_id, lock=confirmation is not None)
            if confirmation and queued_request(session, mission, confirmation):
                return mission_view(session, mission)
            if mission.state in {"queued", "planning", "proposed"}:
                if confirmation:
                    raise HTTPException(409, "This Mission already has a planning attempt")
                return mission_view(session, mission)
            require_new_attempt(session, mission, legacy=confirmation is None)

            # CAS protects the business state against concurrent HTTP requests.
            changed = session.execute(
                update(MissionRow)
                .where(MissionRow.id == mission_id, MissionRow.workspace_id == workspace_id,
                       MissionRow.state.in_(["draft", "failed", "blocked", "interrupted"]),
                       MissionRow.attempts == mission.attempts,
                       MissionRow.attempts < MAX_PLAN_ATTEMPTS)
                .values(state="queued", error_code=None)
            )
            if changed.rowcount != 1:
                session.rollback()
                mission = require_mission(session, workspace_id, mission_id)
                if confirmation and not queued_request(session, mission, confirmation):
                    raise HTTPException(409, "Mission planning state changed. Refresh the Mission.")
                return mission_view(session, mission)

            job = session.get(MissionPlanningJobRow, mission_id)
            if job is None:
                job = MissionPlanningJobRow(mission_id=mission_id, workspace_id=workspace_id, state="queued")
                session.add(job)
            else:
                if job.workspace_id != workspace_id or job.state == "running":
                    session.rollback()
                    raise HTTPException(409, "Mission job is already running")
                job.state = "queued"
                job.claim_token = None
                job.lease_until = None
            try:
                if confirmation:
                    session.flush()
                    queue_model_turn(session, mission, principal(request), request.app.state.security.settings, confirmation)
                session.commit()
            except IntegrityError:
                # A concurrent request won the unique-mission job insert.
                session.rollback()
                mission = require_mission(session, workspace_id, mission_id)
                if confirmation and not queued_request(session, mission, confirmation):
                    raise HTTPException(409, "Mission planning state changed. Refresh the Mission.") from None
                return mission_view(session, mission)
            return mission_view(session, require_mission(session, workspace_id, mission_id))
