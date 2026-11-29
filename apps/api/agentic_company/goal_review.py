"""Independent review and current evidence for reported Goal measurements."""

from dataclasses import dataclass
from decimal import Decimal
import hashlib
import json
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import GoalObservationReviewRow, GoalObservationRow, GoalRow, KnowledgeSourceRow
from agentic_company.knowledge_citations import CitationClaim, verify_citation
from agentic_company.security_models import WorkspaceMemberRow

POLICY = "goal_review_policy_v1"
GOAL_ROUTE = "/api/workspaces/{workspace_id}/goals/{goal_id}"
REVIEW_ROUTE = GOAL_ROUTE + "/observations/{observation_id}/reviews"


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    expected_review_version: int = Field(ge=0)
    verdict: Literal["accepted", "rejected"]
    reason: str = Field(min_length=20, max_length=1000)
    citation: CitationClaim | None = None

    _valid_reason = field_validator("reason")(valid_text)

    @model_validator(mode="after")
    def evidence_matches_verdict(self):
        if (self.verdict == "accepted") != (self.citation is not None):
            raise ValueError("An accepted review requires a current shared citation")
        return self


@dataclass(frozen=True)
class ObservationScope:
    workspace_id: str
    goal_id: str
    observation_id: str

    def reviews(self):
        return select(GoalObservationReviewRow).where(
            GoalObservationReviewRow.workspace_id == self.workspace_id,
            GoalObservationReviewRow.goal_id == self.goal_id,
            GoalObservationReviewRow.observation_id == self.observation_id,
        )


def _goal(session: Session, workspace_id: str, goal_id: UUID, *, lock: bool = False) -> GoalRow:
    filters = (GoalRow.workspace_id == workspace_id, GoalRow.id == str(goal_id))
    if lock and session.get_bind().dialect.name == "sqlite":
        session.execute(update(GoalRow).where(*filters).values(version=GoalRow.version))
    query = select(GoalRow).where(*filters)
    row = session.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Goal not found")
    return row


def _observation(session: Session, scope: ObservationScope) -> GoalObservationRow:
    row = session.scalar(select(GoalObservationRow).where(
        GoalObservationRow.workspace_id == scope.workspace_id,
        GoalObservationRow.goal_id == scope.goal_id,
        GoalObservationRow.id == scope.observation_id,
    ))
    if row is None:
        raise HTTPException(404, "Observation not found")
    return row


def _event_view(session: Session, row: GoalObservationReviewRow, caller: str) -> dict:
    evidence = None
    state = row.verdict
    if state == "accepted":
        try:
            claim = CitationClaim.model_validate_json(row.evidence_json or "")
            evidence = verify_citation(session, row.workspace_id, None, claim)
        except (HTTPException, ValueError):
            state = "evidence_stale"
    return {"review_version": row.review_version, "verdict": row.verdict, "state": state,
            "reason": row.reason, "policy_version": row.policy_version, "citation": evidence,
            "reviewer_is_current_user": row.reviewer_id == caller, "created_at": row.created_at}


def _latest_review(session: Session, scope: ObservationScope) -> GoalObservationReviewRow | None:
    return session.scalar(scope.reviews().order_by(GoalObservationReviewRow.review_version.desc()).limit(1))


