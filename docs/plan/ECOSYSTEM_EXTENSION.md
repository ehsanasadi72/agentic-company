# Scope extension: Workspace GitOps, registries, protocols and identity

Status: proposed next-scope backlog, 2026-12-01; based on e3c2dc2d32a0296949447c9f9799a9fc46f77ad9. This adds the user-directed GitLab-like workspace versioning vision to the existing native-first platform. It does not replace the first native delivery milestones or authorize a different visual design. The existing [100-card task catalog](TASKS.md), progress.json and gate semantics remain unchanged until an explicit reviewed rebaseline. Extension cards below are all unimplemented/unverified as extension requirements; reuse existing behavior rather than duplicate it. Do not report the extension as done or silently change the original denominator.

Architecture references: [Workspace Version Control](WORKSPACE_VERSION_CONTROL.md), [Registries and interoperability](INTEROPERABILITY.md), [Keycloak identity](KEYCLOAK_IDENTITY.md), [contracts C1-C9](CONTRACTS.md), [current native roadmap](ROADMAP.md).

## Sequencing and implementation contract

E0 freezes typed ownership/version and authorization contracts early, in parallel with P0/P1. E1 proves a small native revision -> review -> activation path on existing services while P2 completes delivery. E2 generalizes workspace-wide versioning and authoring experience; E3 proves scoped registries and native protocol endpoints; E4 integrates evaluation pipelines, controlled environments and Git interoperability; E5 closes enterprise operations and extension acceptance. Priority is delivery order/risk, not the existing P0-P6 phase label. Do not delay a proven native document delivery to build every adapter. Do not add a competing authority to complete a card quickly.

IDs in the dependency column without E prefixes refer to existing catalog cards. Existing paths are entry points, not permission to change every file. Each card gets an exact implementation brief with scoped read/write paths, migration number/locks, acceptance cases and typed source-bound evidence before assignment. New filenames are proposed; review existing module ownership first. Serialize migration, auth route, shared UI and registry locks as in the original plan. New schemas use additive migrations, empty/populated upgrade checks and rollback/recovery evidence. All required checks distinguish PASS/FAIL/PARTIAL/BLOCKED/NOT_RUN. Each accepted card updates source, tests, documentation, changelog, evidence and its ledger after independent review; no code or completion is implied by this document.

## E0 - Common authority and contract freeze

| ID | Deliverable and implementation scope | Dependencies | Acceptance and negative evidence |
| --- | --- | --- | --- |
| E-FND-01 | Inventory authoritative definitions, mutable generations, immutable revisions and live state in organization.py, skills_api.py, mcp_registry.py, model_profiles.py, existing source/memory/template and security models; map each migration | FND-01, FND-04 | Every listed resource has one owner, one read/write contract, existing history semantics and no invented backfill |
| E-FND-02 | Freeze typed resource/revision/commit/ref/release schemas, canonical digest, scoped dependency lock and history authorization | E-FND-01, FND-02 | Golden serialization, cross-scope rejection, unknown schema, stale generation and legacy compatibility |
| E-FND-03 | Freeze security principal, current authorization intersection, protected review/activation, non-versioned secrets/revocations and protocol ingress/egress contract | E-FND-01, FND-02, API-01 | Model a stale approval, group revocation, rollback and delegated tool request; none widens authority |
| E-FND-04 | Design version-control navigation, Agent Studio History/Diff, MR/pipeline/release journeys on existing reference | FND-05, E-FND-02 | Reviewed desktop/narrow states and actual-data empty/conflict/forbidden routes; no competing visual identity |
| E-GATE-00 | Freeze extension scope, card dependencies and typed evidence ledger integration | E-FND-02, E-FND-03, E-FND-04, GATE-00 | All new cards have exact ownership, accepted contracts, no dependency cycle, no changed historical progress |

## E1 - First native revision and identity slice

