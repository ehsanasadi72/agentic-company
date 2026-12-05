# M6 development status — registry foundation

Date: 2026-12-04. Integration base: `e4f50b0e9b7ccb1ffe0f8174e73e1a514013c4f5`. Source preparation: offline commits `c5e1e97b6d81b869b9f28ac30bae715e28e57991` and `ac777dcb96809b54af26d3efff7d174123a51b85`. The two Python blobs are transferred unchanged, with matching Git object identities. The old recovery branch is not merged; no earlier develop files are replaced.

## Scope and implementation boundary

The development owner transfers the offline registry/Skill interchange primitives. The exact write paths for this slice are `apps/api/agentic_company/m6_registry_contracts.py`, `apps/api/agentic_company/m6_skill_archive.py`, this status document, README, changelog, program roadmap and program progress ledger. No migration, route, shared UI, authentication, worker, grant, release activation or external protocol lock is modified. Existing native resource, scope and configuration services remain authoritative.

| Card | Development source status | Remaining work |
| --- | --- | --- |
| E-REG-01 | Partial: immutable namespaced exact-version/digest references and bounded workspace-scoped catalog records | Wire native authorized Agent/Skill/Blueprint discovery and immutable publication to existing owners. No public catalog or execution authority. |
| E-REG-02 | Partial: bounded deterministic native archive, metadata and digest validation, inert quarantine value | Persistent quarantine, authorized import/export, reviewed manifest mapping and approved native Skill revision. No general upstream Agent Skills compatibility claim. |
| E-REG-03 | Partial: exact dependency lock and deterministic upgrade/impact preview | Native authorized reviewed installation transaction, stale-preview rejection, releases and optional upstream MCP metadata import. |
| E-MCP-01 | Partial: stateless and explicitly approved one-use JSON sessions | SSE, broader transport/credential matrix and conformance. |
| E-MCP-02 | Partial: exact service-grant JSON-only MCP endpoint | OAuth metadata, broader capability and real client/IdP evidence. |
| E-MCP-03 | Partial: explicit virtual native-read gateway, filtered live grants and namespaced bounded catalog | Remote tool aggregation, downstream credential policy and conformance. |
| E-MCP-04 | Not started | Reviewed staged native action and effect-specific remote write experiment. |
| E-INT-01 | Not started | A2A server and native task/artifact projection. |
| E-INT-02 | Not started | Reviewed A2A peer/client federation. |
| E-INT-03 | Not started | ACP scoped native coding adapter. |
| E-INT-04 | Not started | Authorized AG-UI event streaming and reconnect. |
| E-INT-05 | Not started | Safe allowlisted A2UI preview and exact action proposal. |
| E-INT-06 | Not started | Selected OpenAPI read operation and authenticated deduplicated CloudEvents mapping. |
| E-GATE-03 | Not accepted | Exact scoped interoperability evidence, pinned client/peer/IdP matrix. |
| E-OPT-01 | Not started | Explicit OASF/AGNTCY and workload-identity tradeoff decision; no automatic enablement. |
| E-OPT-02 | Not started | Conditional commerce protocol decision; no live payment or inferred authority. |
| A-13 | Not started | Sandboxed MCP Apps and checked action boundary. |
| A-14 | Not started | Native Protocol Studio and conformance playground. |

Canonical M6 development coverage after source integration: 6/18 started or accepted; acceptance: 0/18. These counts do not claim a complete feature or satisfied prerequisite. Do not mark the remaining cards in progress merely from this inventory.

## Native integration requirements

Use the existing domain revision and configuration reference owners (`skills_api.py`, `config_resource_adapters.py`, `config_repository.py`, `config_releases.py`) and the native authorization boundary. Build a catalog snapshot only from authorized immutable revisions, and map typed owner identifiers/digests without inventing historical pins. The pure registry lock is not a second authority over live configuration. The archive profile accepts only selected bytes and cannot assert that arbitrary content is secret-free. Never automatically extract or execute a package. Persist quarantine before any reviewed installation. Recompute preview and policy in the native transaction; the preview hash is not an approval or a signature. Keep reviewed installation and runtime activation separate. Reserve exact paths and prerequisite decisions before the next slice.

## Codex handoff

