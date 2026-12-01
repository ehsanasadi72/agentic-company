"""Versioned, fail-closed policy intersection for native workspace authority.

Policy layers are trusted server-side records/code only. Agent, model, Skill and
protocol payloads are never accepted as policy layers.
"""
from dataclasses import dataclass
from typing import Mapping

POLICY_VERSION = "agentic-company-constitution/v1"
POLICY_SCHEMA_VERSION = 1
POLICY_LEVELS = ("platform", "workspace", "department", "project", "mission")


@dataclass(frozen=True)
class PolicyLayer:
    level: str
    version: str
    allow_actions: frozenset[str] | None = None
    deny_actions: frozenset[str] = frozenset()
    scope_constraints: tuple[tuple[str, str], ...] = ()
    limits: tuple[tuple[str, int], ...] = ()
    required_approvals: frozenset[str] = frozenset()
    schema_version: int = POLICY_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != POLICY_SCHEMA_VERSION:
            raise ValueError("Unsupported policy schema version")
        if self.level not in POLICY_LEVELS or not self.version.strip():
            raise ValueError("Unknown policy layer or empty policy version")
        if len(dict(self.scope_constraints)) != len(self.scope_constraints):
            raise ValueError("Duplicate policy scope key")
        if any(not key or not value for key, value in self.scope_constraints):
            raise ValueError("Invalid policy scope constraint")
        if len(dict(self.limits)) != len(self.limits):
            raise ValueError("Duplicate policy limit")
        if any(not key or not isinstance(value, int) or value < 0 for key, value in self.limits):
            raise ValueError("Invalid policy limit")


@dataclass(frozen=True)
class EffectivePolicy:
    allow_actions: frozenset[str]
    deny_actions: frozenset[str]
    scope_constraints: tuple[tuple[str, str], ...]
    scope_conflict: bool
    limits: tuple[tuple[str, int], ...]
    required_approvals: frozenset[str]
    versions: tuple[str, ...]


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str
    action: str
    versions: tuple[str, ...]
    limits: tuple[tuple[str, int], ...]
    required_approvals: frozenset[str]


def intersect_policy_layers(layers: tuple[PolicyLayer, ...] | list[PolicyLayer]) -> EffectivePolicy:
    """Combine parent-to-child layers; every overlay can only reduce authority."""
    if not layers:
        raise ValueError("At least one trusted policy layer is required")
    positions = [POLICY_LEVELS.index(layer.level) for layer in layers]
    if positions[0] != 0:
        raise ValueError("The platform policy layer must be first")
    if len(set(positions)) != len(positions):
        raise ValueError("Policy levels must not repeat")
    if positions != sorted(positions):
        raise ValueError("Policy layers must be supplied from parent to child")

    allow_sets = [layer.allow_actions for layer in layers if layer.allow_actions is not None]
    if not allow_sets:
        raise ValueError("An explicit parent allow-set is required")
    allowed = frozenset.intersection(*allow_sets)
    denied = frozenset(action for layer in layers for action in layer.deny_actions)
    scopes: dict[str, str] = {}
    conflict = False
    for layer in layers:
        for key, value in layer.scope_constraints:
            if key in scopes and scopes[key] != value:
                conflict = True
            scopes[key] = value

    limits: dict[str, int] = {}
    for layer in layers:
        for key, value in layer.limits:
            limits[key] = min(limits[key], value) if key in limits else value

    approvals = frozenset(action for layer in layers for action in layer.required_approvals)
    return EffectivePolicy(
        allow_actions=allowed,
        deny_actions=denied,
        scope_constraints=tuple(sorted(scopes.items())),
        scope_conflict=conflict,
        limits=tuple(sorted(limits.items())),
        required_approvals=approvals,
        versions=tuple(layer.version for layer in layers),
    )


def evaluate_policy(
    layers: tuple[PolicyLayer, ...] | list[PolicyLayer],
    action: str,
    *,
    scope: Mapping[str, str] | None = None,
    approvals: frozenset[str] | set[str] = frozenset(),
) -> PolicyDecision:
    """Return a fail-closed decision from trusted policy layers and live scope."""
    effective = intersect_policy_layers(layers)
    reason = "allowed"
    if effective.scope_conflict:
        reason = "scope_conflict"
    elif action not in effective.allow_actions:
        reason = "not_in_parent_allow_set"
    elif action in effective.deny_actions:
        reason = "explicit_deny"
    elif any((scope or {}).get(key) != value for key, value in effective.scope_constraints):
        reason = "scope_mismatch"
    elif action in effective.required_approvals and action not in approvals:
        reason = "approval_required"
    return PolicyDecision(
        allowed=reason == "allowed",
        reason=reason,
        action=action,
        versions=effective.versions,
        limits=effective.limits,
        required_approvals=effective.required_approvals,
    )
