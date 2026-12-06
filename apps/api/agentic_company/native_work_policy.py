"""Immutable, server-derived policy for an explicitly reviewed read bundle.

A policy is not a permission grant, and it cannot authorize another Run.
It binds the existing priced reservation, model configuration and capability
manifest to this exact private turn. The model cannot modify these values.
"""
from datetime import datetime, timezone
import hashlib
import json
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from agentic_company.model_budget_units import BudgetUnit, budget_unit
from agentic_company.model_run_calls import MAX_MODEL_CALLS, run_call_limit
from agentic_company.model_runs import ModelRunError
from agentic_company.run_capabilities import RunCapabilityManifest

MAX_POLICY_BYTES = 16384


def _digest(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def native_quote_sha256(manifest, turn_id, context_sha256, config_sha256,
                        price_revision_id, capacity_revision_id, input_bound, output_bound,
                        unit, amount, skill_pins_sha256):
    """Bind the operator quote to the exact model, context, scope and spend."""
    return _digest(json.dumps({
        "schema_version": 1, "capability_sha256": manifest.sha256, "turn_id": str(turn_id),
        "context_sha256": context_sha256, "config_sha256": config_sha256,
        "price_revision_id": str(price_revision_id), "capacity_revision_id": str(capacity_revision_id),
        "input_token_bound": input_bound, "output_token_bound": output_bound,
        "reservation_unit": unit, "reservation_amount": amount,
        "prompt_skill_pins_sha256": skill_pins_sha256,
    }, sort_keys=True, separators=(",", ":"), allow_nan=False))


def skill_pin_digest(raw):
    return _digest(raw) if raw is not None else None


class NativeWorkPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    run_id: UUID
    turn_id: UUID
    manifest: RunCapabilityManifest
    context_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_skill_pins_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    quote_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    price_revision_id: UUID
    capacity_revision_id: UUID
    input_token_bound: StrictInt = Field(gt=0, le=10_000_000)
    output_token_bound: StrictInt = Field(gt=0, le=10_000_000)
    reservation_unit: BudgetUnit
    reservation_amount: StrictInt = Field(gt=0)
    model_call_limit: StrictInt = Field(ge=1, le=MAX_MODEL_CALLS)
    max_tool_calls: StrictInt = Field(ge=0, le=MAX_MODEL_CALLS - 1)
    max_wall_seconds: StrictInt = Field(ge=15, le=605)
    expires_at: datetime
    max_concurrent_calls: Literal[1] = 1
    max_delegations: Literal[0] = 0
    effect: Literal["read"] = "read"

    @model_validator(mode="after")
    def consistent(self):
        if (not self.manifest.capabilities or self.model_call_limit != self.manifest.model_call_limit or
                (self.model_call_limit == 1 and self.manifest.resume_checkpoint_sha256 is None) or
                self.max_tool_calls != self.model_call_limit - 1 or
                self.expires_at.tzinfo is None or
                self.expires_at != min(pin.expires_at for pin in self.manifest.capabilities) or
                self.input_token_bound % self.model_call_limit or self.output_token_bound % self.model_call_limit):
            raise ValueError("Invalid native policy bounds")
        profile = self.manifest.harness_profile
        if profile is not None and (
                self.input_token_bound // self.model_call_limit > profile.max_context_tokens or
                self.output_token_bound // self.model_call_limit > profile.max_output_tokens or
                self.model_call_limit > profile.max_model_calls):
            raise ValueError("Native policy exceeds its versioned harness ceilings")
        if self.quote_sha256 != native_quote_sha256(
                self.manifest, self.turn_id, self.context_sha256, self.config_sha256,
                self.price_revision_id, self.capacity_revision_id, self.input_token_bound,
                self.output_token_bound, self.reservation_unit, self.reservation_amount,
                self.prompt_skill_pins_sha256):
            raise ValueError("Quote differs from native policy")
        return self

    def canonical_json(self):
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), allow_nan=False)

    @property
    def sha256(self):
        return _digest(self.canonical_json())

    def remaining_seconds(self):
        return (self.expires_at - datetime.now(timezone.utc)).total_seconds()


