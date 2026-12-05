# Codex M6 handoff

## Ownership and candidate

Development owner: source changes, review, Git/PR integration and documentation. Codex: all test, build, deployment, actual service/identity/browser/IDE conformance and evidence recording. No test/build/deploy or external protocol execution was performed by the development owner. Capture the exact integrated develop SHA before any verification; record immutable evidence only for actual supported scenarios. E-GATE-03 remains unaccepted. Do not treat 17/18 source coverage as acceptance or complete implementation.

## Integrated source profiles and verification matrix

| Cards | Source changes / relevant PRs | Required checks / still open |
| --- | --- | --- |
| E-REG-01, E-REG-03 | #69, #71: exact release registry and native unprotected candidate install | Version/ref integrity, reviewed release revocation, CAS, dependency graph impact, native scope, no activation. Broader publication and runtime activation remain open. |
| E-REG-02 | #69, #72: strict native archive, durable quarantine (0126), independent native import | Fresh/upgrade/guarded downgrade, API-only immutable grants, malformed/oversize/path collision/archive integrity, reviewer and stale revision, inert scripts/assets, no activation. Bounded Agent Skills ZIP compatibility added (0136); broader compatibility, retention and UI open. |
| E-MCP-01, E-MCP-02 | #73, #74: scoped inbound service reads, outbound one-use JSON sessions | Pinned 2025-11-25 client/IdP, framing, audience/scope/Origin, expiry/revocation, catalog drift, session separation, timeout/no retry and late result. Broader transports/OAuth discovery/downstream credentials open. |
| E-MCP-03, E-MCP-04 | #75, #78: filtered native virtual gateway and human staging proposal bridge | Alias conflict, bounded rates, current exact grants, independent native approval, stale/duplicate proposal and unknown-effect recovery. Remote aggregation and external MCP effect experiment open. |
| E-INT-01, E-INT-02 | #79: private A2A 0.3.0 status publication and peer observation, 0127 quarantine | Real two installations and separate audience service tokens, exact reviewed release/owner/task/context pins, peer card drift, wrong audience/issuer/subject, SSRF/redirect, revoked caller after exchange, bounded artifact quarantine and no false completion. New work admission/cancel and outbound work delegation open. |
| E-INT-03 | #80: exact native ACP v1 stdio proposal bridge | IDE client initialization/session/prompt, current human and Project/contract/Agent/checkout/worktree pin, source consent, native patch/QA proof, no shell/filesystem, local cancellation before network and honest late-cancel outcome. Full IDE lifecycle/remote cancellation open. |
| E-INT-04, E-INT-06 | #76: native AG-UI state observer, signed CloudEvents and approved static OpenAPI preview | Owner/scope/revocation/cursor/stream boundaries, signed replay/source/type, native dedup, exact reviewed URL and no dynamic ref or write. Full lifecycle and durable operation/outbox open. |
| E-INT-05, A-13 | #81: fixed native A2UI review and optional sandboxed MCP App | Exact surface/action, current independent native reviewer, forged approval and stale pin rejection; capability negotiation, session expiry/isolation, CSP/iframe and spoofed bridge, native separate confirmation, real supported client/browser. Multi-replica sessions and broader hosts open. |
| E-OPT-01/02 | #77: conditional optional protocol deferrals | Review concrete use-case prerequisites and decision document; do not enable federation/payment/workload identity automatically. Conditional sandbox proof requires explicit owner scope. |
| A-14 | #77 and follow-up inventories | Source vs actual conformance distinction, admin scope, stale catalog, no network/approval via probe. Wider actual conformance playground and redacted trace evidence open. |
| E-GATE-03 | Not started/accepted | Original prerequisite graph, exact protocol/version/transport matrix, real IdP and real client/peer evidence, exact scope/receipt checks. Gate must remain open until all required development and evidence are actually complete. |

Run the repository's existing exact-candidate plan/docs checks, API unit and scope suites, PostgreSQL migration/role checks, browser and protocol fixtures, then the explicitly authorized live peer/client/IdP scenarios. Preserve M0–M5 regression and acceptance requirements. Never provision credentials in Git, execute an unreviewed remote write or payment, or substitute source/fixture existence for real verification. Record failures, blocked prerequisites, exact command outcomes and source-bound evidence in the native ledgers. 

### Follow-up #82

Check migration 0128 and all API-only immutable table restrictions. Exercise reviewed exact OpenAPI import with native grant provenance and legacy grant compatibility, real approved read through existing Run/receipt path, current URL denial, exact request collision, signed CloudEvents ingress with atomic outbox insertion, configured consumer isolation and digest-bound operator acknowledgment. Verify rollback and no external effect or automatic delivery. Check reviewed routine/legacy registry reference projection. Real external event delivery and M6 acceptance remain open.

### Follow-up #86

Validate path-specific RFC 9728 metadata via deployed proxy, 401 challenge, origin/header spoofing, local/disabled profile denial, non-enumeration, unchanged service audience/scope/expiry and exact grant restrictions with a real IdP/client. Migration 0131: shared API-only session rows; test cross-replica initialize/read/delete, expiry and capacity concurrency, wrong reviewer/browser/proposal/deployment identity, changed app/protocol digest, no raw session token at rest, restricted SQL grants and legacy process-local session invalidation. Do not treat metadata or persisted sessions as live OAuth/host conformance.

### Agent Skills portability follow-up

Verify 0136 fresh/upgrade/downgrade guard and immutable DB roles; existing native package/receipt identity remains unchanged. Exercise explicit format selection and malformed native no-fallback; named directory/name match, strict YAML scalar and metadata types, aliases/tags/duplicates, metadata and archive bounds, symlink/path/case/file-directory conflicts, independent exact reviewer and stale revision, retained raw SHA/local manifest digest, normalized body preview, deterministic standard export/reimport, ignored assets/scripts and allowed-tools metadata, and no active runtime change. Test with actual compatible external fixtures; do not infer general interoperability from source. No tests/build/deploy performed by development owner.
