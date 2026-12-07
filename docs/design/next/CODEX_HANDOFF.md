# Codex handoff: redesign validation and acceptance

Status: future validation assignment. This planning package does not implement the redesign or produce fresh test, browser, build, deployment or human acceptance evidence. The owner has authorized the redesign program; ordinary assigned source work does not need repeated generic permission. Acceptance requires actual evidence for the exact candidate.

## Contents

1. Ownership and preparation
2. Gate map
3. Execution profiles and commands
4. Required adversarial cases
5. Evidence and return contract
6. Copyable assignment

## 1. Ownership and preparation

ChatGPT owns design decisions, repository skill/source changes, production implementation, integration and production-defect repair. Codex owns test implementation/execution, builds, browser and assistive-technology checks, disposable service validation and evidence. The owner supplies product/brand acceptance. This current split supersedes older documents that delegated production development to Codex or instructed every design agent to run checks.

Start from the exact latest develop and the coordinator's selected source card/gate. Read AGENTS.md, DESIGN.md, this program's README, design-program.json, design-progress.json, the assigned journey/screen/component contracts, and ACCESSIBILITY_AND_VALIDATION.md. Preserve historical acceptance files and original canonical ledgers. Identify active ownership before editing shared tests or evidence indexes.

The supplemental design catalog does not become an automatically supported input to existing plan validators. Inspect the actual validator interfaces. Record catalog/schema/link findings under the documentation gate; do not claim a new parser exists or edit a catalog merely to satisfy an unrelated command.

Freeze full source SHA, reference candidate revision, production build identity, applicable screen/journey/state IDs, viewport matrix, fixture identity, backend capability profile and required result classes. No visual result from a different branch or earlier screenshot silently transfers to this candidate. Confirm whether the selected deliverable is planning/reference work or a production UI migration.

## 2. Gate map

The machine-readable catalog owns exact dependencies and required scenario IDs. The table defines the evidence intent of each supplemental gate; it does not mark its prerequisites complete. DSN-G00 uses the planning_baseline evidence profile: Q01/Q04/Q06 mean baseline/reference coverage, and Q18 means the scoped first-reference decision. Recorded current production defects may remain open. It does not require the redesigned runtime or supply its acceptance. DSN-G01 onward use the implemented_ui evidence profile for the applicable implemented scope.

| Gate | Phase | Required evidence focus |
| --- | --- | --- |
| DSN-G00 | Evidence and design decisions | Current source/route inventory, historical-vs-current evidence labels, issue mapping, source/prototype boundaries, no conflicting design authority, exact bounded agent packets. Documentation inspection only cannot accept production behavior. |
| DSN-G01 | Brand and visual foundations | Token naming/alias migration, both-theme semantic contrasts, font fallback, type/spacing roles, populated reference compositions and owner-scoped direction record. Proposed colors are measured only when rendered/checked. |
| DSN-G02 | Shared components and interaction states | Component state matrix, labels/keyboard/focus, dialog/picker semantics, error/draft/unknown states, target-size and contrast checks, shared primitives used by actual screens. |
| DSN-G03 | Shell, navigation and first use | Existing deep links and Back, workspace switching, role-aware navigation, drawer/menu keyboard flow, first-use manual path, theme/density preference and minimum/zoom layouts. |
| DSN-G04 | Home and Assistant | Q01–Q03, Q07, Q15–Q17: request transfer, attachments/context/privacy, quote vs paid admission, streamed/pending states, uncertainty and task-bound input behavior. |
| DSN-G05 | Work, Mission and review | Q04–Q07, Q15–Q17: filter/pagination/return, exact task and candidate revisions, dependencies, deliverable and QA meanings, review/rework, #114 hierarchy and #139 zoom regression. |
| DSN-G06 | Team, Agent Studio and Skills | Q08, Q12, Q15–Q17: role setup, capability/readiness distinction, exact Agent/Skill history, safe test-session entry, configuration return and denied fields. |
| DSN-G07 | Knowledge and Memory | Q09, Q15–Q17: authorized search, source/detail/download, revision/provenance, private/shared/expired states, feature-gated future Memory, graph/list equivalence. |
| DSN-G08 | Routines and Workbench | Q10–Q11, Q15–Q17: actual routine profile and consent, occurrence states, pending/unknown result, sandbox/artifact provenance, truthful QA and no fabricated action-capable browser. |
| DSN-G09 | Settings, models and access | Q03, Q12, Q14–Q17: contextual remediation, exact model/price/allowance and credentials UI, role/session/invite state, no secret echo, no unrelated config burden. |
| DSN-G10 | Protocols, GitOps, evaluation and Operations | Q13–Q17: exact supported profile, registry/release/runtime distinctions, evaluation missing/failed/skipped states, scoped diagnostics, unknown cost and accessible technical tables/graphs. |
| DSN-G11 | Integrated product quality and rollout | Full Q01–Q18 coverage for supported capabilities, complete screen/viewport coverage, representative-user sessions, owner design decision, upgrade/deep-link preservation, exact integrated source and rollback evidence for the UI rollout. |