No tests, builds, deployments, CI reruns or acceptance commands have been executed by the development owner. Validate the exact integrated candidate, record its SHA and evidence, and preserve the original acceptance matrix in [ECOSYSTEM_EXTENSION.md](ECOSYSTEM_EXTENSION.md) and [program.json](program.json). Required source-level checks:

- Registry: strict reference formats, exact workspace scope, missing/mismatched pins, conflicts, duplicates, cycles, bounds, deterministic dependency-first ordering and upgrade/reverse impact. Verify graph/root/scope binding and stable preview under ordering changes.
- Archive: deterministic export/import, trusted manifest pin, malformed ZIP and JSON, duplicate keys and entries, invalid UTF-8, size limits, compressed payloads, traversal, case collisions, file/directory conflicts, Windows device names, symlinks, encryption, comments and extra fields. Verify that bytes stay inert and no extraction or execution occurs.
- Native API and PostgreSQL scope, persistent quarantine, installation CAS and release/activation independence remain blocked on the missing source integration; do not report those scenarios as implemented or accepted.
- Preserve M0–M5 regression and acceptance requirements. No external runtime, remote credential, network call or protocol session is introduced by this slice.

## Git integration

The online develop checkpoint was read through the GitHub connector. PRs #66, #67 and #68 report merged into develop. The previous 104/104 M0–M5 development-only coverage is preserved, not reinterpreted as completion. Main is not modified. The source branch is based on the verified current online head, not the older offline snapshot. Existing remote branches must be checked for ancestry and squash-equivalent source before deletion; connector ref deletion is not available.

## Offline reconciliation — 2026-12-05

PR #69 integrated both exact Python blobs. The two exact offline documents ([candidate](M6_OFFLINE_CANDIDATE.md), [review](M6_OFFLINE_REVIEW.md)) are preserved as historical records, not current progress. See [offline reconciliation and branch audit](OFFLINE_RECONCILIATION_20261205.md) for all four blob identities, original bundle tree equality, preserved WIP and the verified deletion candidates. The current M6 development and acceptance counts are unchanged.

## Native registry integration slice

The new `m6_native_registry.py` projects reviewed workspace-private configuration releases into exact Agent/Skill/Blueprint catalog records. It reuses `_release`, native revision owners, exact tree locks and live release-review authority. No mutable active Skill pointer is treated as a historical dependency. The impact preview compares both native tree graphs, propagates changes to dependent paths, and binds workspace, exact branch head/generation, release manifest and before/after tree digests. The install endpoint rechecks the preview in the existing membership-serialized native config transaction, rejects protected branches, creates an unprotected candidate with native request replay/CAS and preserves release-review/activation boundaries. No new schema or independent runtime authority.

E-REG-01 and E-REG-03 advance beyond offline primitives. Remaining: broader registry kinds, authorized upstream metadata, actual runtime activation and UI; E-REG-02 persistent package quarantine remains open. Codex: verify route inventory, workspace membership and managed reads, revoked release reviewer, exact metadata, hidden private contents, changed Skill dependency without changed Agent revision, stale branch/preview, protected branch denial, duplicate request and no active runtime or permission change. No tests/build/deploy run by the development owner.

## Persistent Skill quarantine slice

Migration 0126 adds API-only immutable package and import receipt tables. The administrator uploads bounded raw ZIP bytes with exact archive SHA; canonical manifest and file hashes are checked, and the original bytes remain inert in quarantine. A separate reviewer in OIDC mode maps only exact SKILL.md text to a native advisory Skill, verifies both package identities and the derived native SHA, and creates a pending revision using native optimistic version checks. Local confirmation is explicitly distinguished. The immutable receipt binds package, review authority, exact native revision and request. The admin can explicitly export an exact native revision to the native archive profile; metadata is self-asserted and not a signature. No script execution, tool grant, evaluation, activation or third-party network. Quarantine capacity is bounded to 32 packages per workspace, 4 MiB each; operator retention and general upstream Agent Skills frontmatter compatibility are still open.

