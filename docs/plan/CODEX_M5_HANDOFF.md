# Codex M5 validation handoff

Source checkpoint `69baa60af83e3bc8d4f40da6ae0d3dc173b2dbda`, [PR #60](https://github.com/ehsanasadi72/agentic-company/pull/60). Run against the exact integrated develop SHA/tree. The implementation owner has not executed tests, build, migration, CI, deployment or visual checks.

## Migration and database roles

- Stop older API writers before applying 0119. Verify empty and populated SQLite/PostgreSQL upgrade, preserving only each actual current Agent generation (including version >1), canonical NFC digest, unknown author for baseline and current recorded timestamp. Validate malformed/oversize existing rows fail redacted; review actual data before migration. Downgrade must refuse data loss. For pre-existing Local create-all installations, verify explicit unrecorded state and first edit baseline capture.
- Apply current role grants after migrations. API has SELECT/INSERT but no UPDATE/DELETE on immutable Agent revisions; isolated worker roles have no new grant. Verify process-role policy and no cross-Workspace FK substitution.

## Native API

- Exercise direct Agent create/edit, stale CAS conflict, duplicate name, atomic rollback, template creation/upgrade, repeat application, old revision retention, same-version tamper, current-profile mismatch, cross-Workspace and current access denial. Verify SQLite concurrent writers and PostgreSQL row locking.
- Verify typed refs and canonical payload exactly bind Workspace/Agent/version, stored UUID and SHA. Cover Unicode NFC, duplicate JSON keys, oversize and malformed values, unsupported schema, current/unknown history and bounded pagination. No model connection, tool grant, Knowledge policy, secret or private runtime record enters history.
- Verify existing Skill activation compatibility, rejected/corrupt/cross-Workspace refs, exact compare of active/inactive/pending valid manifests, current resolution of unavailable or deactivated Skill. Reading a historical revision must not grant execution or change active pointers.
- Confirm current role/archived state and normal route policies; record tests and source-bound receipts for E-VER-01/02/03. Do not claim E-VER-04 (admission lock), native commit/MR/release or activation.

## Browser

- Agent Detail History and Skill Builder contextual exact comparisons; keyboard navigation, empty/error/loading/forbidden states, paginated history, exact selected version/hash, compare and live-not-historical dependency label. Verify Workspace/resource/permission/session changes clear in-flight and visible results. Review at target desktop and narrow widths in both themes; no broad redesign authorized.
- Run required Web build, browser and PostgreSQL acceptance in the Codex workflow. Report actual executed/pass/fail/skip counts, exact source revision and evidence artifacts; never use skipped checks or a static screenshot as acceptance.

No phase gate may close from this source checkpoint alone.

## PR #61 — native configuration repository and change review

Source checkpoint `95b4b8e2592a71e3b431034d350f175a486794df`, [PR #61](https://github.com/ehsanasadi72/agentic-company/pull/61). Run existing migration/role and web acceptance checks against the merged develop revision. Verify 0119 → 0120 → 0121 on clean and populated SQLite/PostgreSQL and nonempty downgrade refusal; scoped foreign-key constraints, append-only/API column grants, no worker access, rollback on failure. Exercise initialization, exact Agent+Skill trees, missing or rejected Skill, invalid digest/private/foreign revision, duplicate refs, bounded sizes, stale generation and same-id replay with changed actor/payload. Verify branch creation/history, immutable hashes and parent ancestry, two divergent nonconflicting branches and same-path conflicts, dependency blocker, already-merged source rejection, stale review after source/target movement, self-review denial in OIDC, Local confirmation labeling, reviewer revocation, protected direct commit denial, concurrent merge and transaction rollback. Browser: Settings normal/empty/archived/read-only/edit/review states, recent exact refs, CAS conflict, explicit review/merge, reload and permission/session invalidation, responsive/keyboard accessibility. Confirm no merge changes live Agent/Skill configuration, grants, credentials, runs or activation. Record actual observed evidence only. Additional resource adapters, release/rollback and independent publisher policy are not implemented here.

## PR #64 — Release, portability and native configuration pins

Source `9c31ca6f73d8e57313c5559d62866ccec2526b6e`. Apply and validate migration 0123 and API role grants. Check exact admission provenance, same-request replay, selected skills and changed generations; legacy rows must remain unpinned and owner inspection scoped. Verify routine and blueprint references, missing/foreign dependencies, canonical tree compatibility, import tampering, duplicate keys/paths, stale branch CAS, protected branch denial. Verify independent review and revocation before release/channel selection, tag immutability, stale generation and replay, restoration of earlier validation candidate without any runtime/domain mutation. Exercise Settings controls with permission refresh, archived workspace, invalid manifest and conflicts. Keep external Git transport, actual runtime release activation, remaining adapter kinds and evaluation gates open. Tests/build/deployment are Codex-owned.

## PR #67 — Offline Git bridge

Source `2842e227b59bfa790311062354f37af4c0c29840`. Verify actual Git bare SHA-1 and SHA-256 repositories, empty ref export, fast-forward CAS, diverged head, exact full SHA import, invalid mode/extra path/symlink/submodule, oversized and corrupted object proof, canonical JSON/hash, wrong workspace or missing dependency, stale native branch CAS, protected branch denial, exact request replay, normal reviewed merge and no live activation. Validate the existing reference-only import compatibility. See [guide](CONFIG_GIT_BRIDGE.md). No Git commands from this new application bridge, tests, builds or deployment were executed by the source pass.