The catalog separately requires owner/reference review when an intermediate phase materially changes the selected reference. That conditional review does not silently add Q18 to every intermediate required-case set; Q18 is explicitly required at G00, G01 and G11. A reference-direction decision does not replace final integrated product acceptance.

Run only dependency-ready and profile-applicable behavior checks. An unsupported future backend stays visibly unavailable and its future integration case is BLOCKED/NOT_RUN with the owning dependency. That is not failure of an intentionally disabled control, and it is not acceptance of the future capability. No DSN gate automatically closes a canonical M0–M9 card.

## 3. Execution profiles and commands

### A. Planning and source profile

Review changed Markdown, skill links, JSON catalog/ledger, proposed tokens and reference artifacts. Check correspondence between card IDs, phase dependencies, actual source paths, locks, screen/state contracts and Codex assignments. Report documentation contradictions as defects. Production behavior checks are NOT_RUN until source exists.

### B. Frontend fixture profile

Use the repository's existing lockfile and supported toolchain. Inspect the actual package scripts before running their current equivalents. Known baseline commands include:

    npm --prefix apps/web ci
    npm --prefix apps/web test
    npm --prefix apps/web run build
    python3 scripts/check_public_language.py
    git diff --check

Use the relevant current plan/documentation commands when the assigned change affects them. Capture commands, environment and exit status; an unavailable dependency is BLOCKED, not PASS. Do not update expected screenshots, assertions, thresholds or fixtures merely because the implementation differs. A deliberate contract change needs its linked design decision and new candidate evidence.

Serve the actual production build on loopback. Existing browser entry points include smoke_workspace_recovery_browser.py, smoke_ux1_accessibility_browser.py, smoke_ux1_responsive_data_browser.py and smoke_workspace_assistant_browser.py. Read their current arguments and fixture assumptions before choosing the subset. Historical recovery fixtures may encode the old visual composition; update them only against the explicit new contract and preserve old records. Add meaningful missing coverage for changed behavior; do not build a parallel browser framework by default.

Use one versioned fictional corpus across before/reference/after captures. Freeze dates and unstable activity where the harness supports it; identify any uncontrolled timing. Exercise actual route entry, action, result and Back. A static image comparison cannot prove focus, network races, data binding or persisted state.

### C. Disposable service profile

Use a private isolated Local or secured test installation with fictional Workspace/Project/users and actual current API data. Never reset a user's existing installation. Confirm frontend controls reach their intended endpoint and respect current backend authority. Reuse scoped SQLite/restricted PostgreSQL coverage for changed bindings when necessary; visual source changes alone do not require unrelated database migrations.

Read-only/fixture UI checks must not initiate paid model calls, external messages, production writes or release promotion. A separately assigned live-service case identifies its authorization, finite allowance and environment. Unsupported external service or absent credentials are explicit blockers; do not substitute a synthetic result under the same evidence class.

### D. Human accessibility, usability and owner review

Execute the finite matrix and rubric in ACCESSIBILITY_AND_VALIDATION.md. Record real zoom separately from device emulation. Exercise keyboard and available screen-reader combinations through entire processes. Run the formative-user session protocol, record prompting and wrong turns, and retain the actual owner's decision on the named candidate. A passed build or internal reviewer opinion cannot supply owner brand acceptance.

## 4. Required adversarial cases

For each applicable changed path, include the following concrete risks in addition to its positive scenario:

1. Switch Workspace or identity while old list/detail/search requests are pending. Late responses must not repaint previous private content or update the new context's draft.
2. Revoke source, Project or review authority while an inspector is open. Remove unavailable content and disable stale mutation authority; previously downloaded bytes are not described as remotely erased.
3. Replace an artifact/Task/contract/review candidate after preview. Confirmation targets the current exact reviewed identity or fails with a useful conflict, without silently approving the replacement.
4. Lose the response after submitting. The UI shows uncertainty and current-state inspection, preserves request identity where the API supports it and never promises that retry is a harmless fresh action.
5. Return a 5xx for the same authorized list and a 401/403 for another read. Stale authorized content and access denial have different handling; partial pagination is distinct from an empty collection.
6. Change model price/capacity/preset or quote context before confirm. The prior consent cannot silently start a differently priced/configured Run.
7. Produce a question, paused Run, unsettled output, failed QA or reported-only completion. None becomes an attachable/accepted result through visual status simplification.
8. Use a viewer or non-independent reviewer. Hidden and disabled controls agree with current authority; explanatory text does not disclose denied object metadata.
9. Enter long Persian/English mixed text, long URLs/hashes and multiline errors. Preserve authored content and correct reading direction without changing the product into an unplanned full RTL localization.
10. Use keyboard, 200% zoom, 320px reflow and a sticky composer/action bar. Focus and current action remain reachable; Escape/Back restore a meaningful context.
11. Resize between list/detail or desktop/mobile while a draft is dirty. No duplicate mounted composer, lost file selection or double submission occurs.
12. Encounter a feature whose backend remains planned. Render a truthful supported/unsupported boundary and no fake progress, result, registry installation, release activation or evaluation success.

Keep the Work mobile search hierarchy case from #114 separate from the #139 zoom source correction. Reproduce both on the new exact source, retain their prior evidence and record any new owner decision. Do not close a broad refinement issue from a single passing overflow check.

## 5. Evidence and return contract

Return a compact matrix for the assigned cards/gates: source integrated; applicable checks; PASS/FAIL/PARTIAL/BLOCKED/SKIPPED/NOT_RUN counts; source/fixture/service/human evidence classes; unresolved production defects; exact reproductions; next owner. Counts must reflect executed cases, with applicability decisions listed separately.

Each defect names route, role, source SHA, viewport/theme/zoom, input/record revision, steps, expected behavior, observed behavior and sanitized artifacts. Prefer one focused reproduction over an unsorted dump. Never record private workspace content or tokens in public reports.

Preserve the original 171-card program, historical FND-05 decision and existing accepted evidence. Record DSN progress in its supplemental ledger. If evidence also satisfies an original UX card, explicitly map the exact criterion and obtain the normal independent acceptance decision; do not infer acceptance by matching a screen name.

Continue independent ready checks after a failure and keep blockers distinct. Do not change production code, fabricate a screenshot, skip a security case to obtain a pass, promote main or publish a release. Coordinate a concrete production defect with ChatGPT and return its exact reproduction. Integrate evidence/test-only changes according to the active Git ownership assignment.

## 6. Copyable assignment

    Agentic Company — Design Program Validation

    Repository: ehsanasadi72/agentic-company
    Integration branch: develop
    Candidate: the coordinator supplies the exact current source SHA and DSN card/gate IDs.

    Read AGENTS.md, DESIGN.md and docs/design/next/README.md, then the assigned
    catalog entries, journey/screen/component contracts, ACCESSIBILITY_AND_VALIDATION.md
    and this handoff. Distinguish planning-only artifacts from implemented UI.

    ChatGPT owns design and production code. You own test sources, tests, builds,
    browser/accessibility/service validation and exact evidence. The owner supplies
    the scoped visual/brand decision. Do not perform production fixes in parallel.

    Inspect actual repository commands and current support profiles. Execute every
    applicable dependency-ready check, preserving historical evidence. Capture the
    full route/action/result/return journey, required exceptions and the defined
    laptop/mobile/zoom/theme matrix. Use fictional records and safe isolated profiles.

    Keep synthetic browser, real service, provider/IdP, human usability and owner
    acceptance separate. Missing/skipped/blocked checks are not passes. Preserve
    #114 and #139 context; do not infer final design acceptance from either.

    Record exact SHAs, commands, results, sanitized captures and reproductions in
    Git. Update only the coordinated test/evidence/progress paths. Report remaining
    production defects with affected files and steps to ChatGPT. No main promotion,
    production deployment, paid external effect or release publication.