def make_native_work_policy(run, turn, manifest):
    try:
        config = json.loads(run.config_snapshot_json)
        timeout = config["timeout_seconds"]
        if type(timeout) is not int or not 5 <= timeout <= 300:
            raise ValueError()
        config_sha = _digest(run.config_snapshot_json)
        skill_sha = skill_pin_digest(run.prompt_skill_pins_json)
        amount = run.budget_microcredits if run.budget_microcredits is not None else run.budget_microusd
        unit = budget_unit(run.budget_microcredits)
        quote = native_quote_sha256(manifest, turn.id, run.context_sha256, config_sha,
            run.price_revision_id, run.capacity_revision_id, run.input_token_bound,
            run.output_token_bound, unit, amount, skill_sha)
        return NativeWorkPolicy(
            run_id=UUID(run.id), turn_id=UUID(turn.id), manifest=manifest,
            context_sha256=run.context_sha256, config_sha256=config_sha,
            prompt_skill_pins_sha256=skill_sha, quote_sha256=quote,
            price_revision_id=UUID(run.price_revision_id), capacity_revision_id=UUID(run.capacity_revision_id),
            input_token_bound=run.input_token_bound, output_token_bound=run.output_token_bound,
            reservation_unit=budget_unit(run.budget_microcredits),
            reservation_amount=run.budget_microcredits if run.budget_microcredits is not None else run.budget_microusd,
            model_call_limit=run_call_limit(run), max_tool_calls=run_call_limit(run) - 1,
            max_wall_seconds=2 * timeout + 5,
            expires_at=min(pin.expires_at for pin in manifest.capabilities),
        )
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ModelRunError("NATIVE_POLICY_INVALID") from None


def checked_native_work_policy(run, *, turn=None, require_current=False):
    """Decode and compare durable fields; never accept a client-supplied policy."""
    raw, digest = run.native_policy_json, run.native_policy_sha256
    if raw is None and digest is None:
        return None
    try:
        if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_POLICY_BYTES or _digest(raw) != digest:
            raise ValueError()
        policy = NativeWorkPolicy.model_validate_json(raw)
        if (policy.canonical_json() != raw or str(policy.run_id) != run.id or
                str(policy.manifest.workspace_id) != run.workspace_id or
                str(policy.manifest.agent_id) != run.agent_id or
                policy.context_sha256 != run.context_sha256 or
                policy.config_sha256 != _digest(run.config_snapshot_json) or
                policy.prompt_skill_pins_sha256 != skill_pin_digest(run.prompt_skill_pins_json) or
                str(policy.price_revision_id) != run.price_revision_id or
                str(policy.capacity_revision_id) != run.capacity_revision_id or
                policy.input_token_bound != run.input_token_bound or
                policy.output_token_bound != run.output_token_bound or
                policy.model_call_limit != run_call_limit(run) or
                policy.reservation_unit != budget_unit(run.budget_microcredits) or
                policy.reservation_amount != (run.budget_microcredits if run.budget_microcredits is not None else run.budget_microusd) or
                (policy.manifest.resume_checkpoint_sha256 is not None and
                 (not run.resume_from_run_id or policy.manifest.resume_checkpoint_sha256 != run.resume_checkpoint_sha256)) or
                run.tool_grant_id != str(policy.manifest.capabilities[0].grant_id) or
                run.reference_claims_json is not None or run.attachment_manifest_sha256 is not None):
            raise ValueError()
        if turn is not None and (str(policy.turn_id) != turn.id or
                str(policy.manifest.conversation_id) != turn.conversation_id or
                turn.workspace_id != run.workspace_id or turn.run_id != run.id):
            raise ValueError()
    except (ValueError, TypeError, AttributeError, IndexError):
        raise ModelRunError("NATIVE_POLICY_CHANGED") from None
    if require_current and policy.remaining_seconds() <= 0:
        raise ModelRunError("NATIVE_POLICY_EXPIRED")
    return policy