| ID | Deliverable and implementation scope | Dependencies | Acceptance and negative evidence |
| --- | --- | --- | --- |
| E-VER-01 | Add immutable Agent profile revisions beside existing AgentProfileRow and optimistic version checks | E-FND-02 | Backfill only current snapshot; edit preserves old revision and stable Agent ID; concurrent edit conflicts |
| E-VER-02 | Adapt existing Skill revisions/activation to common history and exact typed references without duplicating authoritative records | E-FND-02 | Legacy activation remains usable; corrupted, revoked, inaccessible or changed revision rejected |
| E-VER-03 | Implement authorized version history, typed diff and dependency read for Agent + Skill | E-VER-01, E-VER-02 | Two resources compare; unauthorized history/metadata blocked; diff output bounded |
| E-VER-04 | Record exact dependency lock and native run/release reference at admission; preserve current preflight and receipts | E-VER-01, E-VER-02, RUN-01, CTX-01 | Run retains original pins during update; revoked live authority blocks next dispatch; no historical fabricated pin |
| E-IDN-01 | Add optional Keycloak test deployment fixture and compatibility matrix around oidc.py and security.py | E-FND-03, QA-05 | Real browser login/logout, distinct API audience, key rotation, invalid issuer/client/scope; Local unaffected |
| E-IDN-02 | Add explicit, versioned group/client-role mapping preview and managed membership reconciliation | E-IDN-01, ORG-04 | Exact issuer/group matching, conflict deny, source provenance, no deletion of unrelated manual grants |
| E-IDN-03 | Revalidate managed access and sessions with bounded freshness and revocation | E-IDN-02, QA-04 | Removed group/disabled account, stale session/stream, queued run, IdP unavailable; observed revocation SLA |
| E-GATE-01 | Prove Agent version history + real run pins + group membership boundary | E-VER-03, E-VER-04, E-IDN-03 | Exact version browser path and negative permission evidence; no regression to existing native flow |

## E2 - Workspace repository and release lifecycle

| ID | Deliverable and implementation scope | Dependencies | Acceptance and negative evidence |
| --- | --- | --- | --- |
| E-VER-05 | Add typed commit tree and scoped repository refs, atomic multi-resource commit and branch CAS | E-FND-02, E-VER-03 | Commit Agent + Skill together; reject partial commit, lost update, foreign/private ref and stale branch |
| E-VER-06 | Extend version coverage to prompts, models, tools, MCP catalogs and workflows using their existing owners | E-VER-05, TOOL-01, AUTO-01 | Typed adapters retain legacy current pointers; pinned schema/effect/definition diffs; credential excluded |
| E-VER-07 | Extend composition to organization/blueprint, source/memory references, policy and evaluation definitions | E-VER-05, E-FND-03, CTX-04 | Shareable refs only, forgotten data inaccessible, no membership or grant reset |
| E-VER-08 | Typed three-way merge, dependency resolution, protected branches and conflict preview | E-VER-05, E-VER-06, E-VER-07 | Divergent branches merge safely or show conflict; no force update or policy self-escalation |
| E-MR-01 | Native change request, linked existing work, comments, typed diff and exact-candidate approval | E-VER-08, ORG-02, E-IDN-02 | Stale target or source invalidates approvals; agent advice not human review; scope checks |
| E-MR-02 | Resource owners, approval rules and protected branch/environment authorization | E-MR-01, E-IDN-03 | Separate author/reviewer/publisher, protected rule not editable by self-authorizing MR |
| E-REL-01 | Immutable workspace release/tag and resolved dependency manifest, release notes and artifact links | E-MR-01, E-VER-04, DEL-01 | No mutable tag; transitive pin verification, compatibility, no credential/private data leakage |
| E-REL-02 | Atomic protected channel activation and rollback preview on current native authority | E-REL-01, E-MR-02, RUN-05, E-IDN-03 | Merge alone not active; stale activation conflict; run pins unchanged; rollback cannot restore revoked grant/effect |
| E-UX-01 | Native Version Control area and contextual History/Diff on Agent Studio, Skill and Workspace | E-FND-04, E-VER-03, UX-18 | Accepted design, keyboard/light/dark/narrow states, exact version links and denied data |
| E-UX-02 | MR/release workbench, conflict resolution, dependency graph and real state | E-UX-01, E-MR-01, E-REL-02 | Create, review, resolve, release and rollback through normal UI without fabricated checks |
| E-GATE-02 | Verify workspace commit -> MR -> release -> activation/rollback | E-GATE-01, E-UX-02, E-REL-02, GATE-02 | Real native journey, transactional concurrency, access and exact-release receipts |

