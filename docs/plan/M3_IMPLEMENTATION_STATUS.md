# M3 implementation status

M3 contains 19 canonical cards. The implementation and acceptance ledgers remain separate.

| Card | Production implementation | Remaining |
| --- | --- | --- |
| ORG-04 | Invitation table and migration 0105, exact OIDC issuer/subject binding, finite single-use token, create/list/revoke/accept routes, current admin and atomic audit/membership transitions | Accepted API-unit, API-scope and restricted PostgreSQL |
| ORG-05 | Existing Workspace Administration invitation create/copy/revoke/history and standalone authenticated fragment landing; local mode explanation and session/permission handling | UX-17/UX-21 broader journeys and required evidence |

No email matching, external notification or identity-provider mutation is performed. Direct member grants supersede target invitations; issuer demotion/revocation permanently invalidates pending invitations. A used token cannot be accepted again. Secret recovery is deliberately unsupported: refresh history, revoke an unwanted pending invitation and explicitly create another. The share link places the token in a fragment; the recipient's landing keeps it only in tab memory, allows sign-in in a separate tab and requires explicit acceptance. The API requires the exact target identity, not merely possession of the link. Existing local access is unchanged.

Apply 0104 and 0105 in sequence, with matched API/worker deployment and current DB role grants. The invitation table is API-only. No tests, builds, deployments or validation were initiated. At the invitation-only checkpoint, M3 had 0/19 accepted, 2 in progress and 17 not started. The updated checkpoint below supersedes that count.

