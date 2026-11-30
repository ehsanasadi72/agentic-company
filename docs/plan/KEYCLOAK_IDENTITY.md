# Keycloak integration and native identity governance

Status: proposed architecture extension, 2026-12-01. Source checkpoint: e3c2dc2d32a0296949447c9f9799a9fc46f77ad9. Follow [native contracts](CONTRACTS.md), [workspace version control](WORKSPACE_VERSION_CONTROL.md) and [extension roadmap](ECOSYSTEM_EXTENSION.md).

## Current evidence

oidc.py implements a pinned issuer, RS256 validation and a browser authorization-code path with distinct browser client and API audience; examples/oidc.env.example documents the configuration. security.py derives a principal from issuer and subject, handles bearer or browser cookie, applies CSRF and explicit route policy, and resolves a workspace membership row. Its current membership roles are viewer/editor/reviewer/admin; platform admin is explicitly configured by trusted subject. security_models.py stores sessions/memberships/audit records. authorized_routes.py is an explicit method/path registry. [Deployment guide](../DEPLOYMENT.md) documents OIDC and manual subject grants. This is a good starting point but not Keycloak group/role provisioning, scoped service principals or full real IdP acceptance. Existing QA-04/05, OPS-02/04, REL-01 remain relevant.

Keycloak is the preferred optional first supported identity provider, not a mandatory component for trusted single-operator Local mode. The server keeps generic OIDC compatibility for other validated providers. Keycloak authenticates and supplies trusted directory claims; Agentic Company owns authorization to concrete work/resources, approvals, tool grants and budget. A Keycloak administrator is not automatically an Agentic Company platform administrator. [Keycloak server administration](https://www.keycloak.org/docs/latest/server_admin/) documents realm/client roles, groups, protocol mappers and service accounts. Pin a supported Keycloak version in the later test matrix.

## Principal and membership model

- Human principal: stable issuer + subject, not email/name; explicit trusted issuer and signed token validation. Browser authorization-code with state, nonce, PKCE as required by supported flow; secure cookie/CSRF, short session lifetime and logout. Validate actual issuer, audience, expiry, signature/key, required scope and authorized client as applicable. Never trust a client-supplied role header or ID token as an API access token.
- Service/workload principal: distinct type, issuer/client binding, permitted service purpose and workspace. Client credentials only for approved service identities, with a separate confidential client and API audience; no automatic human reviewer or administrator role. Agent profile identity remains native and separate from user and service principal.
- Native agent delegation: effective actor, responsible human/service, workspace/project/mission/task/run, exact Agent/release, approved capability/grant and operation limits. Each child is same or narrower scope. Do not create a Keycloak account for every transient run. Optional durable service identities are provisioned only when justified; issue short-lived scoped credentials through a trusted broker, never store token in prompts or versioned files.
- Internal authorization: keep server-side route/resource checks, scoped membership, ownership, explicit current denies, approval and grant checks. Keycloak client roles and group mappings may establish eligible membership; they cannot bypass project/private visibility or approve a protected effect. Separate change author, reviewer, publisher, and security administrator where configured. Workspace owner/admin must not automatically bypass private-content policy.

## Group and role mappings

Use reviewed configuration scoped to exact issuer/realm and expected claim path. Prefer stable group identifiers where available and reviewed full paths; treat display names/substring matches as unsafe. Typical Keycloak mappers can supply groups and client roles; inspect actual claim structure in the selected client and token. Map to the existing native roles first, then extend permissions via explicit capability/route rules. Preview effective membership changes before activation. Example only:

| Example trusted group | Local scope | Role or capability |
| --- | --- | --- |
| /agentic-company/engineering/viewers | engineering workspace | viewer |
| /agentic-company/engineering/builders | engineering workspace | editor; propose changes, not release |
| /agentic-company/engineering/reviewers | engineering workspace | reviewer on approved scopes |
| /agentic-company/engineering/maintainers | engineering workspace | admin or explicit maintainer role as designed |
| /agentic-company/security/reviewers | assigned policy review scope | explicit reviewed security approval capability |

No wildcard auto-admin mapping. Maintain explicit source/provenance (manual vs managed) and mapping revision. Define deterministic conflict behavior: explicit deny/revocation wins, scope restrictions always apply; ambiguous role mapping fails closed until resolved, rather than choosing most privileged role by accident. Keep unmanaged manual membership separate; sync must not delete unrelated manual grants. For managed membership, missing/invalid claims, stale refresh or removed group must never indefinitely retain previously elevated access. Set a documented freshness/revocation SLA and fail closed for protected actions if authoritative directory state unavailable. Use bounded refresh/session revalidation, explicit membership reconciliation and optional verified IdP events or least-privilege Admin API sync where justified. Test revocation for active browser sessions, long-lived streams, queued runs and MCP/A2A/ACP calls. Avoid broad realm-admin credentials and avoid claiming SCIM support without a separate adapter and real verification.

## Identity administration UX

Settings -> Identity & Access: provider setup/health, group-role mapping preview, member source, effective permissions, service identities, session management, audit and revocation. A "Why can/can't this actor act?" inspector should show redacted matched mapping, native scope, requested operation and blocking policy. Role/permission matrices need explicit read/edit/review/publish/manage-grants/execute/protocol-export distinctions; actual access is not inferred from job title. Group-based approval rules and protected environments use current verified membership at decision and activation.

## Integration and secret boundaries

For MCP server and A2A/ACP services, use protocol-appropriate authentication, separate client/audience, validated scopes and local policy. Browser session cookie is not forwarded as a service credential. Downstream credential is distinct and purpose-limited; if token exchange is supported and configured, validate the resource, audience and delegated scope explicitly. Never blindly pass through an API token or refresh token. Store only opaque credential references and non-secret configuration in a release. Actual secret values, key rotations, active memberships, revocations and emergency deny state remain outside version control. Restoring a policy or agent revision cannot restore a revoked user/tool or reduce current mandatory security constraints.

For live release activation, recheck current authenticated approver, current group mapping, scope and grant generation; invalidated approvals are not restored by rollback. Record sanitized audit evidence and exact revision without exposing tokens or claim contents to ordinary users. Deployment supports secure secret files, HTTPS, key rotation, separate trust for issuer changes and administrative break-glass recovery with audit. Back up identity configuration and native access state under a reviewed private restore procedure; never copy live credentials into Git or an exported workspace bundle.

## Required tests and acceptance

Use actual disposable Keycloak realm and named supported version in CI or isolated environment. Import sanitized realm fixture without live secrets. Test browser login/logout/expiry, valid/wrong issuer/audience/client/scope, missing/malformed group claims, signing-key rotation, mapping preview, overlapping roles, direct vs managed members, group rename/removal, disabled user, session revalidation, service account separation, cross-workspace denial, duplicate requests, queued run revocation, protocol token audience, and rollback not resurrecting authority. Test local keyless mode separately. Add PostgreSQL role and upgrade cases. Document exact revocation delay observed, behavior during IdP unavailability, fixture vs real IdP evidence and supported limitations. Do not claim Keycloak integration complete from OIDC discovery or a successful login alone.
