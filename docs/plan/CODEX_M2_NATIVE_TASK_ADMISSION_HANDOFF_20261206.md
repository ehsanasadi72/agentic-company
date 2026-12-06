# M2 — Task-native admission and execution handoff

Date: 2026-12-06. Production implementation only; no tests, builds, migration execution, deployment, or acceptance were performed by the source owner.

Base: `33213dae5ce253d6067730d6b6fe2159bf1d1196`. Branch: `feat/m2-native-task-admission`. Source checkpoint before documentation: `b639bcb9c03c1fd88ae3e8638d9d18daec3d052b`. Integrate the exact current develop descendant for validation.

## Delivered production scope

- Explicit native execution quote and confirmation for an independent Task or a single-hop accepted delegated leaf. An approved Mission plan and reviewed contract, exact Task/attempt/version, assigned Agent, caller authority, current coverage, budget, price/capacity, model and skill pins are required. The scope is deliberately text-only, without tools, external effects, Project context, dependencies, other active work, or delegated child evidence inputs. A quote does not reserve or invoke a provider.
- Scoped API under `/api/workspaces/{wid}/missions/{mid}/tasks/{tid}/native-run`: POST `/quote`, POST admission, GET status, POST `/rework`. Confirmation uses the exact server quote and explicit request identity; the same request is replayed rather than admitted again. Admission transitions the Task into the exact active attempt and creates the ordinary private native conversation, turn, priced Run, reservation and immutable Task-native admission record atomically.
- Migration `0140_task_native_admissions` follows 0139. Durable Task-native admission identities, scoped foreign keys and uniqueness constraints; restricted PostgreSQL worker uses a scoped boolean current-authority function, not unrestricted Task or document access. Apply the normal migration and role provisioning procedure before validating worker execution. Verify API admission records are immutable and unrelated workers cannot read/mutate them or execute the restricted function.
- Existing native worker checks live Task scope before claim, before provider send and before publishing the response. A changed scope blocks an unclaimed/unsent Run with its exact reservation released; a known provider result is charged according to actual recorded usage even if the response is withheld. Unknown outcomes are not replayed. Ordinary chat preparation/replay/resume cannot bypass Task-native admission. Task-native pause is deliberately unsupported; exact cancellation remains available.
- Explicit rework only for a known, settled terminal Run with the exact current Task and attempt, explicit feedback, bounded attempt count and no existing document. A fresh quote and confirmation are required. Rework is not automatic retry or same-Run continuation.
- Owner-scoped status and Run inspection show exact native admission provenance. Explicit attachment must match the admitted Task; no cross-Task or non-exact attachment. Task completion, output review and QA remain separate decisions.
- Existing MissionTaskBoard detail includes native status, quote, explicit confirmation, stable request identity, exact conversation link, refresh and rework controls. The approved visual direction is unchanged.

## Codex validation assignment

Use normal API/UI and actual file-backed SQLite plus restricted PostgreSQL. Preserve the existing failing reproductions and historical evidence, including #120/#121/#124, and reconcile with parallel validation PRs #117/#123. Do not mark an acceptance card solely because production source has landed.

1. Clean upgrade from 0139, verify migration head and metadata/constraints. Provision normal roles; validate permitted API insert/select and immutable records, restricted model-worker current-authority query, and unrelated worker denial. Test fresh and upgraded databases and normal local bootstrap.
2. Quote without provider call/reservation; positive independent Task and accepted single-hop delegated leaf. Compare exact quote, plan/contract coverage, agent version, prompt provenance and cost in the resulting native Run. Verify one attempt, one conversation, one turn, one reservation and one admission under identical and concurrent retry. Reject mismatched identities and quote changes.
3. Reject foreign workspace/mission/task/actor, unapproved or stale plan/contract, changed agent or task/parent version, missing coverage, unaccepted/revoked delegation, incompatible ownership, dependencies, Project scope and competing work. Reject invalid capabilities, excess output bounds and unsupported tools/references/attachments. Confirm no raw source-reference contents are exposed to the model.
4. Force revocation/staleness before claim, after claim before send and after a known provider response. Verify no provider send for unsent work, exact once-only reservation settlement, withheld response when appropriate, and no authority bypass from ordinary chat routes, preparation or retry. Verify unknown result remains held and no automatic new admission.
5. Verify native attachment rejects the wrong Task/attempt, unrelated output and stale versions; valid exact output records immutable Task-native provenance and still requires independent review. Preserve legacy non-Task-native attachment behavior.
6. Verify explicit rework after a known settled terminal Run, mandatory feedback, maximum attempts, rejection for unknown/paused/unsettled Runs or existing documents, and new confirmation before the next attempt. Verify Task-native pause is denied and normal cancellation/ordinary chat lifecycle regressions remain intact.
7. Browser: exact task detail status, quote, checkbox confirmation, double-click/network uncertainty replay, stale quote error, read-only permissions, conversation link, rework, refresh. Do not report this as design reapproval.
8. Execute the full relevant regression matrix, role checks and CI on the integrated exact SHA. Record commands, counts including skips, source hashes and artifacts in Git; reconcile plan/README/CHANGELOG/roadmap and the canonical ledgers, with source-write ownership distinguished from test/acceptance ownership.

## Remaining source and acceptance boundaries

This is a bounded implementation slice, not complete M2 or all-phase development. General typed DAG execution, reviewed child outputs as actual model context, mixed evidence, Project-native Task admission, Task-specific resume/input-resolution, broader autonomous scheduling and additional source work in other milestones remain open. No automatic task completion, independent QA acceptance, general multi-agent authority or release is claimed.

The last recorded canonical state at the base was 29/171 accepted (17.0%) and 155/171 started or accepted (90.6%). These are not percentages of completed source implementation. Leave canonical acceptance unchanged until Codex validates and reconciles the exact integrated tree.

## Executed smoke and acceptance follow-up

The integrated `f28c372` test source verified independent and delegated leaf quotes, exact concurrent replay, blocked ordinary pause/start, pre-claim Task-version drift, real restricted worker authority, one-send accounting and exact native attachment. The built Work page passed document/return compatibility. Remaining UI interaction, Task rework, Project scope and typed downstream delivery checks stay open. [Executed evidence](../acceptance/native-lifecycle-20261206.md).
