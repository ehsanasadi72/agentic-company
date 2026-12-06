# Codex Handoff — M0/M1/M2 implementation acceptance

Implementation branch: `feat/m2-run-04-native-decisions`
PR: [#54](https://github.com/ehsanasadi72/agentic-company/pull/54)
Base: `develop`
Implementation checkpoint at handoff: `95340a16348d50db5461f6fe53ae9d9ef1984c31`

## Ownership

The implementation owner performs code changes, architecture, Git, branch management, documentation and merges. Codex owns tests, builds, browser acceptance, database/migration validation and deployment. This handoff is not a request to change product code unless a failing acceptance check identifies a concrete defect.

## RUN-04 — Typed native decisions

- Validate migration 0108 on SQLite and PostgreSQL; verify upgrade and downgrade.
- Test strict version-1 final and input-required envelopes, duplicate JSON keys, malformed/unknown fields, bounds, credential-like fields, repeat limits and idempotent finalization.
- Verify final output references are resolved only from the current conversation's authorized Work Outputs and exact content hashes; missing/revoked/cross-workspace references must be withheld.
- Verify input-required turns remain visible as a saved waiting reason.
- Verify reference-grounded responses and ordinary text compatibility.
- Verify model-worker SELECT/INSERT only and UPDATE/DELETE denied on `native_decisions`.
- Report the remaining task/task-version linkage gap; do not fabricate it.

## RUN-05 — Safe-boundary pause/cancel

- Validate migration 0109 and the paused Run-state constraint on SQLite/PostgreSQL.
- Test queued claim vs pause/cancel races under PostgreSQL locking.
- Test stop requested during an in-flight provider call: final response may complete; ambiguous send must remain unknown.
- Test stop before native tool execution and between tool result and next provider-call fence.
- Test worker restart/recovery with pause/cancel intent and recorded/not-sent/unknown call states.
- Verify known usage settles once, unknown reservations remain reconcilable, and paused/cancelled turns do not masquerade as completed assistant responses.
- Verify authorized pause/cancel routes and responsive UI state.

## M0/M1 acceptance

- Run the exact plan/docs gates and existing API-unit/API-scope/browser/visual gates recorded in `docs/plan/IMPLEMENTATION_STATUS.md`, `docs/acceptance/gate-00.md`, and the M1 acceptance docs.
- Use identical fixtures at 1366x768 and 390/320px, both themes, keyboard paths, archived/role states and populated/failure views.
- M0/M1 coding is reported complete in the implementation ledger; acceptance must still be backed by exact-head evidence.

## Required reporting

For each command, record exact commit SHA, command, environment, test count, passed/failed/skipped counts and artifact/evidence references. For DB gates, record engine/version, migration head and role privilege assertions. Do not mark any card Done based only on source inspection. Do not deploy unless the owner explicitly requests deployment.


## RUN-06 — Resume acceptance

- Validate migration 0110 upgrade/downgrade on SQLite and PostgreSQL, including dependent SQLite views and the scoped self-FK.
- Test pause before first call, after a completed read, after a pending tool proposal, and after a provider call is proven not sent. Verify a trailing `not_sent` call is resumable and an `unknown` send is not.
- Verify exact call ordering, usage-step/token parity, deterministic tool receipt keys, result hashes, context manifest hashes and parent checkpoint hash.
- Test resume creates a new reservation/Run, does not overwrite the paused parent, links only the same conversation turn, and rejects duplicate/stale/cross-workspace resume intents.
- Test current grant versions, expiry, revocation, project membership, selected references, attachments, skills, profile, price/capacity, reservation, and model-call limits. Any changed pin must fail closed with `RESUME_REVIEW_REQUIRED`.
- Test worker restart and concurrent pause/resume/claim on PostgreSQL; verify no duplicate provider/tool execution.

## RUN-07 — Model preset acceptance

- Validate migration 0111 and profile capability defaults on SQLite/PostgreSQL.
- Configure per-agent economy/balanced/vision/tool_use/structured_output presets only against enabled profiles and current enabled connections.
- Verify vision/tool/structured-output presets reject profiles without the corresponding operator-declared capability; disabled or stale profile/connection/preset versions must never silently fall back.
- Verify readiness returns an actionable blocker, the start request must echo the quoted preset version, and a preset change invalidates the quote.
- Verify selected profile, preset key/version, capability snapshot, price revision, capacity revision and currency are pinned through preparation and dispatch. A profile switch after claim must be rejected.
- Verify the provider-reported model identity matches the configured model ID; mismatch remains withheld/unknown according to the existing egress contract.
- Confirm the economy preset uses only its explicitly mapped enabled compatible profile and confirmed price/capacity; do not scrape live prices or alter full-context token accounting.

## Offline DEL-03 / DEL-04 / DEL-06 — partial implementation acceptance (2026-12-03)

Source commit `3c420c544d9d28a0ade1a49dec92d7505cf29d44` on `feat/m2-offline-delivery`. Use the actual integrated source tree and record its exact commit and tree hashes when running acceptance. Do not close cards based on this document alone.

- Verify legacy advisory dependencies, explicit typed edges, duplicate/unknown edge declarations, approved-plan hash/contract revision mismatch, wrong workspace/project/mission, stale Task generation, stale or unreviewed document version, revoked source access and missing graph edges. Check both task list/detail and manual start. A functional-QA requirement must reject advisory/static-only evidence.
- Verify actorless dispatcher reads remain least privilege and fail closed for new typed dependencies; manual start requires current authenticated authorization. Check queued owner/specialist mismatch, stopped/changed mission state, duplicate claims, concurrency and graph locks on PostgreSQL. Full reviewed automatic-wave execution remains future development, not a passed gate.
- Verify QA current proof against trusted receipt ingestion: changed source/patch/static QA/test revision/recipe/snapshot/image/owner pins, changed receipt/hash, invalid counters, mismatched run/signer, missing or self-review, and job-state mismatch. Exercise independent human review and current delivery/UI state; ensure no release-ready or task-done promotion from functional PASS alone. Include Docker runner isolation and API-scope evidence where relevant.
- Run the repository's documented migration, role-scope, API-unit/API-scope, PostgreSQL and browser acceptance for the integrated M2 source; regenerate the derived TASKS view through the normal Codex workflow. Review historical projections for stale evidence and complete remaining implementation before accepting DEL cards or GATE-02.
- The implementation owner did not run tests, builds, deployments or plan validators. Do not mark any card done without actual evidence according to the existing evidence schema.

## Integrated development candidate — additional acceptance scope

- Verify ORM/migration parity for continuation parent/checkpoint and tool-call checkpoint columns; exercise both database engines and ensure the worker may update only the necessary stop/receipt fields, never continuation lineage or preset configuration.
- Exercise two concurrent allowed advisory dispatches, third queued, terminal slot release, unknown/missing linked Run retaining a slot, simultaneous graph locks and independent Missions. Ensure every approved dependency remains required and contract-bound graph additions fail closed.
- Review native role-template preview/setup, repeat application, changed profile/mapping, unauthorized operator and absence of implicit live model/authority provisioning.
- Run M0/M1 acceptance against the exact integrated head, not an earlier branch. M2 still requires the implementation work listed in M2_IMPLEMENTATION_STATUS.md; do not close GATE-02 or mark a card accepted based only on integration.

## Latest combined source checkpoint — a09022acd4c85be37da9b8aacf1ce8451574a85a

Codex should use the current develop integration candidate from PR #55. Preserve prior evidence and record exact accepted commit/tree. In addition to earlier checks:

- Validate stale QA generation, stale receipt/review, current-vs-historical projections across inbox/detail/criterion views and denial of review with stale proof.
- Exercise criterion coverage, check identity, current approved contract, current actor/viewer authority and request replay. Verify old evidence cannot become current success after source changes.
- Exercise delegation under changed contract, mismatched parent/child scope, non-inheritable Project link, depth limit, stale advisory receipt, and legacy unbound return digest compatibility. Verify interactions and advisory role column grants on PostgreSQL; no private document content read or authority write.
- M2/M3 are incomplete. Do not mark accepted from this handoff. No tests/builds/deployment were run by implementation owner.

## PR #56 source checkpoint — a041d68ead457ee44b24d2d545cb41e55d664f27

- Verify migration 0118 upgrade/downgrade on SQLite/PostgreSQL and exact restricted advisory claim-function replacement, least-privilege column grants, legacy no-packet compatibility, canonical handoff hash, current contract/plan/Project/attempt, missing/revoked/changed prerequisite proofs, bounded context and recovery/inspection. Confirm old or mismatched context cannot send; malformed packet and failed claim remain fail-closed.
- Verify recorded continuation lineage current owner/Project scopes, cross-turn parent IDs, missing/cyclic/branched links, state/version, incomplete event history, exact costs and permissions refresh. Browser acceptance through existing Run details; no replay, reproduction or unsupported resume.
- Verify each explicit version-1 read harness quote/manifest digest and persisted pin, per-call token and step ceilings, tool allow-set, grant expiry/version/count, mismatched quote and resume, current price/capacity/project/workspace budget, unchanged legacy manifest hashes and current Worker revalidation. Verify no implied writes, delegation or review bypass. Exercise selector and rejection/refresh UI.
- Record exact source commit/tree, gates and executed/failed/skipped counts. No test/build/deploy/CI run by implementation owner. Do not close GATE-02 or mark M2 done; native Workbench bridge and remaining implementation gaps are not acceptance-only work.

## PR #57 source checkpoint — 3b8f9d688288b9c0de700dfd3c3daf944ffcdaca

- Verify native source eligibility, full source preview and exact SHA/revision binding, no private source disclosure to shared readers, current scope/permission and revoked source denial, cursor actor/scope binding, idempotency/replay conflicts and independent review decision/history.
- Exercise Mission/Task document creation, private/workspace consent, preview/download, exact deep links and session/access refresh; ensure content and review cannot be applied to a different revision. Record actual browser/API/PostgreSQL results.
- Verify corrected continuation call sequence, availability, harness profile and current request key with real recorded resume lineage. No new replay or multi-resume authority.
- No tests/build/deployment were executed by the implementation owner. Remaining development is not acceptance-only work.

## PR #59 — DEL-05 exact delivery and recursive return verification

Source checkpoint: `4bfffa059e72e4490775a68d1e0e1bbec3f2f733` ([PR #59](https://github.com/ehsanasadi72/agentic-company/pull/59)).

- Verify valid existing delivered consultation and receipt flows, including unchanged historical receipt digests; reject missing/non-delivered links, evidence from another Task under the same owner/Mission, self-consultation, and cross-scope references.
- Exercise one-, two-, and three-hop valid chains; stale/missing/tampered descendant receipts, changed descendant review/contract, pending descendants, malformed/cyclic lineage and over-depth attempts must block ancestor review/continuation. Verify interaction and advisory workers and API share the current verification path.
- Apply updated PostgreSQL grants with the normal deployment role-provisioning procedure before starting the changed interaction worker. Verify SELECT on precisely the six granted columns; deny unrestricted read, private metadata and writes. Verify role startup policy and existing workers. No schema migration.
- Run regression/acceptance in Codex and append actual evidence. Do not mark DEL-05 accepted solely from this source change; typed-document returns and native authorization are not implemented by this PR.

## PR #63 — Work/Assistant/Mission and exact-review continuity

Source `e909321b0c4f246d3cb2597fa8cd109b8dd84ca5`. Verify UX-08/11/12/13/14/16 on existing reference fixtures, 1366x768 and 390/320 px, both themes, keyboard and role/archive states. Exercise second-page List/Board/Attention task return, filter/chip synchronization, missing ID, bounded restore, focus/scroll, access expiry and same-id retry/unknown create outcome, draft protection and cancel. Check Assistant saved request vs specialist/private notes vs native reference result, long transcript and attachments. Verify Mission anchor navigation and missing Mission no substitution. Review old and current plan/patch/task/execution links; stale link cannot submit until opening the current version. Secured execution review requires exact execution ID/control version/evidence SHA; reject partial or stale pins, changed plan, mismatched evidence and concurrent decisions. Legacy Local review payload remains compatible. Confirm plan/advice/byte evidence never imply functional QA or release. No tests, builds or visual checks were performed by the implementation owner.

## PR #68 — Native Workbench job bridge

Source `8b8f71c6ca364443871545049fa6cfad7e601e44`. Validate migration 0125, scoped FKs, append-only PostgreSQL API grants and no new model/runner DB or Docker permission. Verify grant creation with exact workspace-visible UTF-8 artifact, fixed capability/image, configured public key and finite quota; reject foreign/private/revoked/changed source, disabled Agent, test or Project Run, unready Run, expired grant, missing image/key. Exercise owner-scoped queue/replay, changed payload conflict, quota concurrency, archive and role/session changes. Build the separately reviewed existing terminal/browser profiles and operate the runner only on disposable fixtures. Check exact reviewed bundle, local attempt deduplication, interrupted/unknown receipt, missing image, exit/cleanup, signed receipt rejection on scope/key/hash/byte mismatch, terminal metadata recomputation and PNG framing/viewport, exact result replay/conflict, source/grant revocation hiding bundle/result/download. Check the contextual Run UI and no fake model call/functional QA. No tests, builds, migration execution, runner commands or deployment were performed by the source pass. Broader automatic tool invocation remains unimplemented; record actual evidence only.

## PR #107 — exact call provenance and continuation

Use the merged develop revision. Regress the full native conversation send/receipt path with exact proposal IDs, normalized argument hashes, linked receipt order, prior prefix preservation, missing/unlinked legacy evidence, cross-scope rejection, budget/stop handling and actual paused-parent Turn relink. Verify trailing not-sent fence recovery; changed scope, expired or revoked grants, increased allowance and stale/missing checkpoint must fail closed. No migration. See [current parallel assignment](CODEX_PARALLEL_20261206.md); earlier Codex receipts remain historical, not evidence for the changed source. No tests, builds or deployment executed by development owner.

## PR #109 follow-up

Use [CODEX_PR109_HANDOFF.md](CODEX_PR109_HANDOFF.md) for precise document attachment, typed return, PostgreSQL, role and UI regressions. Validate the actual merged develop tree, not the earlier CI checkpoint. Five cards remain in progress; automatic Task-origin admission and automatic model consumption of typed returns remain development gaps.
