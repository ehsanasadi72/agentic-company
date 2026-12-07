# Compact thread and Task browser verification

Production source was `68f8423416ec81d581cfc3e6ba57b7b7ed39dce5`. The two additional test modules at `21530499a3ed540f4f0b71b069db3044131015f9` and `33913c21fae24ff04dc45040b0dd2d804dcfa1d9`, followed by the test fixture correction at `b3b037e047fd80bf4962f16a8f674914986f627e`, exercise the same compiled application. These commits change test inputs only. Browser was Chrome 158.0.8127.88 on Linux using Playwright 1.62.0.

| Suite | Result | Scope |
|---|---|---|
| Original component matrix | 12 passed | 320, 390 and 1366 pixels, both themes, 100% and CSS zoom 200%, keyboard dialog return, header overflow and primary contrast |
| Earlier component accessibility test | 4 passed | Original assertions independently repeated |
| Original compact private thread | 8 passed | Editable, archived, denied and Task-bound in both themes. Resize 844 to 440 to 300 and back. Textarea, three attachment remove buttons and Send receive center hits at 390 by 300. Multiline draft survives, stable viewport and zero writes |
| Full Assistant browser smoke | 6 groups passed | 1360 and 390 wide. At 390 by 440, content height 418, transcript 64 and Send center reached the button |
| Task document browser | 4 passed | Both themes at desktop and mobile sizes. One explicit attachment and one reviewed return per case, rejected invalid preview and verified exact deep link |
| Short-thread navigation and Task resume controls | 4 passed | Theme-specific navigation restores on resize and route exit. Desktop and mobile React Task flow preserves exact repeated confirmation after lost acknowledgement and renders parent and child separately. Mobile refresh invalidates prior consent |
| Workspace recovery browser | 130 passed, zero failed or skipped | Synthetic read-only route, state and navigation matrix. See its explicit exclusions |
| Real API to browser Task continuation | 1 collection error, zero cases executed | API module fails to import. Final document, missing input and unknown outcome routes remain blocked for end-to-end verification |

`checks.json` retains per-selector results and geometry. `front` is the first fixture attempt with two failed selectors. It omitted resume operations from the fixture's capabilities. `front2` includes those exact operations and retains the original UI assertions. `native` records the collection error. The source raises `IndentationError` at `apps/api/agentic_company/task_native_admission.py:685`, following line 684. These frontend passes use synthetic transport. They establish the client's behavior only. RUN-06 still requires integrated worker dispatch, delivery, authenticated scope and financial effects. Physical mobile keyboards, browser chrome zoom, human approval and the wider refinement issue are outside these results.

## Reproduction

Build the exact frontend and serve its production bundle at the loopback address in `COMPACT_PREVIEW`. Use the repository Python dependencies, Playwright and a Chrome installation. From the repository root:

```sh
export CHROMIUM_EXECUTABLE=/opt/google/chrome/chrome
export COMPACT_PREVIEW=http://127.0.0.1:46148
export PYTHONPATH=apps/api:scripts:apps/api/tests:docs/acceptance/assets/compact-thread-20261207/compact
python -m pytest -q docs/acceptance/assets/source-lock-reflow-20261207/test_reflow.py
python -m pytest -q docs/acceptance/assets/contract-input-20261207/test_component_accessibility.py
python -m pytest -q docs/acceptance/assets/compact-thread-20261207/compact/test_thread.py
python -m pytest -q docs/acceptance/assets/task-continuation-20261207/browser/test_frontend.py
python -m pytest -q docs/acceptance/assets/task-continuation-20261207/browser/test_task_resume_browser.py
python scripts/smoke_workspace_assistant_browser.py --chrome "$CHROMIUM_EXECUTABLE" --base-url "$COMPACT_PREVIEW" --evidence-dir /tmp/uc149-assistant
python scripts/smoke_task_document_browser.py --chrome "$CHROMIUM_EXECUTABLE" --dist apps/web/dist --output /tmp/uc149-documents
python scripts/smoke_workspace_recovery_browser.py --chrome "$CHROMIUM_EXECUTABLE" --base-url "$COMPACT_PREVIEW" --output /tmp/uc149-recovery
```
