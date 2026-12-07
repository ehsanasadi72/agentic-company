# M0/M1 implementation status

## Product design planning follow-up — 2026-12-07

The owner requested a full future UI/UX redesign and upgraded design skills. [The detailed design program](../design/next/README.md) adds planning, screen/journey/component contracts, proposed visual references and source/validation ownership guidance. No production UI, test source, build or acceptance is supplied by this planning package. Historical M0/M1 implementation and FND-05 evidence below remain unchanged. Future DSN cards have a separate planned / NOT_RUN ledger and do not alter the original 171-card denominator.

**Source candidate:** `eac338aecd831322da29cca4bcfe77c968e29977` on `feat/m0-m1-code-completion`  
**Scope:** M0 Foundation and M1 Workspace UX  
**Implementation status:** 100% of the scoped coding and contract-documentation deliverables are implemented on this candidate.  
**Merged into develop:** [PR #34](https://github.com/ehsanasadi72/agentic-company/pull/34), merge commit [a5dcfc3](https://github.com/ehsanasadi72/agentic-company/commit/a5dcfc393da530caf2a282f6e4ad72bb12ee69ac).  
**Acceptance status:** not yet accepted. Codex owns the required test, build, CI/CD, PostgreSQL, browser and evidence runs.

This document intentionally separates implementation completion from the canonical acceptance ledgers. It does not change the 171-card denominator or claim that a gate passed.

## M0 — Foundation

| Deliverable | Implementation state | Acceptance still pending |
| --- | --- | --- |
| FND-01 through FND-04, QA-01 | Complete in the accepted baseline | Existing recorded evidence remains authoritative |
| FND-05 visual-target mapping | Complete: target-to-production source map and discrepancy checklist are recorded in [VISUAL_TARGET.md](VISUAL_TARGET.md) | Same-fixture reference/production comparison, keyboard/zoom review and human visual acceptance |
| A-01 mission contract | Accepted: stable requirement and criterion identity, authority precedence and fail-closed evidence semantics | [Plan and documentation receipts](../acceptance/m0-foundation-contracts.md) |
| A-02 company constitution | Complete: typed policy intersection, immutable policy sets, mandatory platform root allow-set, live Workspace role and Project executor enforcement | API-unit and API-scope evidence |
| E-FND-01 | Accepted: authoritative resource owners, actual revision semantics and migration lineage | [Plan and documentation receipts](../acceptance/m0-foundation-contracts.md) |
| E-FND-02 through E-FND-04 | Typed version-control contracts, security boundary and Version Control/Agent Studio journeys specified | Plan/docs review and FND-05 dependent visual review |
| E-GATE-00 | Complete: extension scope, ownership, dependency and exit contract documented | Plan/docs evidence and dependency acceptance |
| GATE-00 | No additional product code is owned by this gate | Codex API-unit/API-scope/plan evidence and FND-05 visual acceptance |

## M1 — Workspace UX

| Deliverable | Implementation state | Acceptance still pending |
| --- | --- | --- |
| API-01, UX-01 | Complete in the accepted baseline | Existing recorded evidence remains authoritative |
| API-02 | Accepted: bounded Work summary with live scoped Run counts and explicit partial-scan semantics | [API-unit, API-scope and restricted PostgreSQL results](../acceptance/m1-work-summary.md) |
| UX-02 | Complete: semantic light/dark tokens, shared primitives and expanded component-state sheet | Web/browser, contrast, keyboard, zoom and same-fixture visual evidence |
| UX-03 | Complete: readable/compact shell, route-preserving areas, identity-scoped workspace recents and drawer close on workspace switch | Browser route, Back/new-tab, identity and mobile focus evidence |
| UX-04 | Complete: scoped command menu, live capability filtering and archived-workspace action suppression | Browser keyboard/focus, permission-change and foreign-project evidence |
| UX-05 | Complete: first-use outcome composer, model-independent manual task path, optional context/files and mission-source failure recovery | No-model Local journey and browser evidence |
| UX-06 | Complete: returning-user next-action priority, truthful partial-source states and bounded summary | Populated/partial-failure browser evidence |
| UX-07 | Complete: shared composer presentation, identity/workspace-scoped draft ownership, permission-refresh continuity and clearing on authenticated read-context invalidation | Multi-file failure, setup detour, ambiguous request and session-expiry browser evidence |
| UX-09 | Complete: short-lived server-authoritative readiness and actionable in-workspace remediation links | API-unit/API-scope and ready/blocked/forbidden/stale browser evidence |
| GATE-01 | No additional product code is owned by this gate | Codex plan/API/scope/web/browser evidence and integrated user-journey review |

## 2026-12-02 implementation follow-up

The P0 implementation follow-up was merged through [PR #42](https://github.com/ehsanasadi72/agentic-company/pull/42) into develop at `684ee482d9cdbf319ddf426e5c825f073fa27b23`. The implementation branch was based on `3cfa0c4e2355a39505edb63cc5e3ecca55b30ef4`.

The PR #47 documentation checkpoint was `98e54e38a90e14b52aa7c98e1bb8c2493a6f3eed` after PRs #43–#47. Subsequent implementation corrections were merged through [PR #48](https://github.com/ehsanasadi72/agentic-company/pull/48) at `b0955d684b5b5144553dcbcf0d73729af8326030` (UX-07 private-draft session boundary) and [PR #50](https://github.com/ehsanasadi72/agentic-company/pull/50) at `a51dd48d1fe371361c3c6c5078c96f36bdf9cab4` (SQLite migration 0104 view preservation and explicit parent allow-set error). The current P0 code candidate is `a51dd48d1fe371361c3c6c5078c96f36bdf9cab4`; acceptance and exact-head test evidence remain pending.

- The Company Constitution now checks parent-to-child ordering before platform-root presence. This preserves the explicit platform allow-set and does not widen policy authority.
- The bounded Work summary keeps the current scanned-versus-matched wording and safely falls back to the legacy label when an older projection omits `matched_count`.
- The previously observed CI failures were source-inspected. No tests, builds, browser checks, PostgreSQL checks, plan validators or CI jobs were run by the implementation owner. Codex must execute the required checks against the exact merged commit and record receipts.

- UX-07 follow-up in [PR #48](https://github.com/ehsanasadi72/agentic-company/pull/48) adds the authenticated read-context generation to private Assistant draft scope. Session invalidation clears private draft state; same-identity permission refreshes preserve it. Source commit: `5e952673a1a31dcd7b20c86b15d57be0c47284e8`. The implementation remains separate from acceptance; exact-head web/browser evidence remains pending.
- RUN-02 follow-up in [PR #50](https://github.com/ehsanasadi72/agentic-company/pull/50) preserves `mission_plan_model_outcomes` around SQLite migration 0104 table rebuilds and aligns the missing-parent allow-set error contract. Source migration commit: `ec0ca681dcfc002c1c5b9f9fc3b975b0a410b947`. Empty/populated migration and API-unit evidence remain Codex-owned.

These are implementation corrections only. The canonical acceptance statuses below remain unchanged until qualifying evidence is recorded.

## Canonical acceptance ledger

The official ledger remains unchanged in meaning:

- Accepted: **8/171 (4.7%)**.
- M0 accepted: **5/14 (35.7%)**.
- M1 accepted: **2/11 (18.2%)**.
- Sixteen M0/M1 implementation cards remain `in_progress` because their required evidence has not yet been recorded.
- GATE-00 and GATE-01 remain `not_started`; neither gate is accepted by implementation or merge alone.

The implementation owner has not run tests, builds, CI/CD, browser suites, PostgreSQL checks or plan validators. Codex must run them against the exact integrated source commit and record executed/failed/skipped/not-run counts and source-bound artifacts before the canonical task statuses change.


## Generated task view handoff

`docs/plan/TASKS.md` is a generated view of `backlog.json` and `progress.json`; it is not edited by hand. Its last rendered status snapshot predates this implementation pass. Codex should run `python scripts/implementation_plan.py render` when updating the evidence/status handoff so the generated P0/P1 index matches the canonical JSON ledger.

