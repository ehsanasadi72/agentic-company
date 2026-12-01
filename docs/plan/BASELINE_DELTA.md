# FND-01: execution baseline and incoming changes

## Current integration note (2026-12-01)

This FND-01 delta is a historical checkpoint, not the current branch topology. The cumulative native candidate f78b146 was promoted into develop, the design reference a91815f was retained as merge ancestry, and the updated published-alpha main history is now also an ancestor of develop. The current development integration point is the latest develop branch head; start new work there, not from the historical recovery/native branch names below. The legacy feature/design refs are fast-forwarded to the consolidated develop commit and carry no unique work.

The original source table and evidence below remain unchanged because they describe the exact historical review boundary. Do not reinterpret their older branch names or CI results as the latest source or test result.

## Selected source

This checkpoint was inspected on 2026-11-30. Full commit IDs were resolved from GitHub branch metadata and compared through the repository API. It does not infer a deployed revision from a branch name.

| Source | Full commit | Role |
| --- | --- | --- |
| `main` | `135eb8edcb9242252d96975cc0ba32db0840b685` | Published repository branch; not the implementation base |
| `develop` | `880b5ca27406ac1ea3d6b353f4c8e9d441aade87` | Observed development head; not silently substituted for the feature |
| `design/workspace-experience-v2` | `a91815fffd0259341eccabc9c007e3706dfc2cb8` | Audited planning source and accepted design reference |
| `feat/workspace-first-work` | `55fdb1c4629b6f0fc5b1eb37fd926e4d67e6d10e` | Codex implementation input |
| `feat/workspace-design-recovery` | `0979e820eb7c64723a76a2dd3a3608054b3e7c1b` | Selected implementation base, reviewed through [PR 26](https://github.com/ehsanasadi72/agentic-company/pull/26) |

Design and first-work diverge from `751d8cc1719d55b449da1f874969a9931533a3e7`: first-work is five commits ahead and one behind the design branch. The GitHub three-dot comparison lists 28 feature-side paths; it is not a two-tree listing of the design-only ecosystem document. Recovery is two commits ahead of first-work, with no behind commits and 50 changed paths. Its Git tree is `267037f156428a9f85cd8d38587ddceefb5b1379` (882 entries, not truncated).

The next task branch is `feat/native-platform-foundation`, starting from the exact recovery commit above, with PR base `feat/workspace-design-recovery`. Subsequent task assignments record the latest foundation commit and their dependency evidence. Neither branch has been merged by this checkpoint. A changed remote head requires reconciliation before a push; updates use an expected-head lease without force.

## Workspace and deployment boundaries

The implementation executor contains an isolated API-hydrated source mirror, not a complete Git clone or the owner's Local installation. The complete frontend and documentation plus selected API/scripts are available. Missing files are fetched at the pinned revision and checked against Git blob hashes. Unrelated paths are retained by creating additive Git trees from the recorded parent tree. No existing user worktree, data, credential or branch history is reset.

The full source index supplements path validation in this partial mirror; it does not pretend absent files were executed. Each submitted file is checked against the resulting remote Git tree. Full checkout checks run independently in GitHub Actions. Generated reading views are compared with the canonical catalog rather than edited by hand.

The first supported installation remains the documented Linux x86-64 Local Docker Compose profile, with Python 3.12+, Node 24 for development and Compose 2.24+. Keyless workspace/manual work remains available. Configured native model execution needs its existing model, price, capacity and budget admission. OIDC network installations remain experimental in the alpha scope. No external agent runtime is introduced.

The latest numbered schema source in the selected tree is `apps/api/migrations/versions/0103_browser_session_inventory.py`: revision `browser_session_inventory`, parent `security_audit_history`. The feature/recovery comparisons contain no migrations. This executor has not run an Alembic head/database query; the previous clean Local CI job did execute installation/startup/smoke successfully on the identical source tree identified below. Schema-changing work still requires its own current Alembic graph and real database checks.

## Delta classification

"Verified" always identifies the executed boundary; it is not a general production-readiness label.

| Incoming behavior | Classification at selected base | Actual source and implication |
| --- | --- | --- |
| Existing native execution, scoped reads, accounting, tool receipts and review | Existing, source-inspected | Preserve existing services. FND-04 traces every live action/admission path before FND-02 freezes additive projections. |
| Private Assistant Project background | Implemented; source reviewed; included in recovery-head API CI | `assistant_intake.py`, `assistant_message_scope.py`, `conversations.py`, `test_assistant_intake.py`. Active same-workspace validation and replay fingerprint are present. This does not grant Project sources/tools, place created tasks in a Project or bind execution/budget scope. |
| Expanded shell and green semantic palette | Implemented; build verified; visual acceptance pending | `App.tsx`, `shell/WorkspaceShell.css`, `ui/tokens.css`; retained as the supplied reference direction. |
| Home request entry and work composition | Unit/build verified; browser/real-service acceptance pending | `WorkspaceDashboard.tsx`, `homeOverview.ts`, `WorkspaceView.tsx`; draft/file handoff and truthful accessible data remain authoritative. |
| Work filtering, return and access fences | Unit/build verified; browser timing acceptance pending | `WorkInbox.tsx`, `workInboxPresentation.ts`; server filtering/cursors retained, access refresh clears private retained data. |
| Mission advice/report preview | Unit/build verified; browser/real-service acceptance pending | `MissionResults.tsx`, `missionResults.ts`; current-plan task evidence and exact task-version inspection, not generic immutable document delivery. |
| Native plan catalog and selection | Unit/catalog/docs verified | 100 bounded cards and deterministic reading views. This checkpoint begins actual card completion; it does not complete the entire platform. |
| Fixture evaluation and candidate unit gate | Unresolved, assigned to QA-01 after contract freeze | Existing evaluator can confuse a zero exit with executed evidence; `verify_candidate.sh --unit` omits web unit tests at this base. Preserve exact-source identities while repairing outcomes. |
| Generic output revisions, common run/readiness projections, broader native tools | Planned | Do not expose fake capabilities or completion labels before the corresponding implementation and gates. |

## Observed evidence for the recovery source

The submitted recovery head is `0979e820eb7c64723a76a2dd3a3608054b3e7c1b`. The three CI job checkout logs show the tested synthetic PR merge `86b788d6c27996b5fb13dce568e1560d820d308a`, whose parents are first-work and recovery. The Git data API confirms both recovery head and tested merge have the identical tree `267037f156428a9f85cd8d38587ddceefb5b1379`. These results therefore cover that source tree, not future foundation code. The documentation workflow checks out the submitted head explicitly. Keep submitted and tested commit identities distinct in later evidence.

| Environment/check | Observed result | Limits |
| --- | --- | --- |
| [GitHub CI 46485995477](https://github.com/ehsanasadi72/agentic-company/actions/runs/46485995477), frontend | 127 passed, 0 skipped; production build succeeded | No production-browser visual assertion |
| Same CI, API | 988 passed, 176 skipped | Required skipped cases are not evidence |
| Same CI, scripts | 169 passed, 1 skipped | Includes plan tooling; does not execute every live gate |
| Same CI, Clean Local installation | Install, doctor, startup, smoke and repeatable synthetic seeding passed; 4 database-role-copy tests passed | Not full restricted-role PostgreSQL/OIDC/provider/restore acceptance |
| [Documentation 46485995366](https://github.com/ehsanasadi72/agentic-company/actions/runs/46485995366) | Successful strict documentation workflow | Checks this revision's documentation |
| Recovery executor, frontend/plan/docs | 127 frontend and 17 plan-tool tests passed; frontend build, catalog and strict docs succeeded | Partial mirror and pinned source index explicitly identified |
| Recovery browser scenario | BLOCKED before page execution, 0 scenarios | No runnable Chromium; standard download blocked. New script has syntax verification only. |
| Supplied reference images/prototype | Visual target, synthetic content | Not captures of the recovered production React application |

## Acceptance and failure mapping

| Requirement or failure | Check and disposition |
| --- | --- |
| Revision provenance | Full SHA table, API-resolved ancestry, pinned remote tree and environment-specific evidence above |
| Separate feature delta | Feature is retained as a distinct input; no new native capability is inferred from recovery UI |
| Missing or unrun checks | Skip counts and browser/live-service gaps remain explicit; FND-01 requires plan/docs, not an invented browser pass |
| Branch moved or ambiguous short SHA | Read full remote refs before assignment and compare expected head before update; this checkpoint resolved unchanged full IDs |
| Partial checkout or unrelated user changes | Mirror is labeled; only explicit changed paths enter the additive tree; no user-worktree reset |
| Contract drift | Project background and task-report semantics are documented; actual run/admission exceptions are assigned to FND-04/FND-02 |

For this documentation checkpoint, run the catalog validator, its focused tests, deterministic reading-view comparison, strict MkDocs build and public-text/whitespace checks on the submitted files. The coordinator records the resulting commit and actual plan/docs evidence in `progress.json` after creating and verifying that source commit; the receipt commit does not change application behavior. No migration, runtime change, merge, deployment or provider call is part of FND-01.