Codex: validate migration 0126 (fresh/upgrade/guarded downgrade), least-privilege API/worker role provisioning, exact route policy, streamed over-limit and malformed ZIP rejection, cross-workspace and archived access, duplicate and concurrent request, independent reviewer, source/native digest mismatch, stale native version, no active pointer change, inert scripts/assets, deterministic export, and receipt integrity. No testing/build/deploy by development owner.

## Inbound native MCP scoped read slice

E-MCP-02 now has a real, OIDC-service-only stateless Streamable HTTP endpoint at `/api/service/workspaces/{workspace_id}/grants/{grant_id}/mcp`. Pinned version 2025-11-25, one bounded JSON-RPC request, JSON response only; no server SSE, session ID, remote writes or automatic OAuth discovery. GET returns 405. Authentication uses the existing exact service-audience token and current native service grant, not a human API bearer. Origin is checked; each initialize/list/read rechecks live grant, archive and Project scope. The service exposes only its exact workspace metadata or Task status tool, corresponding resource and read-only summary prompt. Arguments cannot expand scope, and no private text or downstream credential is exposed. Redacted audit entries record successful data reads. References: https://modelcontextprotocol.io/specification/2025-11-25/basic/transports and https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle. OAuth protected-resource discovery, a real client/IdP conformance run, stateful inbound lifecycle, broader authorized capabilities and vMCP remain open.

Codex: verify route inventory/service allowlist, strict JSON-RPC framing and version/Origin checks, initialize/initialized/list/call/resource/prompt, bearer audience and human token rejection, expiry/revocation/wrong grant and workspace/project, absent or malformed session, response size, no arbitrary arguments, GET 405, no remote mutation, concurrent revocation and no sensitive audit data. No test/build/deploy by development owner.

## Outbound MCP session lifecycle slice

E-MCP-01 now supports explicitly allowlisted one-use sessions for the pinned 2025-11-25 JSON response subset in addition to the existing stateless profile. `AGENTIC_COMPANY_MCP_STATEFUL_URLS` must be a bounded JSON array of exact approved HTTPS endpoints also present in `AGENTIC_COMPANY_APPROVED_MCP_URLS`; default empty. A fresh memory-only session performs initialize, initialized, catalog list and at most one exact empty-argument read. The session ID is bounded and header-safe; it is never shared across calls/workspaces, persisted, forwarded to another endpoint or added to model/receipt payloads. Version, response framing, IDs, catalog hash and live native target are checked before and after the read. Best-effort DELETE tears down only that session, with no retry or fallback. Existing native tool invocation/receipt owner remains authoritative. No SSE, pagination, downstream credential issuance, arbitrary arguments, generic remote writes or automatic transport switching. Reference https://modelcontextprotocol.io/specification/2025-11-25/basic/transports. Codex: preserve existing stateless regressions, use isolated fixture/approved real server for session lifecycle, changed/missing/invalid ID, version/capability mismatch, catalog drift, approval revoked, late result, timeout/404/no retry, teardown failure and cross-call isolation. Full transport matrix, downstream credential and conformance evidence remain open.

## Virtual MCP native-read gateway slice

E-MCP-03 now has an opt-in private JSON-only gateway `/api/service/workspaces/{workspace_id}/virtual-mcp/{server_name}` reusing the strict inbound framing and exact native service-grant authority. Operator configuration `AGENTIC_COMPANY_MCP_VIRTUAL_SERVERS` is a JSON list (default empty) of at most 32 objects with `workspace_id`, `name`, and 1–16 `bindings` of `alias`, `grant_id`. Duplicate aliases, grant IDs, or workspace/name combinations fail closed. Each request recomputes the permitted catalog; unavailable grants are filtered, selected capability calls revalidate their exact scope, all visible grants are revalidated before the response, and aliases namespace tools/resources/prompts. Existing service-audience and origin checks remain mandatory; persistent per-principal virtual limit is 60/minute in addition to the service limit. No remote execution, credential issuance, downstream calls, or shared session. Codex: verify duplicate/malformed config, namespace conflicts, revoked/wrong-principal grant filtering, wrong workspace, cursor-independent discovery, exact invocation and resources/prompts, concurrent revoke, rate limits, no network/credential disclosure, existing single-grant regressions. Remaining remote aggregation, downstream credential policy and real interoperability evidence are open. No tests/build/deploy run by the development owner.
