# Contract source ordering and mobile reflow

Production baseline: `d204b06d15038c7e1f758fe3faacf9e3827002fd`. Integration also includes the design specifications from PR #142. Those files do not change the production bundle, schema, grants or acceptance denominator. All operations used a separate checkout and disposable fixtures.

## A-03

Before the fix, the exact concurrent replacement selector produced PostgreSQL SQLSTATE 40P01, recorded in [the earlier acceptance report](contract-input-20261207.md). After PR #138 the same selector and its repeated variant complete on PostgreSQL 17 with the restricted API role. Both ordered controls are exercised: replacement first rejects the successor, and approval first commits its exact Task pin. Genuine concurrent requests remain in the suite. Coverage includes direct and queued revisions, source and artifact revocation, improvement apply/revert, reindex, Skill evaluation/deactivation, mutation-first invalidation, private sources with OIDC roles, archived Workspace access, independent Workspace progress and native admission. The tests inspect retained Task and contract state, revision and search consistency, and admission accounting. Measured suite times are recorded with each run. They are not per-request production latency measurements.

From the repository root with API test dependencies installed and a disposable PostgreSQL 17 toolchain available:

```sh
PYTHONPATH=apps/api:scripts:apps/api/tests python -m pytest -q apps/api/tests/test_contract_source_acceptance.py
PYTHONPATH=apps/api:scripts python docs/acceptance/assets/contract-input-20261207/rehearse_postgres.py /tmp/source-order.xml apps/api/tests/test_contract_source_acceptance.py
```

The PostgreSQL fixture migrates to head and provisions restricted roles. SQLite skips the PostgreSQL-only row-lock witness. The earlier publication test failed on both engines before reaching the race because the fixture targeted the wrong source. The first native race witness failed importing its persistence model before exercising the API. Both superseded observations are preserved. A SQLite-specific policy fixture also failed under PostgreSQL bootstrap settings and was rerun with its intended engine. No SQL failure was retried inside a passing selector.

## UX-02

The original 390 px overflow is resolved. The built component sheet passed the initial 12-case matrix covering 320, 390 and 1366 px, light/dark and normal/200% root CSS zoom. The stronger check measures rendered word ranges, long mixed-direction labels, swatches, icons, form controls and modal focus. At 320 px with 200% zoom the heading splits “clear” and “page” across lines in both themes. Reproduce in `/__design/components` using the browser test below. Inspect `apps/web/src/ui/ComponentSheet.tsx` and `apps/web/src/ui/ComponentSheet.css`. The 390 px captures provide the adjacent passing width. UX-02 remains open under [issue #114](https://github.com/ehsanasadi72/agentic-company/issues/114).

The Assistant smoke completed three desktop flows before failing at 390 × 440. Open the saved conversation, paste the multiline fixture, attach `order.png` and scroll the Send button into view. The conversation measured 687 px vertically against a 440 px viewport, the transcript measured 286 px, and the Send hit target passed. See the height assertion in `scripts/smoke_workspace_assistant_browser.py` and the responsive rules in `apps/web/src/AssistantDesk.css`. This is a separate finding from horizontal reflow. Subsequent legacy smoke scenarios did not run.

```sh
(cd apps/web && npm ci && npm test && npm run build)
CHROMIUM_EXECUTABLE=/path/to/chrome python -m pytest -q docs/acceptance/assets/source-lock-reflow-20261207/test_reflow.py
python scripts/smoke_workspace_assistant_browser.py --chrome /path/to/chrome --base-url http://127.0.0.1:46139
```

The final command needs a disposable preview of the production build on the indicated port. No live provider, production data or owner approval was used. The production React plus real SQLite API journey passed 14 checks including reload and restart. The separate synthetic recovery browser passed 130 assertions; its HTTP fixtures do not exercise server persistence. Frontend unit tests passed 139/139 and the Vite production build succeeded.

## Evidence and boundaries

See [per-selector results, source trees, durations and JUnit hashes](assets/source-lock-reflow-20261207/checks.json), [real API journey](assets/source-lock-reflow-20261207/realroutes.json), [synthetic route checks](assets/source-lock-reflow-20261207/routes.json), and [320 px](assets/source-lock-reflow-20261207/320-dark-2-header.png) and [390 px](assets/source-lock-reflow-20261207/390-dark-2-header.png) header captures. Counts across successive runs overlap. Do not sum them as unique tests.

A-04 passed its exact Task/check coverage rejection test on both engines. Contradictory requirements and cycle admission remain separate acceptance conditions. RUN-06 same-attempt Task continuation stays with the production owner. Native Memory remains paused. These tests do not provide release authorization.

Final source-order regression SHA: `007b401836cd26af6776f287e3bf4f505b51a013`. Restricted PostgreSQL passed 35/35 in 65.57 s. SQLite passed 34 with one engine-specific skip in 149.52 s. The expanded browser matrix on the same SHA passed 10 and failed 2. A separate Task delivery, organization/template and role-secret selection passed 50 with 17 environment-dependent skips. The latter selection is supporting evidence, with additional PostgreSQL and end-to-end gates required per card. Independent review checked the source-order tests, source tree, canonical receipts and arithmetic. Program, implementation plan, source-start threshold, language and compile checks passed locally.

The three organization concurrency selectors skipped without a PostgreSQL role URL subsequently passed against the restricted API role in 4.53 s (26 deselected). This verifies concurrent template confirmation, upgrade and portable import. It does not cover every role preset setup requirement.

Documentation CI run 47776254201 failed because all twelve phase-index links imported with the design roadmap pointed at missing heading anchors. Normalized the twelve headings and their links in `docs/design/next/BACKLOG.md`. A strict build with the repository-pinned MkDocs 1.6.1 passed after the correction.
