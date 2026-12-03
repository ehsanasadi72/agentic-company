# M4 implementation status

## 2026-12-03 — Native Routine contract and schedule preview

Base develop: `51b9d4d7a3761de0845a8a97f4d96de0c89b537f`.
Branch `feat/m4-native-routine-contract`; [PR #62](https://github.com/ehsanasadi72/agentic-company/pull/62); source commits `5a54dc6198e7ac21d06ee9b63dae1c1fda2d658b` and `35508d1d21b5e4b94ac88c7f2e2e5e452865f0c4`.

M4 contains 15 canonical cards. Three have partial implementation work, 11 are not started, one is untracked; zero accepted. Development coverage 20.0% is not code completion.

| Card | Source scope | Remaining |
|---|---|---|
| AUTO-01 | Workspace-only, text-only, tool-free Routine version, append-only owner/reviewer events, request replay and generation/hash CAS, owner revise/pause/archive, live owner and independent reviewer checks, exact model configuration/confirmed price/capacity and finite budget envelope. | Project scopes, existing grant bundle, active version/occurrence admission, budget settlement and verification. |
| AUTO-02 | Bounded daily/weekly schedule preview, IANA zone, local/UTC values, skip DST gaps, earliest UTC on repeated wall time, skip-old and overlap-one policy metadata. | Durable occurrence identity, cursor and dispatch intent, scheduler worker, overlap/allowance enforcement, restart and transaction recovery. |
| AUTO-04 | Contextual Goals builder, preview, version inspection, decision history, exact review, pause/archive and authorization invalidation. | Activation, actual occurrences and real run/output links, full workflow and visual/browser acceptance. |

### Frozen scopes

- `routine_models.py`, migration 0122, `migrations/env.py`: db-schema/routine-schema.
- `routines.py`: routine-version-contract, current workspace authorization, model/budget contract.
- `routine_scheduler.py`: bounded schedule preview only; not a worker.
- `main.py`, `authorized_routes.py`, `db_role_policy.py`, `scripts/db_role_grants.sql`: auth-route-registry and db-role-policy.
- `apps/web/src/api.ts`, `RoutinePanel.tsx`, `WorkspaceView.tsx`: api-client, routine-ui-contract, existing Work/Goal navigation.
- Test source and actual execution are Codex-owned. No tests, builds, validators or deployment initiated.

### Decisions and limits

The initial v1 format deliberately accepts no project, private context, tools, event payloads, scripts or external targets. Model preset is explicit; configured model identity and current confirmed price/capacity pins are server-resolved; user selects a matching USD/Codex credit unit and integer millionths. The aggregate cap must cover the maximum number of occurrences times the per-occurrence cap. No budget is reserved by creating or reviewing a routine; this is a finite reviewed definition, not an execution admission. Existing Goal schedules are unchanged. Daily/weekly preview scans at most 366 days and returns at most 5 forthcoming slots by default. Local confirmation is not independent OIDC review. Pause/archive affect the template only because there are no occurrences. Revisions never silently inherit a review. All records visibly indicate `ROUTINE_DISPATCH_NOT_IMPLEMENTED`. No automatic execution or approval bypass is introduced.

AUTO-03/05/06, CAP-01..04, TOOL-03..05, A-12 and GATE-04 remain open. No M4 gate or phase is declared complete.