## E3 - Registries, native MCP and agent interoperability

| ID | Deliverable and implementation scope | Dependencies | Acceptance and negative evidence |
| --- | --- | --- | --- |
| E-REG-01 | Shared typed registry metadata/visibility and versioned private Agent/Skill/Blueprint discovery | E-VER-03, E-REL-01 | Scoped browse and exact versions, stable namespaced IDs; catalog never grants execution |
| E-REG-02 | Agent Skills portable import/export and package manifest, integrity, license/provenance and quarantine | E-REG-01 | Bounded safe archive, no path escape/secret/script auto-run; local grant/activation separate |
| E-REG-03 | Private registry install/upgrade/dependency impact; reviewed optional upstream MCP metadata import | E-REG-01, E-REG-02, E-VER-06 | Dependency pin conflict, unsupported schema, untrusted metadata and explicit installation |
| E-IDN-04 | Separate service/workload principals and native delegated actor scope; audience-limited credential broker contract | E-IDN-03, E-FND-03, RUN-02 | Service not human reviewer; child no broader; token not exposed; revocation blocks queued call |
| E-MCP-01 | Finish native scoped read client, version/transport matrix and session lifecycle on existing tool receipts | TOOL-04, E-VER-06, E-IDN-04 | Negotiation, drift, timeout, malformed payload, wrong scope and no blind retry |
| E-MCP-02 | Native inbound MCP server exposing selected authorized read tools/resources/prompts | E-MCP-01, E-IDN-04, DEL-01 | Real client handshake/list/call, exact audience, tenant filtering, no arbitrary execution |
| E-MCP-03 | Native private virtual MCP gateway: filtered aggregation, namespacing, rates/limits and downstream credential policy | E-MCP-02, E-REG-03 | Same-name conflict, revoked tool, schema drift, session separation, egress/redirect and late result |
| E-MCP-04 | One scoped staged native action and effect-specific remote write experiment | E-MCP-03, TOOL-05, RUN-05 | Exact approval, duplicate request, unknown effect reconciliation; no implicit approval/activation |
| E-INT-01 | A2A server Agent Card and task/artifact mapping on native admission | E-REG-01, E-IDN-04, DEL-05 | Authenticated bounded work, artifact permission, cancellation, dedup and honest status |
| E-INT-02 | Optional A2A client/federation, registered peer and explicit outbound delegation | E-INT-01, E-MCP-01 | Two installations interoperate; wrong peer/audience/revoked release and external artifact quarantine |
| E-INT-03 | ACP adapter for native coding Agent to one supported IDE/client | E-IDN-04, DEL-06, RUN-06 | Scoped session, bounded file/tool permission, actual patch/QA, cancel and cross-project denial |
| E-INT-04 | AG-UI event adapter with authorized streaming and reconnect | RUN-01, UX-10, E-IDN-03 | Cursor dedup, revoked stream, private state filtered, no hidden reasoning exposure |
| E-INT-05 | Optional safe A2UI widgets for a reviewed workflow/approval scenario | E-INT-04, API-03 | Allowlisted components, bounded schema, exact action/approval; no generated HTML/JS or authority |
| E-INT-06 | OpenAPI operation import and CloudEvents authenticated event/outbox mapping | E-REG-03, AUTO-03, E-IDN-04 | One reviewed read, duplicate signed event, invalid schema, bounded payload and no unapproved write |
| E-GATE-03 | Native registry, MCP and A2A interoperability acceptance | E-REG-03, E-MCP-04, E-INT-02, E-INT-03, E-INT-04, E-INT-05, E-INT-06 | Pinned protocol matrix, real peer + IdP, exact scope/receipt evidence; core works without external agent runtime |

## E4 - Agentic CI/CD and GitOps

