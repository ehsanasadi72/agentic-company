"""Conservative, operator-attested admission for explicit paid chat requests."""
from dataclasses import dataclass
import hashlib
import json

from sqlalchemy.orm import Session

from agentic_company.db import ModelBudgetRow
from agentic_company.model_capacity import confirmed_capacity
from agentic_company.model_prices import confirmed_price, estimate_revision_cost
from agentic_company.model_budgets import budget_remaining
from agentic_company.model_budget_units import BudgetUnit, CODEX_CREDIT, budget_unit
from agentic_company.model_runs import ModelRunError
from agentic_company.model_runtime_config import resolve_agent_model
from agentic_company.chat_tool_grant import admitted_call_limit, require_active_chat_grant
from agentic_company.project_scope_models import ProjectBudgetRow
from agentic_company.run_capabilities import RunCapabilityManifest
from agentic_company.workload_quotas import model_admission_blocker

MAX_CHAT_OUTPUT_TOKENS = 256
MAX_REQUEST_OUTPUT_TOKENS = 2048


@dataclass(frozen=True)
class ChatAdmission:
    profile_id: str
    capacity_revision_id: str
    capacity_revision: int
    price_revision_id: str
    price_revision: int
    input_token_bound: int
    output_token_bound: int
    reservation_amount: int
    model_call_limit: int
    currency: BudgetUnit
    config_sha256: str | None = None
    model_preset: str = "default"
    model_preset_version: int = 0

    @property
    def reservation_confirmation(self) -> dict:
        field = "max_reservation_microcredits" if self.currency == CODEX_CREDIT else "max_reservation_microusd"
        return {field: self.reservation_amount, "reservation_currency": self.currency,
                "output_tokens": self.output_token_bound // self.model_call_limit,
                "model_preset": self.model_preset, "model_preset_version": self.model_preset_version}


def admission_for_agent(session: Session, workspace_id: str, agent_id: str,
                        *, tool_grant_id: str | None = None, project_id: str | None = None,
                        output_tokens: int | None = None,
                        default_output_tokens: int = MAX_CHAT_OUTPUT_TOKENS,
                        capabilities: RunCapabilityManifest | None = None,
                        model_preset: str = "default",
                        requires_vision: bool = False,
                        requires_structured_output: bool = False) -> ChatAdmission:
    """Reserve full context capacity; never estimate input tokens from text size.

    This depends on an explicit operator contract and declared token rates. It
    is a conservative application cap, not provider invoice verification.
    """
    config = resolve_agent_model(session, workspace_id, agent_id, selection_preset=model_preset)
    if (tool_grant_id or capabilities is not None) and not config.tool_calling_enabled:
        raise ModelRunError("MODEL_TOOLS_UNSUPPORTED")
    if requires_vision and not config.image_input_enabled:
        raise ModelRunError("MODEL_VISION_UNSUPPORTED")
    if requires_structured_output and not config.structured_output_enabled:
        raise ModelRunError("MODEL_STRUCTURED_OUTPUT_UNSUPPORTED")
    capacity = confirmed_capacity(session, workspace_id, config.profile_id)
    if not capacity or capacity.connection_id != config.connection_id:
        raise ModelRunError("CAPACITY_NOT_CONFIGURED")
    if (not 1 <= capacity.context_tokens <= 10_000_000 or
            not 1 <= capacity.output_tokens <= capacity.context_tokens):
        raise ModelRunError("CAPACITY_INVALID")
    if capabilities is not None:
        if (tool_grant_id or not capabilities.capabilities or str(capabilities.workspace_id) != workspace_id or
                str(capabilities.agent_id) != agent_id or
                (str(capabilities.project_id) if capabilities.project_id else None) != project_id):
            raise ModelRunError("TOOL_BUNDLE_CHANGED")
        steps = capabilities.model_call_limit
    else:
        grant = require_active_chat_grant(session, workspace_id, agent_id, tool_grant_id) if tool_grant_id else None
        steps = admitted_call_limit(grant)
    harness = capabilities.harness_profile if capabilities is not None else None
    if harness is not None and capacity.context_tokens > harness.max_context_tokens:
        raise ModelRunError("HARNESS_CONTEXT_LIMIT")
    if capacity.context_tokens * steps > 10_000_000:
        raise ModelRunError("TOKEN_BOUND_INVALID")
    price = confirmed_price(session, workspace_id, config.profile_id)
    if not price:
        raise ModelRunError("PRICE_NOT_CONFIGURED")
    output_bound = min(default_output_tokens, capacity.output_tokens) if output_tokens is None else output_tokens
    if not 1 <= output_bound <= min(MAX_REQUEST_OUTPUT_TOKENS, capacity.output_tokens):
        raise ModelRunError("OUTPUT_LIMIT_INVALID")
    if harness is not None and output_bound > harness.max_output_tokens:
        raise ModelRunError("HARNESS_OUTPUT_LIMIT")
    unit = budget_unit(price.input_microcredits_per_million)
    amount = max(1, steps * estimate_revision_cost(price, capacity.context_tokens, output_bound))
    remaining = budget_remaining(session.get(ModelBudgetRow, workspace_id), unit)
    if remaining is None:
        raise ModelRunError("BUDGET_NOT_CONFIGURED")
    if remaining < amount:
        raise ModelRunError("BUDGET_EXCEEDED")
    if project_id:
        project_remaining = budget_remaining(session.get(ProjectBudgetRow, (workspace_id, project_id)), unit)
        if project_remaining is None:
            raise ModelRunError("PROJECT_BUDGET_NOT_CONFIGURED")
        if project_remaining < amount:
            raise ModelRunError("PROJECT_BUDGET_EXCEEDED")
    # Informational only: the budget transaction rechecks these same
    # limits before any reservation is inserted.
    blocker = model_admission_blocker(session, workspace_id, agent_id=agent_id, project_id=project_id)
    if blocker:
        raise ModelRunError(blocker)
    return ChatAdmission(config.profile_id, capacity.id, capacity.revision, price.id, price.revision,
                         capacity.context_tokens * steps, output_bound * steps, amount, steps, unit,
                         hashlib.sha256(json.dumps(config.public_snapshot(), sort_keys=True,
                                                   separators=(",", ":")).encode("utf-8")).hexdigest(),
                         config.selection_preset, config.selection_preset_version)
