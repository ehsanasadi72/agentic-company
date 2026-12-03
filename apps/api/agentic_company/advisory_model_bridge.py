"""Process one scoped, priced consultation in the existing Model Worker."""

from datetime import datetime, timezone
import json
import logging
from uuid import uuid4

from sqlalchemy import select, text, update

from agentic_company.advisory_payload import advisory_messages_sha256
from agentic_company.task_context_packet import checked_handoff_packet, check_current_handoff_packet, packet_json, packet_suffix, text_sha256
from agentic_company.chat_admission import admission_for_agent
from agentic_company.collaboration_graph import AdvisoryAnswer
from agentic_company.db import (AdvisoryModelHandoffRow, CollaborationRequestRow, CollaborationRunRow,
                        ModelBudgetRow, ModelRunRow, WorkspaceRow)
from agentic_company.model_budgets import ModelBudgetError
from agentic_company.model_run_calls import CALL_PROTOCOL, ModelCallError, finish_model_call, start_model_call
from agentic_company.model_run_results import settle_dispatched_model_usage
from agentic_company.model_runs import (ModelRunError, claim_model_dispatch, mark_model_outcome_unknown,
                                mark_model_pre_send_failure, prepare_priced_model_run)
from agentic_company.model_runtime_config import ModelResolutionError, lock_and_resolve_agent_model
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.provider_results import ProviderResultError, parse_text_result
from agentic_company.project_advisory import validate_advisory_project
from agentic_company.project_scope import ProjectScopeError
from agentic_company.run_events import record_run_state

MAX_ADVISORY_MESSAGE_BYTES = 24000
ADMISSION_SECONDS = 18
MAX_PROVIDER_SECONDS = 30
LOG = logging.getLogger(__name__)


def write_intent(session, run, agent_id, agent_version, messages, expires_at, *, task_context=None):
    raw = json.dumps(messages, ensure_ascii=False, separators=(",", ":"))
    if len(raw.encode("utf-8")) > MAX_ADVISORY_MESSAGE_BYTES:
        raise RuntimeError("ADVISORY_CONTEXT_LIMIT")
    packet_raw = packet_json(task_context) if task_context is not None else None
    if task_context is not None and not messages[-1]["content"].endswith(packet_suffix(task_context)):
        raise RuntimeError("ADVISORY_CONTEXT_CHANGED")
    # Core INSERT uses only the limited submission columns granted to Advisory.
    session.execute(AdvisoryModelHandoffRow.__table__.insert().values(
        id=run.claim_token, workspace_id=run.workspace_id, collaboration_id=run.collaboration_id,
        agent_id=agent_id, agent_version=agent_version, payload_sha256=advisory_messages_sha256(messages),
        messages_json=raw, expires_at=expires_at, task_context_json=packet_raw,
        task_context_sha256=text_sha256(packet_raw) if packet_raw is not None else None))


def close_before_send(session, workspace_id, collaboration_id, token):
    """Lock the handoff and gate a human stop against the committed send claim."""
    if not token:
        return True
    row = session.scalar(select(AdvisoryModelHandoffRow).where(
        AdvisoryModelHandoffRow.workspace_id == workspace_id,
        AdvisoryModelHandoffRow.collaboration_id == collaboration_id,
        AdvisoryModelHandoffRow.id == token).with_for_update())
    if row is None or row.state in {"blocked", "cancelled"}:
        return True
    if row.state != "queued":
        return False
    changed = session.execute(update(AdvisoryModelHandoffRow).where(
        AdvisoryModelHandoffRow.id == row.id, AdvisoryModelHandoffRow.state == "queued",
    ).values(state="cancelled", messages_json=None, error_code="ADVISORY_STOPPED_BEFORE_SEND"))
    return changed.rowcount == 1


def _messages(row):
    try:
        raw = row.messages_json or ""
        messages = json.loads(raw)
        if (len(raw.encode("utf-8")) > MAX_ADVISORY_MESSAGE_BYTES or not isinstance(messages, list) or
                len(messages) != 2 or any(not isinstance(item, dict) or set(item) != {"role", "content"}
                or item["role"] != role or not isinstance(item["content"], str) or "\x00" in item["content"]
                for role, item in zip(("system", "user"), messages, strict=True)) or
                advisory_messages_sha256(messages) != row.payload_sha256):
            raise ValueError()
        packet = checked_handoff_packet(row)
        if packet is not None and not messages[-1]["content"].endswith(packet_suffix(packet)):
            raise ValueError()
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise ModelRunError("ADVISORY_CONTEXT_INVALID") from None
    return raw, messages


