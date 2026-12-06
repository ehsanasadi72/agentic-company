# Native chat context framing evidence

[PR #106](https://github.com/ehsanasadi72/agentic-company/pull/106) fixes a mismatch between the initial text digest in Run inspection and the text the model worker sent. The inspected digest had omitted the native decision system instructions. The worker and inspector now share text framing. A text-only Run uses the authorized persisted first-call digest after dispatch, preserving its identity across a prompt update.

The focused checks ran at [`db9853b`](https://github.com/ehsanasadi72/agentic-company/commit/db9853b7dc31fea76101aeb5aa35f54d2920dda2), tree `25526e67fa81a16a81f6edb8027b81da4b90daf1`. The test captures the actual application payload passed to a deterministic transport, verifies the full payload and message digests, and checks that inspection contains no prompt content. It verifies legacy missing metadata, inconsistent digest handling, current Knowledge revocation and an unchanged historical digest after simulated prompt change. The database rehearsal used fresh PostgreSQL 17 at `0137_signed_skill_packages` and separate restricted API and model roles.

| Executed suite | Passed | Failed | Skipped | JUnit SHA-256 |
|---|---:|---:|---:|---|
| API regressions | 48 | 0 | 0 | `005719bf61c8a86fcc9bce5a2752e8a741334dc60d1b96c55e693de2326ff1e4` |
| API scope | 10 | 0 | 0 | `cc3118c2b0e54f1735621f1a6dad980708471aa36d9cb5f84b522e8429a2939e` |
| Restricted PostgreSQL | 5 | 0 | 0 | `ffadb5800011ff455a5b51bd57e1dc087446862612d4337344ad4470b08c5403` |

```sh
python -m pytest -q apps/api/tests/test_context_manifest.py apps/api/tests/test_context_preview.py apps/api/tests/test_runtime_prompt_skills.py apps/api/tests/test_chat_dispatch.py apps/api/tests/test_assistant_intake.py apps/api/tests/test_native_run_projection.py
python -m pytest -q apps/api/tests/test_context_manifest.py apps/api/tests/test_context_preview.py apps/api/tests/test_agent_knowledge_policy.py
# With separate restricted API and model URLs in the disposable PostgreSQL fixture:
python -m pytest -q apps/api/tests/test_context_manifest.py apps/api/tests/test_project_execution.py::test_project_agent_knowledge_grant_filters_worker_context
```

CTX-01 remains in progress. Planning, exact Task consultation, multimodal framing, resumed Runs and subsequent tool-fed calls still need direct manifest evidence. If later framing no longer fits the original bound, inspection can withhold the digest. The shared framing preserves the current source, grant, resume and budget checks.
