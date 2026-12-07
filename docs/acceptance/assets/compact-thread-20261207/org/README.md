# ORG-01 specialist setup validation

The exact test revision was `fde69bbe605e11831c56d6802f9563a2d1d4ddd1` on production source `b383cf1ba8d6bbccdbb92e4120bd89a2d0f8afc5`. Local OIDC tokens and a synthetic provider profile were used in disposable workspaces. No model request was sent. Each engine passed four checks and failed four, with zero skipped. ORG-01 remains open.

| Requirement | Observation |
|---|---|
| Prepare specialist profiles and preview setup | Research/writing and engineering/review each produced two scoped profiles matching the approved role, name, capabilities and Skill list. Preview showed model and grant setup. Fresh profiles had no binding or tool grants and their readiness was blocked. |
| Replay and upgrade | Exact repeat returned the same team and IDs after a manual role edit. A reviewed template revision retained custom capabilities, disabled state and the original member ID. Exact upgrade replay preserved the new configuration. |
| Model, scope and permissions | Missing and foreign models were rejected. A reviewer could not write model settings. An authorized administrator explicitly bound a compatible model. Unsupported tool capability and template fields requesting a model ID or tool grants were rejected. |
| Disabled or unconfigured readiness | **Failed.** Create the research/writing preset, bind an enabled model to its writer and configure its named balanced preset without price or capacity. GET agent-bindings with consultation readiness reports CAPACITY_NOT_CONFIGURED while GET presets reports execution_available=true. Disable the writer and repeat: the blocker changes to AGENT_DISABLED and the named preset still reports true. Inspect apps/api/agentic_company/agent_model_bindings.py in preset_view and list_presets. This checks an inaccurate availability indicator; the test does not show a model dispatch. |
| Unavailable declared Skill | **Failed.** Save a team template whose role declares incident-diagnosis, absent from the local workspace. Preview the template and confirm its hash. The preview returns 200 with no conflict or outstanding Skill setup; applying returns 201. The result is the same when the Skill exists and is active only in a different workspace. Inspect apps/api/agentic_company/organization.py in apply_template and apps/api/agentic_company/organization_templates.py in native_preset_guidance. A declaration is not evidence that foreign Skill content was loaded. |

Run these commands from the repository root with API test dependencies and a disposable PostgreSQL 17 installation:

```sh
tests='apps/api/tests/test_native_role_presets.py docs/acceptance/assets/compact-thread-20261207/org/test_role_readiness.py'
PYTHONPATH=apps/api:scripts:apps/api/tests python -m pytest -q --tb=short --junitxml=/tmp/org-role-sqlite.xml $tests
PYTHONPATH=apps/api:scripts python docs/acceptance/assets/contract-input-20261207/rehearse_postgres.py /tmp/org-role-pg.xml $tests
```

[Check inventory](results.json) includes the four final failures on both engines and the initial run. In that earlier run the capability test used a model with tool calling enabled, and PostgreSQL exhausted the shared synthetic identity's write limit on the last probe. The final run explicitly disabled tool calling and used a separate authorized member per test without changing the rate limit.
