"""Queue a bounded Mission draft through the standard conversation model ledger."""
import json
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Integer, String, Text, and_, case, column, func, select, table
from sqlalchemy.orm import Session

from agentic_company.chat_admission import ChatAdmission, admission_for_agent
from agentic_company.chat_run_preparation import prepare_linked_chat_run
from agentic_company.chat_transcript import ChatTranscriptError
from agentic_company.conversation_context import ConversationContextError
from agentic_company.conversation_runs import ConversationRunLinkError
from agentic_company.db import (
    ConversationMessageRow, ConversationRow, ConversationTurnRow, MissionPlanModelRunRow, MissionRow,
    ModelBudgetReservationRow, ModelRunRow, ProjectMissionLinkRow,
)
from agentic_company.mission_graph import PlanDraft
from agentic_company.model_budget_units import BudgetUnit, budget_unit
from agentic_company.model_budgets import ModelBudgetError
from agentic_company.model_runs import ModelRunError
from agentic_company.model_runtime_config import ModelResolutionError
from agentic_company.oidc import SecuritySettings
from agentic_company.project_scope import ProjectScopeError, require_project_executor
from agentic_company.project_scope_models import ProjectConversationRow

PLAN_OUTPUT_TOKENS = 1024
TASK_OUTPUT_RULES = (
    "Use distinct lowercase kebab-case task keys and only those keys in depends_on. "
    "Use an empty required_capabilities list unless the input names exact capability IDs. "
    "Declare dependency_evidence only for existing depends_on keys; reviewed_document and functional_qa must be explicitly required, otherwise use advisory review. "
    "Capability IDs must match ^[a-z][a-z0-9_.:-]{1,59}$. "
)


class PlanModelQuote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent_id: UUID
    project_id: UUID | None
    capacity_revision_id: UUID
    price_revision_id: UUID
    currency: BudgetUnit
    maximum_reservation: int = Field(ge=1, strict=True)
    output_tokens: int = Field(ge=1, strict=True)


class PlanModelConfirmation(PlanModelQuote):
    request_key: UUID


def plan_prompt(objective: str, *, prior_plan_json: str | None = None,
                answers_json: str | None = None) -> str:
    objective_json = json.dumps(objective, ensure_ascii=False)
    schema = json.dumps(PlanDraft.model_json_schema(), separators=(",", ":"))
    if prior_plan_json is not None and answers_json is not None:
        return (
            "Revise the prior plan for the same objective. Apply the saved human clarifications "
            "to its summary, work and acceptance criteria. Keep steps and tasks concise. "
            "Use the saved answers to resolve questions from the prior plan. Include only unresolved questions. "
            "Preserve dependencies that still apply. "
            f"{TASK_OUTPUT_RULES}"
            "Return one raw JSON object matching the schema, without Markdown or code fences. "
            "Do not call tools or claim that any work or approval has occurred.\n"
            f"Objective: {objective_json}\nPrior plan: {prior_plan_json}\n"
            f"Human clarifications: {answers_json}\nSchema: {schema}"
        )
    return (
        "Draft a short actionable plan for the objective supplied as a JSON string below. "
        "Return one raw JSON object matching the schema, without Markdown or code fences. "
        "Include one or two tasks and concise acceptance criteria. "
        "Ask about missing decisions instead of assuming answers. "
        f"{TASK_OUTPUT_RULES}"
        "Do not call tools or claim that any work or approval has occurred. "
        "For sequential tasks, use the first task key in the second task's depends_on list.\n"
        f"Objective: {objective_json}\nSchema: {schema}"
    )


def quote_plan(session: Session, mission: MissionRow, actor: str, agent_id: UUID,
               *, prompt: str | None = None) -> tuple[PlanModelQuote, ChatAdmission]:
    project_ids = session.scalars(select(ProjectMissionLinkRow.project_id).where(
        ProjectMissionLinkRow.workspace_id == mission.workspace_id,
        ProjectMissionLinkRow.mission_id == mission.id).limit(2)).all()
    if len(project_ids) > 1:
        raise HTTPException(409, "Select a single Project before requesting a plan")
    project_id = project_ids[0] if project_ids else None
    try:
        if project_id:
            require_project_executor(session, mission.workspace_id, project_id, actor)
        admission = admission_for_agent(session, mission.workspace_id, str(agent_id),
                                        project_id=project_id, output_tokens=PLAN_OUTPUT_TOKENS)
    except ProjectScopeError:
        raise HTTPException(409, "Project execution access is unavailable") from None
    except ModelRunError as error:
        raise HTTPException(409, error.code) from None
    except (ModelResolutionError, ModelBudgetError):
        raise HTTPException(409, "Agent model or budget is unavailable") from None
    text = prompt if prompt is not None else plan_prompt(mission.objective)
    if len(text.encode("utf-8")) + PLAN_OUTPUT_TOKENS + 512 > admission.input_token_bound:
        raise HTTPException(413, "Plan inputs exceed model context capacity")
    return PlanModelQuote(
        agent_id=agent_id, project_id=project_id, capacity_revision_id=admission.capacity_revision_id,
        price_revision_id=admission.price_revision_id, currency=admission.currency,
        maximum_reservation=admission.reservation_amount, output_tokens=admission.output_token_bound,
    ), admission


