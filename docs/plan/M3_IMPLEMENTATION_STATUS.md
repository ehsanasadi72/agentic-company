# M3 implementation status

M3 contains 19 canonical cards. The implementation and acceptance ledgers remain separate.

| Card | Production implementation | Remaining |
| --- | --- | --- |
| ORG-04 | Invitation table and migration 0105, exact OIDC issuer/subject binding, finite single-use token, create/list/revoke/accept routes, current admin and atomic audit/membership transitions | API-unit, API-scope and PostgreSQL evidence |
| ORG-05 | Existing Workspace Administration invitation create/copy/revoke/history and standalone authenticated fragment landing; local mode explanation and session/permission handling | UX-17/UX-21 broader journeys and required evidence |

No email matching, external notification or identity-provider mutation is performed. Direct member grants supersede target invitations; issuer demotion/revocation permanently invalidates pending invitations. A used token cannot be accepted again. Secret recovery is deliberately unsupported: refresh history, revoke an unwanted pending invitation and explicitly create another. The share link places the token in a fragment; the recipient's landing keeps it only in tab memory, allows sign-in in a separate tab and requires explicit acceptance. The API requires the exact target identity, not merely possession of the link. Existing local access is unchanged.

Apply 0104 and 0105 in sequence, with matched API/worker deployment and current DB role grants. The invitation table is API-only. No tests, builds, deployments or validation were initiated. At the invitation-only checkpoint, M3 had 0/19 accepted, 2 in progress and 17 not started. The updated checkpoint below supersedes that count.

Implementation PR: [#39](https://github.com/ehsanasadi72/agentic-company/pull/39).

## 2026-12-03 development checkpoint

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
