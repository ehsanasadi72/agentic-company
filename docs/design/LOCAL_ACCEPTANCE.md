# Local acceptance: test and build only

> Current ownership: ChatGPT owns design/production source and Git; Codex owns tests, builds, browser acceptance and isolated deployment. For the owner-requested new redesign use [the design program](next/README.md) and [Codex handoff](next/CODEX_HANDOFF.md). The earlier scope/reference directions below retain their historical context.

## Assignment for Codex

```text
Your task is validation only for ehsanasadi72/agentic-company.
Branch: feat/workspace-design-recovery.
Read AGENTS.md, docs/design/RECOVERY.md and this file.
Use a fresh worktree or clean checkout of the remote branch and record its full SHA.
Do not redesign, implement fixes, rewrite copy, update dependencies, change snapshots,
alter acceptance criteria, merge, deploy, or push code. Do not reset an existing worktree.
Run the checks below against the identified source. Report actual outcomes and screenshots.
When a check fails, capture its reproduction and evidence; leave implementation to the
coordinator. A missing prerequisite is BLOCKED/NOT_RUN, not PASS.
```

This limit applies to the local test assignment, not to the integration owner implementing fixes on the recovery branch.

## Prepare the source

Fetch `origin/feat/workspace-design-recovery` and create a new detached worktree for it. Preserve unrelated local changes. Record `git rev-parse HEAD`, `git status --short`, OS, Node, Python, browser path, API mode and which records are synthetic. Use the full SHA shown in the review handoff; if the branch moved, identify the new SHA before comparing evidence.

The web project uses the existing lockfile. The repository setup expects Python 3.12+ and Node 24. Do not change them as an incidental repair.

## Source and build checks

Run from the repository root in the prepared environment:

```bash
npm --prefix apps/web ci
npm --prefix apps/web test
npm --prefix apps/web run build
python3 -m unittest discover -s scripts/tests -p test_implementation_plan.py -v
python3 scripts/implementation_plan.py validate
python3 scripts/implementation_plan.py next --limit 3
python3 scripts/check_public_language.py
git diff --check
```

For documentation, install the pinned `requirements-docs.txt` into the local test environment, then run `python3 -m mkdocs build --strict`. Generated task pages must agree with `implementation_plan.py render`; perform any comparison in a temporary copy, without changing the submitted source. Do not update progress entries simply because the package validates.

For the underlying first-work API delta, use the existing prepared API test environment to run `apps/api/tests/test_assistant_intake.py`. This recovery changes presentation and documentation, but the selected branch includes the prior Project-context backend work. Record failures and required skips. A source review of that delta is not a substitute for this API test.

## Synthetic browser checks

Serve the production frontend build on loopback in a second terminal:

```bash
npm --prefix apps/web run preview -- --host 127.0.0.1 --port 5173
```

Use the already-installed local Chromium/Chrome path. Python Playwright is required by the existing browser suite. Replace the illustrative browser path below with the actual installed executable; do not infer a pass from its absence.

```bash
python3 scripts/smoke_workspace_recovery_browser.py --base-url http://127.0.0.1:5173 --chrome /usr/bin/google-chrome --output .local/acceptance/workspace-recovery
python3 scripts/smoke_ux1_responsive_data_browser.py --base-url http://127.0.0.1:5173 --workspace-id 12345678-1234-4123-8123-123456789abc --chrome /usr/bin/google-chrome --width 390 --skip-zoom
python3 scripts/smoke_ux1_responsive_data_browser.py --base-url http://127.0.0.1:5173 --workspace-id 12345678-1234-4123-8123-123456789abc --chrome /usr/bin/google-chrome --width 1440 --skip-zoom
```

The recovery script intercepts API reads and rejects all writes and unexpected endpoints. Its captures cover populated Home, Work and Mission in both themes at 1440, 390 and 320 CSS pixels. It exercises private request/context/file navigation, server-filter requests, actual task-version links, report versus advice labels and clearing the result preview on access refresh. It does not prove backend authorization, persistence, provider execution or user acceptance.

Do not refresh fixture assertions to make failures green. A mismatch may indicate a UI regression or an unexecuted fixture issue; report which assertion failed and the observed page before proposing a correction.

## Manual visual and interaction review

Compare the running React app with the reference at the same viewport. Review the supplied target, not only the old production screenshot. Use populated, fresh, failed and restricted records.

| Journey | Observable check |
| --- | --- |
| Home | Outcome heading, compact composer, optional metadata, strip below composer, purposeful focus cards and unobtrusive secondary rail |
| Home → Assistant → Back | Text, file names and Project background remain; navigation performs no upload, request save or priced dispatch |
| Work | My tasks and Needs attention send server filters; additional filters remain available; chips and empty/no-results are understandable |
| Queue return | Load a second page, open a row, use Back; loaded depth, filters, view, scroll and row focus return. Refresh keeps the loaded depth. |
| Work failure | A 5xx on a previously loaded same-context page is labeled stale; a 401/403 or access/session change removes private rows and metadata |
| Partial page | `items: []` plus a continuation cursor shows Load more, not a claim that the workspace has no tasks |
| Mission | Current-plan advice/report leads, references resolve in scope, actual report version is visible, no invented artifact or publication approval |
| Exact review | The inspection link opens the existing task decision pinned to the shown version; superseded evidence cannot silently authorize newer work |
| Scope change | Direct Refresh access and workspace changes cannot flash the previous user's or workspace's rows/results |
| Keyboard and narrow | Focus remains visible, disclosure works, cancel/return is predictable, long mixed-direction content fits; no whole-page overflow |

Include 1366×768 laptop and 200% real browser zoom in the human review, in addition to the scripted sizes. Record actual screenshots of the implementation. The reference's synthetic screenshots cannot stand in for them.

## Real Local verification

Use the normal Local profile with disposable fictional records. Do not reset the user's existing workspace. Confirm keyless manual creation still works; selected active Project context and an attachment survive request save and reload; stale/archived/foreign Project context gets a useful error without losing the draft; task and Mission direct links and review permissions still work. Do not invoke a paid model or external publication solely for this visual batch.

## Return packet

Return the full source SHA and clean/dirty status, commands and exit codes, executed/passed/failed/skipped case counts, sanitized report paths, implementation screenshots with route/role/viewport/theme, defect reproductions and explicit BLOCKED/NOT_RUN items. Separate fixture, real service, model and human visual evidence. No implementation changes accompany the validation report.

