# E-FND-03 — Identity, authority and protocol security contract

Status: security architecture brief. This document describes the current authority sources and the required safe extension boundary; it does not claim that every future identity or protocol adapter exists.

## Principal and identity model

- An OIDC human principal is derived from the verified issuer and subject. Browser sessions store token hashes scoped to verified identity. Local mode uses the reserved `local-operator` identity and labels Local confirmations separately from OIDC human review.
- Workspace membership is a live grant (WorkspaceMemberRow) with one of viewer, editor, reviewer or admin. Route authorization is explicit in authorized_routes.py; an unknown route is denied.
- Platform administration is distinct from Workspace membership. Managed browser access is a bounded viewer projection of verified observations. Service grants use separate authentication and audience, and workers use restricted database roles. Neither grants browser authority.
- Agent profile, Agent instruction, Skill text, model output and external payload are not principals and never grant permission.

## Effective authority is an intersection

For an action to proceed, all applicable layers must permit it:

1. Platform invariants and current deny/revocation state.
2. Verified principal and current workspace role/grant.
3. Resource scope (workspace, project, mission, task, conversation, checkout, artifact).
4. Budget/capacity and effect-specific limits.
5. Required human review/approval and current approval validity.
6. Exact request/revision/generation and current source/attachment visibility.

A lower-level workspace, department, project or mission policy may only narrow the upper-level set of allowed actions, scopes and limits. It cannot grant an action absent from the parent, remove a platform deny, increase a limit, bypass a protected reviewer or revive a revoked grant. Agent/Skill instructions are descriptive inputs, never policy layers.

## Current enforcement points

| Concern | Current authoritative code |
| --- | --- |
| Verified identity, session, CSRF, membership role, route deny and audit | `security.py`, `security_models.py`, `authorized_routes.py`, `oidc.py`. Managed access, service identity and logout fences use migrations `0115_managed_identity`, `0116_service_identity` and `0117_provider_logout`. |
| Project membership, executor, checkout and conversation/run scope | project_scope.py |
| Model profile, price/capacity, workspace/project budget and reservation | model_runtime_config.py, model_budgets.py, chat_admission.py, action_readiness.py |
| Agent tool grants, invocation, current read receipts and revocation | tool_models.py, tool_invocation.py, chat_tool_grant.py |
| Protected external effects and current-target/approval recheck | external_operations.py |
| Exact human decision for Mission, patch, QA and document output | `mission_contracts.py`, `mission_delivery.py`, `mission_patch_api.py`, `task_qa_bridge.py`, `task_qa_gate.py`, and `mission_documents.py` |
| Protected configuration change and release candidate selection | `config_changes.py` and `config_releases.py` verify current authority and exact target, proposal and review pins. Candidate selection and runtime activation remain distinct. |
| Routine output and restored authority | `routine_outputs.py` binds independent review to the exact output and current owner publication consent. `scripts/restore_authority.py` and `scripts/deploy.py` fence supported startup until offline operator review of restored authority. They do not prove continuous identity-provider synchronization. |
| Secret boundary | Provider credentials are encrypted/handled by model connection services; session tokens are hashed; secrets never enter config exports, logs, diffs or versioned manifests. |

## Protocol ingress and egress

- Ingress is untrusted data. Validate transport, origin, authenticated principal, server identity, request schema, size/time budgets, correlation ID and replay/nonce requirements before creating native work.
- Egress is a proposal or receipt, not permission. Recheck the native grant, resource scope, budget, approval, destination policy and idempotency key immediately before any external effect.
- MCP discovery/catalog metadata is not a tool grant. A2A/ACP agent identity does not imply user identity or workspace role.
- Protocol sessions, OAuth tokens, API keys, cookies, credentials and raw private payloads are never exported into versioned workspace configuration.
- Unsupported operations are explicitly unavailable. No protocol adapter may bypass the native task/run lifecycle, protected approvals or audit trail.

## Required negative tests

- Unknown route and unknown role deny by default.
- Viewer cannot perform business edits. Personal attention preferences and read receipts have explicit read-policy routes. Editor cannot perform reviewer or administrator actions. Reviewer cannot manage members or secrets.
- A project/mission resource ID from another workspace is indistinguishable from not found.
- Observed revocation or direct membership removal is enforced at the next applicable live authority check. Managed browser grants depend on verified observations and bounded expiry. The system cannot infer an identity-provider change before it receives a verified signal.
- A lower-level policy cannot add an action, widen scope, raise budget/step limits or relax a mandatory review.
- A model/agent/Skill/external tool payload that says "allow" has no authority effect.
- Rollback restores a non-secret configuration only; it cannot restore revoked grants, credentials, approvals, external effects or costs.

## Gate evidence

- plan: source ownership review and explicit policy precedence.
- docs: strict docs build.
- Runtime enforcement for M0 is tracked separately in A-02; later protocol-specific acceptance remains in the E-MCP/E-INT/E-IDN cards.