def _reserve(session, row, admission, config, *, secured):
    if session.get_bind().dialect.name == "postgresql":
        run_id = str(uuid4())
        session.execute(text("SELECT set_config('agentic_company.advisory_security_mode', :mode, true)"),
                        {"mode": "oidc" if secured else "local"})
        snapshot = json.dumps(config.public_snapshot(), sort_keys=True, separators=(",", ":"))
        result = session.scalar(text("SELECT public.agentic_company_claim_advisory_model(:handoff, :run, :snapshot, "
                                     ":price, :capacity, :input_bound, :output_bound)"), {
            "handoff": row.id, "run": run_id, "snapshot": snapshot, "price": admission.price_revision_id,
            "capacity": admission.capacity_revision_id, "input_bound": admission.input_token_bound,
            "output_bound": admission.output_token_bound,
        })
        if result != "CLAIMED":
            raise ModelRunError(result)
        session.get(ModelRunRow, run_id).dispatch_protocol = CALL_PROTOCOL
        session.flush()
        record_run_state(session, row.workspace_id, run_id, 1, "queued")
        record_run_state(session, row.workspace_id, run_id, 2, "dispatching")
        return run_id

    consultation = session.get(CollaborationRequestRow, row.collaboration_id)
    claim = session.get(CollaborationRunRow, row.collaboration_id)
    if (not consultation or consultation.workspace_id != row.workspace_id or consultation.kind != "consult" or
            consultation.state != "pending" or consultation.to_agent_id != row.agent_id or not claim or
            claim.workspace_id != row.workspace_id or claim.state != "running" or claim.claim_token != row.id):
        raise ModelRunError("ADVISORY_CLAIM_STALE")
    try:
        check_current_handoff_packet(session, row, consultation)
    except ValueError:
        raise ModelRunError("TASK_CONTEXT_PACKET_CHANGED") from None
    binding = validate_advisory_project(session, consultation, secured=secured)
    run = prepare_priced_model_run(session, row.workspace_id, row.id, row.agent_id,
                                   admission.input_token_bound, admission.output_token_bound,
                                   advisory_project_binding=binding)
    run.capacity_revision_id, run.context_sha256 = admission.capacity_revision_id, row.payload_sha256
    session.flush()
    if not claim_model_dispatch(session, row.workspace_id, run.id, track_calls=True):
        raise ModelRunError("ADVISORY_CLAIM_STALE")
    row.state, row.model_run_id, row.messages_json = "dispatching", run.id, None
    return run.id


def _claim_one(factory, *, secured):
    with factory.begin() as session:
        row = session.scalar(select(AdvisoryModelHandoffRow).where(AdvisoryModelHandoffRow.state == "queued")
            .order_by(AdvisoryModelHandoffRow.expires_at, AdvisoryModelHandoffRow.id)
            .limit(1).with_for_update(skip_locked=True))
        if row is None:
            return None
        if session.get_bind().dialect.name == "sqlite":
            held = session.execute(update(AdvisoryModelHandoffRow).where(
                AdvisoryModelHandoffRow.id == row.id, AdvisoryModelHandoffRow.state == "queued"
            ).values(state="queued"))
            if held.rowcount != 1:
                return ()
        try:
            with session.begin_nested():
                workspace = session.get(WorkspaceRow, row.workspace_id)
                if (workspace is None or workspace.archived_at is not None or
                        row.expires_at.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc)):
                    raise ModelRunError("ADVISORY_CLAIM_STALE")
                raw, messages = _messages(row)
                config = lock_and_resolve_agent_model(session, row.workspace_id, row.agent_id)
                if config.agent_version != row.agent_version:
                    raise ModelRunError("MODEL_CONFIG_CHANGED")
                admission = admission_for_agent(session, row.workspace_id, row.agent_id)
                if len(raw.encode("utf-8")) + admission.output_token_bound + 512 > admission.input_token_bound:
                    raise ModelRunError("ADVISORY_CONTEXT_LIMIT")
                run_id = _reserve(session, row, admission, config, secured=secured)
                payload = {"model": config.model_id, "messages": messages,
                           "max_completion_tokens": admission.output_token_bound, "stream": False}
                if config.reasoning_effort != "none":
                    payload["reasoning_effort"] = config.reasoning_effort
                start_model_call(session, row.workspace_id, run_id, 1,
                                 context_payload=payload, context_kind="consultation")
                return row.id, row.workspace_id, run_id, config, payload
        except (ModelRunError, ModelResolutionError, ModelBudgetError, ProjectScopeError, ModelCallError) as error:
            row.state, row.error_code, row.messages_json = "blocked", getattr(error, "code", "CALL_CONTEXT_INVALID"), None
            return ()