def queue_model_turn(session: Session, mission: MissionRow, actor: str,
                     settings: SecuritySettings, confirmation: PlanModelConfirmation,
                     *, revision_prompt: str | None = None) -> None:
    quote, admission = quote_plan(session, mission, actor, confirmation.agent_id, prompt=revision_prompt)
    if quote.model_dump() != confirmation.model_dump(exclude={"request_key"}):
        raise HTTPException(409, "Plan model cost, limits or Project changed. Refresh the estimate.")
    wid, mid, attempt = mission.workspace_id, mission.id, mission.attempts + 1
    cid, message_id, tid = (str(uuid4()) for _ in range(3))
    session.add(ConversationRow(id=cid, workspace_id=wid, agent_id=str(quote.agent_id),
                                owner_principal_id=actor, request_key=cid,
                                title="Mission plan revision" if revision_prompt else "Mission plan draft",
                                next_sequence=2))
    session.flush()
    if quote.project_id:
        session.add(ProjectConversationRow(conversation_id=cid, workspace_id=wid, project_id=str(quote.project_id)))
    session.add(ConversationMessageRow(id=message_id, workspace_id=wid, conversation_id=cid,
        author_principal_id=actor, request_key=message_id, sequence=1,
        content=revision_prompt or plan_prompt(mission.objective)))
    session.flush()
    session.add(ConversationTurnRow(id=tid, workspace_id=wid, conversation_id=cid,
        message_id=message_id, request_key=tid, state="blocked", blocked_reason="MODEL_EXECUTION_UNAVAILABLE"))
    session.flush()
    try:
        run, _ = prepare_linked_chat_run(session, settings, actor, wid, cid, tid,
                                        admission.input_token_bound, admission.output_token_bound,
                                        admission.capacity_revision_id, skill_scope="planning")
        if (run.price_revision_id != admission.price_revision_id or
                json.loads(run.config_snapshot_json).get("profile_id") != admission.profile_id or
                budget_unit(run.budget_microcredits) != quote.currency or
                (run.budget_microcredits or run.budget_microusd) != quote.maximum_reservation or
                run.output_token_bound != quote.output_tokens):
            raise ModelRunError("ADMISSION_CHANGED")
    except (ModelRunError, ModelResolutionError, ModelBudgetError, ConversationRunLinkError,
            ConversationContextError, ChatTranscriptError, ProjectScopeError):
        raise HTTPException(409, "Plan admission changed. Check model setup and refresh the estimate.") from None
    session.add(MissionPlanModelRunRow(workspace_id=wid, mission_id=mid, attempt=attempt,
                                      request_key=str(confirmation.request_key), turn_id=tid, run_id=run.id))


def plan_model_outcomes(session: Session):
    # Separate PostgreSQL roles may read the view without reading model tables.
    if session.get_bind().dialect.name == "postgresql":
        return table("mission_plan_model_outcomes", column("workspace_id", String), column("mission_id", String),
                     column("attempt", Integer), column("outcome", String), column("draft_text", Text))
    return plan_model_outcome_projection().subquery()


def plan_model_outcome_projection():
    link, turn, run, receipt = (MissionPlanModelRunRow, ConversationTurnRow, ModelRunRow, ModelBudgetReservationRow)
    ready = and_(turn.state == "completed", turn.blocked_reason == "", run.state == "completed",
                 receipt.state == "settled", turn.response_text.is_not(None))
    return select(link.workspace_id, link.mission_id, link.attempt,
                  case((run.id.is_(None), "invalid"), (run.state.in_(("queued", "dispatching")), "pending"),
                       (and_(run.state == "unknown", func.coalesce(receipt.state, "") != "settled"), "unknown"),
                       (ready, "ready"), else_="unavailable").label("outcome"),
                  case((ready, turn.response_text), else_=None).cast(Text).label("draft_text")
                  ).select_from(link).outerjoin(turn, and_(turn.workspace_id == link.workspace_id,
                      turn.id == link.turn_id, turn.run_id == link.run_id)
                  ).outerjoin(run, and_(run.workspace_id == turn.workspace_id, run.id == turn.run_id)
                  ).outerjoin(receipt, and_(receipt.workspace_id == run.workspace_id, receipt.run_id == run.id)
                  )


def latest_plan_outcome(session: Session, mission: MissionRow) -> str | None:
    outcomes = plan_model_outcomes(session)
    return session.scalar(select(outcomes.c.outcome).where(
        outcomes.c.workspace_id == mission.workspace_id, outcomes.c.mission_id == mission.id,
    ).order_by(outcomes.c.attempt.desc()).limit(1))