| ID | Deliverable and implementation scope | Dependencies | Acceptance and negative evidence |
| --- | --- | --- | --- |
| E-CI-01 | Versioned evaluation pipeline definitions using native bounded execution; candidate-tree evidence | E-MR-01, CTX-04, QA-01 | Required skips/failed/incomparable checks block merge/release; exact candidate binding |
| E-CI-02 | Dependency impact and regression suite selection, security checks always required | E-CI-01, E-REG-03 | Modified skill identifies real dependents; missing edges fail; mandatory checks not skipped |
| E-CI-03 | Isolated preview sandbox/staging channel and controlled test configuration | E-REL-02, E-CI-01, OPS-08 | No production data/tool/grant leakage; no external effect; bounded cost and cleanup |
| E-CI-04 | Reviewed shadow/canary policy, bounded evaluation and promotion controls | E-CI-03, OPS-01 | No duplicate external effect; stable cohort, stop, limits, comparison and rollback |
| E-CI-05 | Agent-authored improvement change requests; evaluation and human approval | E-CI-02, E-MR-02, CTX-04 | Proposal contains diff/evidence; no self-permission or unattended promotion |
| E-GIT-01 | Deterministic portable config tree and lock export/import (offline first) | E-REL-01, E-REG-02 | Roundtrip exact canonical digest, no secret/private bytes, malicious archive rejected |
| E-GIT-02 | Optional actual Git bridge with explicit sync direction, reviewed import, source SHA and conflict handling | E-GIT-01, E-MR-01 | External push never activates; divergence safe; verified path/commit; no required Git service |
| E-UX-03 | Pipeline detail, release center, impact graph, run/release history and safe replay | E-UX-02, E-CI-01, E-VER-04 | Real results, historical refs, no hidden secrets; replay uses sandbox and refuses revoked inputs |
| E-GATE-04 | Prove evaluated native workspace releases and optional Git portability | E-GATE-02, E-CI-04, E-CI-05, E-GIT-02, E-UX-03 | Browser and real backend journey; multi-resource evaluated MR, protected activation, bounded canary and rollback |

## E5 - Enterprise operations and future options

| ID | Deliverable and implementation scope | Dependencies | Acceptance and negative evidence |
| --- | --- | --- | --- |
| E-OPS-01 | Native protocol/registry/release trace and audit correlation, retention and bounded export | E-GATE-03, OPS-05, OPS-10 | Correlate actual receipts without raw token/payload leaks; tenant isolation; bounded cardinality |
| E-OPS-02 | Restore/migrate typed repository refs and registry artifacts; verify consistency with current secret and identity policy | E-REL-02, QA-03, QA-06, E-IDN-03 | Restore interrupted activation, old schema, missing artifact and revoked membership; no resurrection |
| E-OPS-03 | Private signed packages and optional distribution adapter (evaluate OCI format) | E-REG-03, E-GIT-01, REL-02 | Verify signature/provenance, trust rotation and quarantine; no mandatory external registry |
| E-OPT-01 | Evaluate OASF/AGNTCY directory mapping and optional workload identity (SPIFFE/SPIRE) | E-INT-02, E-IDN-04 | Written tradeoff, concrete interoperability need and bounded proof before implementation commitment |
| E-OPT-02 | Evaluate UCP/AP2 only for an explicitly authorized commerce/procurement use case | E-MCP-04, E-FND-03 | Document merchant/payment roles, transaction authority, legal/security scope and sandbox evidence; no live payment by default |
| E-GATE-05 | Integrated extension release readiness, docs and scope | E-GATE-03, E-GATE-04, E-OPS-01, E-OPS-02, E-OPS-03, GATE-06 | Supported matrix, tested upgrade/restore, live provider/real IdP where required, honest deferred options; no hidden skips |

E-OPT-01 and E-OPT-02 are discovery decisions, not a commitment to implement every optional protocol. Keep core native workflows fully usable without any optional integrations. First product demonstration: an owner forks the active config, edits a native agent and skill, evaluates the candidate, reviews and merges the exact diff, creates a release, promotes it, inspects a run pinned to it and restores an earlier compatible release without regaining revoked access. Then expose a published native agent and selected tools to an authenticated second client. Keep these separate milestones.
