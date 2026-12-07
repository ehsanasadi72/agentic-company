"""Settle provider-reported usage and persist linked private replies atomically."""
import json
from typing import Literal
from sqlalchemy import select
from sqlalchemy.orm import Session

from agentic_company.db import (ConversationTurnRow, ModelPriceRevisionRow,
                         ModelRunRow, NativeDecisionRow)
from agentic_company.native_decisions import (
    NativeDecision, persist_native_decision, repeated_input_request, same_native_decision,
)
from agentic_company.grounded_response import GroundedResponse, has_conflict_evidence
from agentic_company.model_budgets import lock_workspace_budget, settle_model_budget
from agentic_company.model_prices import MAX_TOKENS, estimate_revision_cost
from agentic_company.model_budget_units import budget_unit
from agentic_company.model_run_calls import CALL_PROTOCOL, MAX_MODEL_CALLS, call_rows, finish_model_call, run_call_limit
from agentic_company.model_runs import ModelRunError, _uuid, mark_model_pre_send_failure
from agentic_company.run_events import record_run_state


def record_partial_model_usage(session: Session, workspace_id: str, run_id: str,
                               input_tokens: int, output_tokens: int, *, sequence: int = 1) -> None:
    """Checkpoint each provider response before its tool read or continuation."""
    if (type(input_tokens) is not int or type(output_tokens) is not int or
            not 0 <= input_tokens <= MAX_TOKENS or not 0 <= output_tokens <= MAX_TOKENS):
        raise ModelRunError("RESULT_USAGE_STEPS_INVALID")
    run = session.scalar(select(ModelRunRow).where(ModelRunRow.id == _uuid(run_id),
        ModelRunRow.workspace_id == workspace_id).with_for_update())
    if not run or run.state != "dispatching" or run.tool_grant_id is None:
        raise ModelRunError("RESULT_NOT_ELIGIBLE")
    limit = run_call_limit(run)
    if (run.input_token_bound is None or run.output_token_bound is None or
            not 1 <= sequence < limit or input_tokens > run.input_token_bound // limit or
            output_tokens > run.output_token_bound // limit):
        raise ModelRunError("USAGE_EXCEEDS_BOUND")
    steps = json.loads(run.usage_steps_json) if run.usage_steps_json else []
    if len(steps) != sequence - 1:
        raise ModelRunError("RESULT_CONFLICT")
    if run.dispatch_protocol == CALL_PROTOCOL:
        finish_model_call(session, run, sequence, (input_tokens, output_tokens))
    run.usage_steps_json = json.dumps([*steps, [input_tokens, output_tokens]], separators=(",", ":"))
    session.flush()


def _serialized_usage_steps(input_tokens: int, output_tokens: int,
                            usage_steps: tuple[tuple[int, int], ...] | None) -> str | None:
    if usage_steps is None:
        return None
    if (not isinstance(usage_steps, tuple) or not 1 <= len(usage_steps) <= MAX_MODEL_CALLS or
            any(not isinstance(step, tuple) or len(step) != 2 or
                any(type(value) is not int or not 0 <= value <= MAX_TOKENS for value in step)
                for step in usage_steps) or
            sum(step[0] for step in usage_steps) != input_tokens or
            sum(step[1] for step in usage_steps) != output_tokens):
        raise ModelRunError("RESULT_USAGE_STEPS_INVALID")
    return json.dumps(usage_steps, separators=(",", ":"))


def settle_dispatched_model_usage(session: Session, run: ModelRunRow,
                                  input_tokens: int, output_tokens: int, *,
                                  usage_steps: tuple[tuple[int, int], ...] | None = None,
                                  completion_reason: str = "",
                                  terminal_state: str = "completed") -> None:
    """Settle a locked Run at its pinned price without relying on a business reply.

    The caller holds the Workspace budget and Run locks in that order. A
    rejected receipt leaves the reservation available for reconciliation.
    """
    if (type(input_tokens) is not int or type(output_tokens) is not int or
            not 0 <= input_tokens <= MAX_TOKENS or not 0 <= output_tokens <= MAX_TOKENS):
        raise ModelRunError("RESULT_INVALID")
    if (run.state != "dispatching" or not run.price_revision_id or
            terminal_state not in {"completed", "paused", "cancelled"}):
        raise ModelRunError("RESULT_NOT_ELIGIBLE")
    if run.tool_grant_id is not None and usage_steps is None:
        raise ModelRunError("RESULT_USAGE_STEPS_REQUIRED")
    steps_json = _serialized_usage_steps(input_tokens, output_tokens, usage_steps)
    if run.usage_steps_json is not None:
        count = len(json.loads(run.usage_steps_json))
        if (usage_steps is None or (len(usage_steps) <= count and not completion_reason) or
                run.usage_steps_json != json.dumps(usage_steps[:count], separators=(",", ":"))):
            raise ModelRunError("RESULT_USAGE_STEPS_INVALID")
    call_limit = run_call_limit(run)
    steps = usage_steps or ((input_tokens, output_tokens),)
    if run.dispatch_protocol == CALL_PROTOCOL:
        calls = call_rows(session, run)
        if (any(call.state == "started" for call in calls) or tuple(
                (call.input_tokens, call.output_tokens) for call in calls if call.state == "recorded") != steps):
            raise ModelRunError("CALL_USAGE_MISMATCH")
    if (run.input_token_bound is None or run.output_token_bound is None or len(steps) > call_limit or
            any(step_input > run.input_token_bound // call_limit or
                step_output > run.output_token_bound // call_limit for step_input, step_output in steps)):
        raise ModelRunError("USAGE_EXCEEDS_BOUND")
    price = session.get(ModelPriceRevisionRow, run.price_revision_id)
    if (not price or price.workspace_id != run.workspace_id or
            budget_unit(price.input_microcredits_per_million) != budget_unit(run.budget_microcredits)):
        raise ModelRunError("PRICE_UNAVAILABLE")
    actual = sum(estimate_revision_cost(price, step_input, step_output) for step_input, step_output in steps)
    reserved = run.budget_microcredits if run.budget_microcredits is not None else run.budget_microusd
    if actual > reserved:
        raise ModelRunError("USAGE_EXCEEDS_RESERVATION")
    settle_model_budget(session, run.workspace_id, run.id, actual)
    run.input_tokens_used = input_tokens
    run.output_tokens_used = output_tokens
    run.usage_steps_json = steps_json
    run.state = terminal_state
    run.version += 1
    record_run_state(session, run.workspace_id, run.id, run.version, terminal_state, completion_reason)


def finalize_conversation_run(session: Session, workspace_id: str, run_id: str,
                              turn_id: str, response_text: str | None, input_tokens: int,
                              output_tokens: int, *,
                              grounding: GroundedResponse | None = None,
                              decision: NativeDecision | None = None,
                              withheld: Literal["REFERENCE_INVALID", "TOOL_SOURCE_INVALID", "PROJECT_SCOPE_INVALID",
                                                "NATIVE_DECISION_INVALID", "NATIVE_DECISION_REPEAT_LIMIT", "TASK_NATIVE_CHANGED"] | None = None,
                              usage_steps: tuple[tuple[int, int], ...] | None = None,
                              received_call: int | None = None) -> ModelRunRow:
    """Settle a known provider result and its linked turn in one DB transaction.

    The caller must validate the provider response and its usage. Missing or
    ambiguous usage must retain the reservation and enter unknown reconciliation.
    Administrator-declared pricing is recorded as such, not a provider invoice.
    """
    if session.new or session.dirty or session.deleted:
        raise ModelRunError("FINALIZE_REQUIRES_CLEAN_SESSION")
    if (type(input_tokens) is not int or type(output_tokens) is not int or
            not 0 <= input_tokens <= MAX_TOKENS or not 0 <= output_tokens <= MAX_TOKENS):
        raise ModelRunError("RESULT_INVALID")
    if withheld is None:
        if type(response_text) is not str or not 1 <= len(response_text) <= 12000 or "\x00" in response_text:
            raise ModelRunError("RESULT_INVALID")
        try:
            response_text.encode("utf-8")
        except UnicodeError:
            raise ModelRunError("RESULT_INVALID") from None
    elif (withheld not in {"REFERENCE_INVALID", "TOOL_SOURCE_INVALID", "PROJECT_SCOPE_INVALID",
                                  "NATIVE_DECISION_INVALID", "NATIVE_DECISION_REPEAT_LIMIT", "TASK_NATIVE_CHANGED"} or response_text is not None or
          (withheld == "REFERENCE_INVALID" and grounding != GroundedResponse("", "unverified", "[]")) or
          (withheld in {"TOOL_SOURCE_INVALID", "PROJECT_SCOPE_INVALID", "NATIVE_DECISION_INVALID",
                        "NATIVE_DECISION_REPEAT_LIMIT", "TASK_NATIVE_CHANGED"} and grounding is not None)):
        raise ModelRunError("RESULT_INVALID")
    if decision is not None and (withheld is not None or grounding is not None or
                                 response_text != decision.display_text):
        raise ModelRunError("RESULT_INVALID")
    run_id, turn_id = _uuid(run_id), _uuid(turn_id)
    budget = lock_workspace_budget(session, workspace_id)
    run = session.scalar(select(ModelRunRow).where(ModelRunRow.id == run_id,
        ModelRunRow.workspace_id == workspace_id).with_for_update().execution_options(populate_existing=True))
    turn = session.scalar(select(ConversationTurnRow).where(ConversationTurnRow.id == turn_id,
        ConversationTurnRow.workspace_id == workspace_id, ConversationTurnRow.run_id == run_id)
        .with_for_update().execution_options(populate_existing=True))
    if not budget or not run or not turn:
        raise ModelRunError("RESULT_TARGET_NOT_FOUND")
    if (run.reference_claims_json is None) != (grounding is None):
        raise ModelRunError("RESULT_GROUNDING_MISMATCH")
    if decision is not None and run.reference_claims_json is not None:
        raise ModelRunError("RESULT_GROUNDING_MISMATCH")
    if withheld == "TOOL_SOURCE_INVALID" and (not run.tool_grant_id or not usage_steps or len(usage_steps) < 2):
        raise ModelRunError("RESULT_USAGE_STEPS_INVALID")
    if grounding is not None and (grounding.text != (response_text or "") or
            grounding.state not in {"cited", "conflicting_sources", "no_answer", "unverified"} or
            type(grounding.evidence_json) is not str):
        raise ModelRunError("RESULT_GROUNDING_INVALID")
    if grounding is not None:
        try:
            evidence = json.loads(grounding.evidence_json)
        except (TypeError, ValueError):
            raise ModelRunError("RESULT_GROUNDING_INVALID") from None
        if (not isinstance(evidence, list) or
                bool(evidence) != (grounding.state in {"cited", "conflicting_sources"}) or
                (grounding.state == "conflicting_sources" and not has_conflict_evidence(evidence))):
            raise ModelRunError("RESULT_GROUNDING_INVALID")
    if run.state == "completed" and turn.state == "completed":
        steps_json = _serialized_usage_steps(input_tokens, output_tokens, usage_steps)
        existing_decision = session.get(NativeDecisionRow, (workspace_id, turn_id))
        repeat_limited = (
            turn.blocked_reason == "NATIVE_DECISION_REPEAT_LIMIT" and decision is not None and
            response_text == decision.display_text and withheld is None and existing_decision is None
        )
        expected_response = None if repeat_limited else response_text
        expected_withheld = "NATIVE_DECISION_REPEAT_LIMIT" if repeat_limited else (withheld or "")
        expected_decision = None if repeat_limited else decision
        if (run.input_tokens_used == input_tokens and run.output_tokens_used == output_tokens and
                turn.response_text == expected_response and turn.blocked_reason == expected_withheld and
                run.usage_steps_json == steps_json and
                turn.grounding_state == (grounding.state if grounding else None) and
                turn.response_evidence_json == (grounding.evidence_json if grounding else None) and
                same_native_decision(existing_decision, expected_decision, run, turn, session=session)):
            return run
        raise ModelRunError("RESULT_CONFLICT")
    if (run.state != "dispatching" or turn.state != "queued" or turn.response_text is not None or
            not run.price_revision_id):
        raise ModelRunError("RESULT_NOT_ELIGIBLE")
    if session.get(NativeDecisionRow, (workspace_id, turn_id)) is not None:
        raise ModelRunError("RESULT_NOT_ELIGIBLE")
    if decision is not None and repeated_input_request(session, workspace_id, turn.conversation_id, decision):
        decision = None
        response_text = None
        withheld = "NATIVE_DECISION_REPEAT_LIMIT"
    if run.dispatch_protocol == CALL_PROTOCOL and received_call is not None:
        usage = usage_steps[received_call - 1] if usage_steps else (input_tokens, output_tokens)
        finish_model_call(session, run, received_call, usage)
    decision_record = None
    if decision is not None:
        decision_json, decision_sha256 = persist_native_decision(decision, run, turn, session=session)
        decision_record = NativeDecisionRow(
            workspace_id=workspace_id, turn_id=turn_id, run_id=run_id, kind=decision.kind,
            schema_version=1, decision_json=decision_json, decision_sha256=decision_sha256,
        )
    settle_dispatched_model_usage(session, run, input_tokens, output_tokens, usage_steps=usage_steps)
    if decision_record is not None:
        session.add(decision_record)
    turn.response_text = response_text
    turn.grounding_state = grounding.state if grounding else None
    turn.response_evidence_json = grounding.evidence_json if grounding else None
    turn.state = "completed"
    turn.blocked_reason = withheld or ""
    session.flush()
    return run


def stop_chat_dispatch(session: Session, workspace_id: str, run_id: str, *,
                       reason: str, continuation_proved_unsent: bool = False) -> str | None:
    """Stop at a safe boundary, settle recorded calls and return the committed reason."""
    budget = lock_workspace_budget(session, workspace_id)
    run = session.scalar(select(ModelRunRow).where(
        ModelRunRow.id == run_id, ModelRunRow.workspace_id == workspace_id
    ).with_for_update().execution_options(populate_existing=True))
    if not budget or not run or run.state != "dispatching" or run.dispatch_protocol != CALL_PROTOCOL:
        return None
    turn = session.scalar(select(ConversationTurnRow).where(
        ConversationTurnRow.workspace_id == workspace_id, ConversationTurnRow.run_id == run_id,
        ConversationTurnRow.state == "queued").with_for_update().execution_options(populate_existing=True))
    if turn is None:
        return None
    if run.stop_requested and run.stop_reason in {"RUN_PAUSED", "RUN_CANCELLED"}:
        reason = run.stop_reason
    calls = call_rows(session, run)
    if not calls:
        if continuation_proved_unsent:
            return None
        stop_reason = reason if reason in {"RUN_CANCELLED", "RUN_PAUSED"} else "PROVIDER_NOT_SENT"
        terminal_state = "paused" if stop_reason == "RUN_PAUSED" else "cancelled"
        return mark_model_pre_send_failure(
            session, workspace_id, run_id, blocked_reason=stop_reason, terminal_state=terminal_state)
    if not run.tool_grant_id or calls[0].state != "recorded":
        return None
    if continuation_proved_unsent and calls[-1].state == "started" and all(call.state == "recorded" for call in calls[:-1]):
        finish_model_call(session, run, calls[-1].sequence)
        calls.pop()
    elif continuation_proved_unsent or any(call.state != "recorded" for call in calls):
        return None
    steps = tuple((call.input_tokens, call.output_tokens) for call in calls)
    terminal_state = "paused" if reason == "RUN_PAUSED" else "cancelled" if reason == "RUN_CANCELLED" else "completed"
    settle_dispatched_model_usage(session, run, sum(step[0] for step in steps), sum(step[1] for step in steps),
                                  usage_steps=steps, completion_reason=reason, terminal_state=terminal_state)
    turn.state = "blocked" if terminal_state in {"paused", "cancelled"} else "completed"
    turn.blocked_reason = (
        "RESUME_REVIEW_REQUIRED" if terminal_state == "paused" and run.resume_from_run_id is not None
        else reason
    )
    return turn.blocked_reason