Implementation PR: [#39](https://github.com/ehsanasadi72/agentic-company/pull/39).

## 2026-12-03 initial development checkpoint (historical)

- Base: `07b73469bec07a350719c38d5da3618d2eab538b` (develop).
- Code head: `9ba11361e6144f37f18d5c189cc4c4a642cad8b8`; branch `feat/m3-team-identity`; [draft PR #55](https://github.com/ehsanasadi72/agentic-company/pull/55).
- Canonical cards: **19**. Accepted: **0**. In progress: **15** (13 newly started, 2 previously started). Explicitly not started: **2**. Untracked: **2**. These counts do not measure code completion.
- The user requested M3 development while M2 remains open. This branch is a development checkpoint, not a bypass of dependency or acceptance gates.

| Card | Actual implementation and remaining scope |
| --- | --- |
| GATE-03 | Not started; dependent on GATE-02 and accepted M3 receipts. |
| UX-18 | Agent Studio configuration and one-shot test UI with version and cost confirmation. Full editing/readiness and result-inspection coverage pending. |
| UX-22 | Not started; final UX integration and verification pending. |
| KNW-01 | Retrieval benchmark v2 fixture and runner cover exact identifiers, paraphrases, multiple sources, revocation and stale citation replay; authorized hits only. No benchmark was executed; quality improvements and evidence remain open. |
| KNW-02 | Version-checked file replacement through queued import, bounded per-owner/workspace capacity, atomic revision/index publication, failed replacement preserves prior source. Migration 0113; concurrency and failure evidence pending. |
| KNW-03 | Bounded authorized discovery across Work Tasks, current Knowledge and delivered documents. Scope-before-limit improvements, exhaustive pagination and navigation coverage remain open. |
| ORG-02 | Scoped append-only human Task discussion, version guards, request replay and authorized artifact references. Migration 0112; API-only write boundary. Scope and concurrency evidence pending. |
| ORG-03 | Discussion UI for manual and mission Tasks, cursor pagination, author-only revisions and tombstones, in-memory drafts cleared on access changes. Browser/access evidence pending. |
| ORG-04 | Existing invitation backend, PR #39; acceptance pending. |
| ORG-05 | Existing invitation UI, PR #39; acceptance pending. |
| ORG-06 | Private one-shot synthetic Agent test conversation pinned to exact profile version, explicit quote and output bound, no tool grants or project context. Migration 0114. Real provider and source-isolation evidence pending. |
| UX-17 | Team readiness/capabilities and manual work entry, human discussion integration. Remaining full team setup and handoff journeys pending. |
| UX-19 | Version-bound source replacement UI and import lifecycle, safer visibility defaults and draft resets. Full search/source navigation and visual acceptance pending. |
| UX-20 | Distinguish active/latest skill revisions and reset memory view on permission/session changes. Remaining full knowledge/skill/memory journeys pending. |
| UX-21 | Settings navigation and identity mapping preview, explicit MCP discovery-only status. Full organization/identity/admin journeys pending. |
| E-IDN-01 | Optional isolated Keycloak fixture generator, compose and compatibility matrix. Requires explicitly selected digest and real OIDC evidence; no fixture was launched. |
| E-IDN-02 | Admin-only deterministic non-authoritative mapping preview with exact issuer, groups/client roles, deny/conflict semantics and proposal digest. No persisted reviewed rule, automatic membership grant or reconciliation; authoritative implementation open. |
| E-IDN-03 | Not started; bounded revocation and revalidation across sessions, streams and queued work remain open. |
| E-IDN-04 | Not started; distinct scoped service/workload identity and delegation remain open. |

Do not treat the synthetic identity preview as authorization, the retrieval fixture as benchmark evidence, or the synthetic Agent session as an observed live provider result. No tests, builds, deployments, acceptance or real IdP sessions were run. The PR remains draft while the remaining implementation and dependency gates are open.

## 2026-12-03 identity and discovery checkpoint (current)

- Code head: `da9ad5da0444fbc53ae770cd0a6e02cc1b8c4f0c`; branch `feat/m3-team-identity`; [draft PR #55](https://github.com/ehsanasadi72/agentic-company/pull/55).
- Canonical cards: **19**. Accepted: **0**. In progress: **17**. Not started: **2** (GATE-03 and UX-22). Untracked: **0**. All 17 non-gate development cards have received implementation work or have prior implementation history; this does not assert completion of each card.
- New migrations 0115 and 0116 follow 0114. Apply only during the separate Codex verification/deployment workflow.

| Card | Current development evidence and outstanding boundary |
| --- | --- |
| KNW-03 | Scope-filtered Work Task and delivered-document search before candidate limits; query/actor/workspace/category-bound cursors; independent pages; bounded Knowledge results and explicit partial status. Exhaustive Knowledge discovery and full navigation acceptance remain open. |
| ORG-02 | Scoped append-only human Task discussion, replay/version guards, authorized artifact references, migration 0112, serialized membership/write guards and managed Viewer GET-only compatibility. API/worker least privilege and concurrency evidence pending. |
| ORG-03 | Discussion UI for manual and mission Tasks, cursor pagination, author-only revisions and tombstones, in-memory drafts cleared on access changes; read-only managed access. Browser/access evidence pending. |
| UX-19 | Version-bound source replacement UI and import lifecycle, safer visibility defaults and draft resets, with captured request IDs and session-context fencing across upload and queue stages. Full navigation and visual acceptance pending. |
| UX-21 | Settings includes reviewed versioned managed mapping activation, managed lease/revocation controls, separately scoped service grant management and access/audit status. Full organization/identity/admin journeys and privileged managed roles remain open. |
| E-IDN-02 | Exact issuer and reviewed mapping revision/digest, verified login claim reconciliation, deterministic deny/conflict/missing-family failure, separate manual grants, managed Viewer-only authorization and administration. Managed editor/reviewer/admin and Worker authority remain deliberately disabled. |
| E-IDN-03 | Browser-only managed leases capped at 180 seconds from verified token iat; current policy revision, block version, browser session, issuer and conflict guards; local explicit revocation; UI access recheck every 15 seconds and lease expiry. No active directory refresh/verified IdP events; long-lived streams and queued Worker/delegated work revocation remain open. No observed SLA. |
| E-IDN-04 | Separate optional service audience, signed service marker and exact client/subject; 300-second max token lifetime; explicit expiring versioned read grant, replay-safe administration/revocation, resource-scoped metadata endpoints, audited reads, current issuer/audience/scope revalidation and non-issuing credential-intent authority. No downstream token minting/exchange or native Worker execution integration. |

Other card descriptions in the historical checkpoint remain unchanged. No tests, builds, deployments, CI reruns, live IdP sessions, provider calls or acceptance evidence were produced by the implementation owner. The PR remains draft and develop remains unchanged. The configured freshness/expiry targets are implementation limits, not measured revocation SLAs. The managed Viewer-only and service metadata-only restrictions are conservative implementation decisions, not a claim that the full M3 identity architecture is complete.

## 2026-12-03 — signed provider logout and combined development integration

- `920a03835d6614ecaacff632076914bde9dcf3b4`: optional back-channel logout endpoint validates signed OIDC events and exact client audience, binds browser sessions to provider sid/iat and records durable logout fences. Login/logout serialize; matching browser sessions and managed leases are revoked. Migration 0117. Feature defaults off; legacy unbound browser sessions cannot be used when enabled.
- Combined source checkpoint `a09022acd4c85be37da9b8aacf1ce8451574a85a` includes M2 evidence and delegation fixes. PR #55 targets develop as a development checkpoint, not a release. This supersedes historical draft-only integration notes above.
- E-IDN-03 remains in progress: active directory refresh, privileged managed roles, stream and queued native execution revocation are not delivered by browser logout alone. E-IDN-04 still lacks actual downstream credentials and native workload integration; remaining UX/search coverage is incomplete.
- M3: 17 in progress, 2 not started (GATE-03 and UX-22), 0 accepted. Development coverage 89.5%, not code completion. No live IdP or Codex acceptance evidence.

## 2026-12-03 — managed delivery and Agent Studio inspection (PR #56)

Source checkpoint `a041d68ead457ee44b24d2d545cb41e55d664f27`; implementation `4e72810d19e2e6e8a0a7c1818d9862414e2e5e98`; [PR #56](https://github.com/ehsanasadi72/agentic-company/pull/56).

- E-IDN-03: exact managed browser session, current mapping/lease and role-source are checked at the response boundary and before each outgoing body chunk. Denial before headers returns an error; denial after headers terminates delivery. Already transmitted bytes cannot be recalled. No directory refresh or privileged managed Worker role is enabled; no queued/native workload revocation or live revocation SLA is claimed.
- ORG-06 / UX-18: the existing version-bound synthetic test can inspect the exact recorded private Turn and Run, response, state, usage, reservation and context/skill/call metadata. Inspection never dispatches, retries or releases reservation; changed state requires a refresh. Session and permission generation clears stale result views. Wider Agent Studio journeys and acceptance remain open.
- M3 ledger: 0 accepted, 17 in progress, 2 not started (89.5% coverage, not finished coding). Privileged roles, active directory refresh, scoped credential broker/native workload execution and remaining UX are outstanding. UX-22/GATE-03 stay open. No tests/build/deployment/live IdP/acceptance performed.

## 2026-12-03 — Document discovery navigation (PR #57)

KNW-03 now links exact authorized document results to their Mission/Task document view instead of immediate download. Current document scope and content identity are checked again at the destination. Privileged role, directory refresh, workload revocation, credential issuance and remaining UX remain open. No new acceptance evidence.

## 2026-12-03 — Ranked Knowledge pagination (PR #58)

Source commit `045bbe5f2bc2ef735d273a0c1a10f76040800140`; [PR #58](https://github.com/ehsanasadi72/agentic-company/pull/58). KNW-03 now pages the existing exact-first, lexical and conceptual ranked result set in Work search without expanding model-context or independent search limits. Each page contains at most 20 current verified citations. The cursor is bound to the workspace, actor, query, result kind and exact source claim; revoked, changed or unavailable anchors require refresh. The existing 1,000 candidate-chunk ceiling remains; no global totals, frozen snapshot or unrestricted search is claimed. Task, Knowledge and document cursors are independent. No new schema or authority is introduced. KNW-03 remains in_progress; no acceptance or milestone completion is claimed. Remaining identity, integration and UX work is unchanged.


## December 6 parallel validation

ORG-02 and ORG-04 passed their scoped API and restricted PostgreSQL gates. The acceptance covers discussion ownership, current Project authority, idempotency, append-only role permissions and invitation identity, expiry, revocation and races. The browser check also preserved a valid draft after an attachment error and confirmed its successful persistence on desktop and mobile. [Exact acceptance](../acceptance/parallel-20261206.md)
