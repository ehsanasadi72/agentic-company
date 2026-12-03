# M5 implementation status

## 2026-12-03 — Native Agent and Skill revision history

Base develop: `b87a5d8011126f2c0ca405f28b86c9c2b5bb3281`.
Branch `feat/m5-native-resource-history`; [PR #60](https://github.com/ehsanasadi72/agentic-company/pull/60); source commits `fc0a526e7aaf74187157ac352f7a0d8d08ceaa52` and `69baa60af83e3bc8d4f40da6ae0d3dc173b2dbda`.

M5 contains 18 canonical cards. Four now have implementation work; 14 are untracked, none accepted. Coverage is 22.2%, not code completion. This source checkpoint continues E-FND-02/03 design contracts while their Codex acceptance is outstanding. It does not bypass dependencies for accepted cards.

| Card | Implemented source scope | Remaining |
| --- | --- | --- |
| E-VER-01 | Migration 0119, workspace/Agent-scoped immutable current-profile snapshots, exact canonical v1 NFC JSON/SHA-256, same-transaction profile creation/edit/template changes, historical read integrity, API insert/read only in PostgreSQL. | Verify migration and concurrency, explicit treatment of out-of-band Local seeded rows, all production creation/edit paths and role isolation. No historical reconstruction. |
| E-VER-02 | Reuse existing SkillRevisionRow, integrity checks and activation pointer. Typed references distinguish draft/inactive/active; invalid/rejected exact refs are unavailable. | Acceptance and future candidate lock/activation consumers. |
| E-VER-03 | Bounded authorized Agent and Skill pages; exact two-revision diff, Agent detail, current Skill pointer resolution. | Full transitive dependency and repository integration; actual historical pin belongs to E-VER-04. |
| E-UX-01 | Contextual Agent History tab and Skill Builder comparison; exact scope/hash checks and session/permission clearing. | Full Version Control area, commit/branch/review/release journeys and visual acceptance. |

### Frozen paths and locks

- E-VER-01: `agent_revision_codec.py`, `version_control_models.py`, `organization.py`, migration `0119_agent_profile_revisions.py`, `migrations/env.py`; locks: db-schema, agent-profile-write, resource-revision-v1.
- E-VER-02/03: `resource_history.py`, `authorized_routes.py`, `main.py`; locks: resource-revision-v1, typed-reference-contract, auth-route-registry. Existing Skill rows and activation are not duplicated.
- E-UX-01: `apps/web/src/api.ts`, `AgentDetail.tsx`, `SkillBuilderPanel.tsx`, `ResourceHistory.tsx/.css`; locks: resource-history-ui, web-api-contract. Preserve current shell and native configuration authority.
- Role grants and policy: `scripts/db_role_grants.sql`, `db_role_policy.py`; lock: db-role-policy.
- Test source and actual execution are Codex-owned; see [handoff](CODEX_M5_HANDOFF.md). No test/build/validator/deployment performed.

### Deliberate implementation limits

The v1 snapshot contains only the existing workspace-visible Agent profile fields and stable scoped identity, not live model bindings, credentials, tool grants, Knowledge policy or worker state. Free-text fields must not contain credentials; this is not a secret-scanning/export implementation. The canonical size ceiling is 64 KiB, lists are capped at the existing 15-item contract, and malformed or oversized existing rows fail the migration with a redacted error; Codex must check the actual data and migration before deployment. Migration records only the actual current generation with no fabricated author or old edit date. Downgrade refuses to discard recorded history. Local bootstrap of a pre-existing DB without Alembic may have unrecorded current profiles; first ordinary edit records the actual previous state. No arbitrary inferred revision is created by a read.

Remaining E-VER-04/05/06/07/08, E-MR-01/02, E-REL-01/02, E-UX-02, E-GIT-01/02 and gates are open. M5 is not code-complete, accepted or release-ready.
