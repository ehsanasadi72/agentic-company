# Compact Assistant and contract validation

Validated production commit `b383cf1ba8d6bbccdbb92e4120bd89a2d0f8afc5` (PR #143). [Earlier failures and A-03 acceptance](source-lock-reflow-20261207.md) are preserved. No production source changed in this validation. The checkout, ports and databases were separate from the operator's Local installation.

| Gate | Actual result |
|---|---|
| Component sheet | All 12 original checks passed at 320, 390 and 1366 px, light/dark, normal and 200% root CSS zoom. The short heading words remain whole. See the [light](assets/compact-thread-20261207/320-light-2-header.png) and [dark](assets/compact-thread-20261207/320-dark-2-header.png) captures. |
| Assistant smoke | All six desktop/mobile scenario groups passed, including the later restore, retry and exact request identity assertions. At 390 x 440 the multiline draft with order.png measured 418 px for the conversation and 64 px for the transcript. The center of Send hit BUTTON. The previous panel measured 687 px. [Capture](assets/compact-thread-20261207/assistant-390x440.png). |
| Extended conversation | Six passed and two failed. At 390 x 300 with three long image filenames, the focused textarea's center was covered by the navigation in both themes. Draft and files survived resize. Archived, denied and Task-linked states passed. [Steps, scope and measurements](assets/compact-thread-20261207/compact/README.md). [Open issue #114](https://github.com/ehsanasadi72/agentic-company/issues/114). |
| Web, real journeys | Frontend build succeeded; 139 web tests passed. Production React and the disposable SQLite API passed 14 checks including reload and restart. Provider was deterministic. |
| A-04 | Each engine passed the cycle case and failed the contradiction case. The attempted cyclic edge and approval of the injected pre-existing cycle were rejected with unchanged pins. Approval bound a Task despite mutually exclusive mandatory requirements for the same final output. [Reproduction and results](assets/compact-thread-20261207/a04/README.md). [Issue #145](https://github.com/ehsanasadi72/agentic-company/issues/145). |
| ORG-01 | Each engine passed four role/template checks and failed four readiness assertions. Named presets advertised execution for blocked profiles. Template setup omitted missing or foreign-only Skills. [Reproduction and results](assets/compact-thread-20261207/org/README.md). [Model readiness](https://github.com/ehsanasadi72/agentic-company/issues/146), [Skill preview](https://github.com/ehsanasadi72/agentic-company/issues/147). |
| M5 configuration pins | The native Task admission kept its original pin after Agent disablement, and dispatch made zero provider calls. Both SQLite and restricted PostgreSQL passed. A separate legacy Run with no recorded pin returned null on SQLite. This does not establish a release reference for each Run. |

The [per-check inventory](assets/compact-thread-20261207/results.json) lists source and tree identities, bundle hashes, zoom measurements and the original smoke output. A clean Node 24 installation required fetching a missing npm cache entry. The first real-journey invocation omitted the checkout API import path and stopped during setup; its corrected invocation ran all 14 checks. Database test fixtures and their superseded failures are documented alongside each lane. No physical keyboard/IME, native browser zoom, live provider, or human visual decision is claimed.

Rebuild in apps/web with npm ci and npm run build. Start a dedicated loopback Vite preview. From the repository root with the documented Playwright and API test dependencies, run:

```sh
CHROMIUM_EXECUTABLE=/path/to/chrome python -m pytest -q -o junit_family=legacy docs/acceptance/assets/source-lock-reflow-20261207/test_reflow.py
python scripts/smoke_workspace_assistant_browser.py --chrome /path/to/chrome --base-url http://127.0.0.1:46143 --evidence-dir /tmp/compact-geometry
PYTHONPATH=apps/api:scripts:apps/api/tests python -m pytest -q apps/api/tests/test_run_inspection.py docs/acceptance/assets/compact-thread-20261207/provenance/test_run_pin.py
PYTHONPATH=apps/api:scripts python docs/acceptance/assets/contract-input-20261207/rehearse_postgres.py /tmp/pin-pg.xml docs/acceptance/assets/compact-thread-20261207/provenance/test_run_pin.py
```

No new canonical card passed all required gates. Accepted completion remains 42/171 (24.6%) and development coverage remains 155/171 (90.6%). A-03 remains accepted. RUN-06 stays with its production owner. The two supplemental programs remain inactive.