def register_goal_review_routes(app: FastAPI, factory: sessionmaker) -> None:
    @app.get(GOAL_ROUTE + "/progress")
    def read_progress(workspace_id: str, goal_id: UUID, request: Request):
        with factory() as session:
            goal = _goal(session, workspace_id, goal_id)
            latest = session.scalar(select(GoalObservationRow).where(
                GoalObservationRow.workspace_id == workspace_id, GoalObservationRow.goal_id == goal.id,
            ).order_by(GoalObservationRow.created_at.desc(), GoalObservationRow.id.desc()).limit(1))
            if latest is None:
                return {"observation_id": None, "review_state": "no_observation", "review": None,
                        "progress_percent": None}
            scope = ObservationScope(workspace_id, goal.id, latest.id)
            event = _latest_review(session, scope)
            review = _event_view(session, event, principal(request)) if event else None
            progress = None
            if review and review["state"] == "accepted":
                ratio = (latest.measured_value - goal.baseline_value) / (goal.target_value - goal.baseline_value)
                bounded = min(Decimal(100), max(Decimal(0), ratio * 100))
                progress = format(bounded.quantize(Decimal("0.01")), "f")
            return {"observation_id": latest.id, "review_state": review["state"] if review else "awaiting_review",
                    "review": review, "progress_percent": progress}

    @app.get(REVIEW_ROUTE)
    def review_history(workspace_id: str, goal_id: UUID, observation_id: UUID, request: Request,
                       before: int | None = Query(default=None, ge=1), limit: int = Query(default=20, ge=1, le=50)):
        scope = ObservationScope(workspace_id, str(goal_id), str(observation_id))
        with factory() as session:
            _observation(session, scope)
            query = scope.reviews()
            if before is not None:
                query = query.where(GoalObservationReviewRow.review_version < before)
            rows = session.scalars(query.order_by(GoalObservationReviewRow.review_version.desc()).limit(limit + 1)).all()
            return {"items": [_event_view(session, row, principal(request)) for row in rows[:limit]],
                    "next_cursor": rows[limit - 1].review_version if len(rows) > limit else None}

    @app.post(REVIEW_ROUTE, status_code=201)
    def record_review(workspace_id: str, goal_id: UUID, observation_id: UUID, payload: ReviewRequest, request: Request):
        caller = principal(request)
        scope = ObservationScope(workspace_id, str(goal_id), str(observation_id))
        digest = hashlib.sha256(json.dumps([caller, POLICY, payload.model_dump(mode="json")],
            sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()
        with factory.begin() as session:
            goal = _goal(session, workspace_id, goal_id, lock=True)
            observation = _observation(session, scope)
            if request.app.state.security.enabled:
                role = session.scalar(select(WorkspaceMemberRow.role).where(
                    WorkspaceMemberRow.workspace_id == workspace_id,
                    WorkspaceMemberRow.principal_id == caller,
                ).with_for_update(read=True))
                if role not in {"reviewer", "admin"}:
                    raise HTTPException(403, "A Workspace reviewer or administrator is required")
            if caller == observation.recorded_by:
                raise HTTPException(403, "A reporter cannot review their own observation")
            request_key = str(payload.request_id)
            previous = session.scalar(scope.reviews().where(GoalObservationReviewRow.request_key == request_key))
            if previous is not None:
                if previous.request_digest != digest:
                    raise HTTPException(409, "Review request ID was used with different content")
                return _event_view(session, previous, caller)
            if goal.status != "active":
                raise HTTPException(409, "Archived Goal cannot receive reviews")
            latest = _latest_review(session, scope)
            version = latest.review_version if latest is not None else 0
            if version != payload.expected_review_version:
                raise HTTPException(409, "Review changed; refresh before recording a decision")
            if payload.citation is not None:
                source = session.scalar(select(KnowledgeSourceRow).where(
                    KnowledgeSourceRow.workspace_id == workspace_id, KnowledgeSourceRow.id == str(payload.citation.source_id),
                    KnowledgeSourceRow.visibility == "workspace").with_for_update(read=True))
                if source is None:
                    raise HTTPException(404, "Shared Knowledge source not found")
                verify_citation(session, workspace_id, None, payload.citation)
            row = GoalObservationReviewRow(workspace_id=workspace_id, goal_id=goal.id, observation_id=observation.id,
                review_version=version + 1, reviewer_id=caller, request_key=request_key, request_digest=digest,
                verdict=payload.verdict, reason=payload.reason, policy_version=POLICY,
                evidence_json=payload.citation.model_dump_json() if payload.citation else None)
            session.add(row)
            session.flush()
            return _event_view(session, row, caller)