def _finish(factory, handoff_id, workspace_id, run_id, *, state, error_code=None, usage=None, answer=None):
    with factory.begin() as session:
        row = session.scalar(select(AdvisoryModelHandoffRow).where(AdvisoryModelHandoffRow.id == handoff_id,
            AdvisoryModelHandoffRow.workspace_id == workspace_id, AdvisoryModelHandoffRow.model_run_id == run_id,
            AdvisoryModelHandoffRow.state == "dispatching").with_for_update())
        if row is None:
            return
        if usage is not None:
            session.scalar(select(ModelBudgetRow).where(ModelBudgetRow.workspace_id == workspace_id).with_for_update())
            run = session.scalar(select(ModelRunRow).where(ModelRunRow.id == run_id,
                ModelRunRow.workspace_id == workspace_id).with_for_update())
            if run is None:
                raise ModelRunError("RUN_NOT_FOUND")
            if run.dispatch_protocol == CALL_PROTOCOL:
                finish_model_call(session, run, 1, usage)
            settle_dispatched_model_usage(session, run, *usage)
        elif state == "blocked":
            if not mark_model_pre_send_failure(session, workspace_id, run_id, proved_unsent_call=True):
                raise ModelRunError("RESULT_NOT_ELIGIBLE")
        else:
            if not mark_model_outcome_unknown(session, workspace_id, run_id):
                raise ModelRunError("RESULT_NOT_ELIGIBLE")
        row.state, row.error_code = state, error_code
        row.answer_json = answer.model_dump_json() if answer else None


def process_advisory_model(factory, *, send, secured=False):
    candidate = _claim_one(factory, secured=secured)
    if candidate is None:
        return False
    if not candidate:
        return True
    handoff_id, workspace_id, run_id, config, payload = candidate
    key = handoff_id, workspace_id, run_id
    try:
        response = send(config.base_url, config.api_key, payload, timeout_seconds=min(MAX_PROVIDER_SECONDS, config.timeout_seconds))
    except ProviderEgressError as error:
        LOG.warning("Advisory model run %s transport rejected (%s, HTTP %s)",
                    run_id, error.code, error.http_status)
        _finish(factory, *key, state="unknown" if error.outcome_unknown else "blocked",
                error_code="ADVISORY_OUTCOME_UNKNOWN" if error.outcome_unknown else "PROVIDER_NOT_SENT")
        return True
    except Exception:
        LOG.warning("Advisory model run %s transport failed; details withheld", run_id)
        _finish(factory, *key, state="unknown", error_code="ADVISORY_OUTCOME_UNKNOWN")
        return True
    try:
        result = parse_text_result(response, config.model_id, response_model_id=config.response_model_id)
        try:
            answer = AdvisoryAnswer.model_validate_json(result.content)
            for value in (answer.answer, answer.uncertainty):
                if "\x00" in value:
                    raise ValueError()
                value.encode("utf-8")
        except (ValueError, UnicodeError):
            answer = None
        _finish(factory, *key, state="completed" if answer else "invalid", answer=answer,
                error_code=None if answer else "ADVISORY_RESPONSE_INVALID",
                usage=(result.input_tokens, result.output_tokens))
    except (ModelRunError, ModelBudgetError, ProviderResultError, ValueError) as error:
        code = error.code if isinstance(error, (ModelRunError, ModelBudgetError, ProviderResultError)) else "RESULT_INVALID"
        LOG.warning("Advisory model run %s response or receipt rejected (%s)", run_id, code)
        _finish(factory, *key, state="unknown", error_code="ADVISORY_OUTCOME_UNKNOWN")
    return True


def recover_advisory_model(factory) -> int:
    with factory() as session:
        records = session.execute(select(AdvisoryModelHandoffRow.id, AdvisoryModelHandoffRow.workspace_id,
            AdvisoryModelHandoffRow.model_run_id).where(AdvisoryModelHandoffRow.state == "dispatching")).all()
    for key in records:
        _finish(factory, *key, state="unknown", error_code="ADVISORY_OUTCOME_UNKNOWN")
    return len(records)
