# End-to-end journey contracts

Status: future redesign requirements, not observed acceptance. Baseline: d204b06d15038c7e1f758fe3faacf9e3827002fd. Each journey reuses current authoritative operations. Where a step needs an unfinished backend profile, label that variant blocked on the named program card and implement only the supported route; do not simulate success in production.

## Contents

- Shared scenario and packet rules
- Journey index
- J01–J08: everyday work
- J09–J16: recurring work and administration
- Evidence and handoff

## Shared scenario and packet rules

Use one synthetic **Preview release brief** across the principal screens: two versioned source documents, a researcher, a writer, an owner, an independent reviewer, one Mission, a few Tasks and an exact Markdown deliverable. Reuse the repository's existing synthetic Workspace conventions; fixture creation and runtime execution belong to Codex. The display copy must identify synthetic references when used outside a running fixture installation.

Prepare these data variants for the same object identities: fresh keyless workspace; populated work; long English/Persian mixed content; missing prerequisite; current output awaiting review; stale revision; access revoked; recoverable read error; uncertain mutation/provider outcome; archived workspace. Do not use a polished empty mockup as the sole visual reference.

Every assigned journey packet freezes: source SHA, actor/role, route, starting record versions, primary job, screen IDs, supported actions, exact resulting record, return destination, reachable failures, viewports, acceptance owner and explicitly blocked variants. One implementing agent owns a bounded path, not the entire application.

## Journey index

| ID | User job | Screens | Main canonical alignment |
| --- | --- | --- | --- |
| J01 | Enter a workspace and record useful manual work | S01/S02/S03/S07/S26 | M1, UX-01/03/06/07/09 |
| J02 | Keep a request while resolving model setup | S03/S04/S19 | M1, UX-07; RUN-02/07 |
| J03 | Turn an approved request into an inspectable result | S04/S08/S09/S05 | M2, A-03..08, DEL-02..05 |
| J04 | Understand and recover blocked native work | S05/S07/S08 | RUN-04/05/06, A-09 |
| J05 | Make an exact independent review decision | S12/S09/S08 | DEL-03/06, A-08/10 |
| J06 | Prepare and inspect a specialist | S13/S14/S17/S19 | M3, ORG-01/06, UX-17/18 |
| J07 | Import, find and cite authorized source content | S15/S27/S04 | KNW-01/02/03, CTX-01 |
| J08 | Inspect, correct and forget reusable memory | S16/S15/S04 | CTX-03, A-15, Native Memory mapping |
| J09 | Configure and follow a bounded routine | S11/S12/S05/S09 | AUTO-01..06 |
| J10 | Inspect a coding/workbench result and its QA | S28/S07/S09 | CAP-01..04, TOOL-03, DEL-06, A-12 |
| J11 | Configure model spend and handle uncertainty | S19/S05/S24 | RUN-07, OPS-01/02/07 |
| J12 | Administer access and observe revocation | S20/S26/S02 | ORG-04/05, E-IDN-01..04 |
| J13 | Inspect and configure a supported tool connection | S21/S14/S05 | TOOL-01/04/05, E-MCP/E-INT, A-13/14 |
| J14 | Review and evaluate a configuration change | S22/S23/S14 | E-VER/E-MR/E-REL/E-CI, A-16 |
| J15 | Diagnose an incident without losing work truth | S24/S05/S25 | OPS-03..10, E-OPS-01/02 |
| J16 | Find, switch and return without scope confusion | S02/S06/S15/S26/S32 | API-01/02, KNW-03, UX-02/05/09 |

The mapping locates existing requirements; it neither changes card IDs nor claims that one journey completes every listed card.

## J01 — Enter and record useful manual work

**Actor and entry:** authorized owner/editor from / or an existing Workspace Home; no model connection is required. A reader sees the collection and an accurate explanation when creation is unavailable.

**Path:** choose an authorized workspace or create one using the existing form → identify its purpose and available work → choose Create task → enter title/outcome and only genuinely required fields → save → open the durable Task detail → return to the same Work collection.

**Composition:** Workspace directory prioritizes workspace name and recent permitted context. Home exposes one clear start/continue action. Task creation is a focused form; Project/Goal/Agent setup is progressive and optional when the domain allows it. Saving must say what was recorded and whether anything executed.

**Failures and return:** retain valid input on validation/network error; prevent duplicate pending submits using the existing request identity. An uncertain save opens a read/reconciliation path before creating a new identity. Archived scope shows read-only history. Direct creation and detail links work without a prior Home visit.

**Observable completion:** the user can locate the saved Task, name its owner/status and explain that manual recording did not invoke a model. Codex exercises the real write; the design reviewer checks clarity and focus/return behavior.

## J02 — Resolve setup without losing the request

**Actor and entry:** Assistant user with a draft and optional selected sources/attachments; a model prerequisite is missing or changed.

**Path:** compose request → inspect action-specific readiness → follow the authorized exact Settings link → complete only the missing setup or leave it saved → return to the preserved request → refresh quote/context → explicitly confirm the current request.

**Composition:** request text remains the anchor; setup is a clear blocking card with one next action. Show provider/model, information to be sent and maximum reservation at confirmation. Long rate tables stay in Settings.

**Failures and return:** identity/Workspace changes invalidate private draft access and confirmation. A changed model, price, capacity, source or attachment requires a current quote; old confirmation is never silently reused. A user without setup authority gets an understandable blocked state and the appropriate owner context without exposing admin secrets.

**Observable completion:** the user neither retypes the request nor mistakes a saved request for execution. The return preserves only current authorized selections. Model execution and cost evidence remain separate from visual acceptance.

## J03 — Request to reviewed deliverable

**Actor and entry:** owner starts the synthetic release brief from Assistant or Mission creation.

**Path:** save request/mission → inspect proposed objective, source versions, criteria, Task responsibilities and limits → review the exact current plan/contract through its supported operation → start the eligible native work → inspect actual progress → open the resulting exact deliverable → submit it to the appropriate reviewer.

**Composition:** Mission leads with outcome and the next meaningful decision. Before a result exists, show the current plan and blockers. After a result exists, show its content/revision first, with Tasks, sources and receipts available beside/below it.

**Failures and return:** uncovered criteria, invalid source, missing owner or changed contract explain why admission is blocked. A child result is not shown as consumed by a parent unless the backend records that use. The full multi-agent/DAG variant remains blocked until its native profile is implemented; the existing bounded Task flow can be evaluated independently.

**Observable completion:** the user can follow request → exact plan → actual Run → exact output → review target. A successful response alone does not close the Mission. The path preserves its source versions and business/execution distinction.

## J04 — Recover blocked or interrupted work

**Actor and entry:** owner opens a Task/Run from Work or a direct link after a question, pause, failure or unknown outcome.

**Path:** read the concrete blocker and last confirmed step → inspect the supported next action → answer a Task-bound question, review a new-attempt quote, resume a valid checkpoint when supported, or request reconciliation → read the confirmed new state → return to the prior collection.

**Composition:** put the blocker and exact next action above technical history. Show question text as input required, not as a deliverable. Explain whether continuing creates a new attempt or continues the current attempt. Preserve the prior attempt as readable history.

**Failures and return:** a paused/unknown Run is not automatically retryable. Disable stale quotes, unauthorized controls and exhausted limits with specific reasons. Unknown provider/effect outcomes retain their operational meaning and cost reservation. Same-attempt Task continuation follows the existing RUN-06 contract and must not be enabled merely by redesigning the button.

**Observable completion:** the user can explain what is safe to do next, what previous work is retained and whether new cost is authorized. The UI never initiates a second action just because a request timed out.

## J05 — Review the exact result

**Actor and entry:** authorized independent reviewer opens Inbox or a Mission output link.

**Path:** choose the decision item → identify decision type, exact revision and author → inspect candidate content/diff, relevant criteria and evidence → record the supported decision → read the confirmed outcome → return to the same filtered queue position.

**Composition:** artifact content is the main surface; decision scope, revision and consequences remain visible near the action. Review comments and optional request-changes fields do not obscure the result. QA, advisory review, document acceptance and external-effect permission have distinct labels.

**Failures and return:** revised target invalidates pending confirmation. Denied evidence is withheld. A missing required check explains the blocker. Failed submission retains allowed feedback; uncertain response checks the recorded decision. If the item leaves the queue, the return announces the change and keeps neighboring context.

**Observable completion:** the reviewer can name what was approved and what that approval does not imply. Acceptance of one revision never transfers to another; a review button cannot fabricate backend evidence.

## J06 — Prepare a specialist

**Actor and entry:** administrator/editor opens Team or a readiness link for a missing specialist configuration.

**Path:** choose an existing profile or permitted preset → define role → inspect model, Skill, knowledge and tool requirements → configure the supported bindings separately → inspect action-specific readiness → optionally request one explicitly quoted synthetic test session → inspect the actual result → return to the original blocked work.

**Composition:** profile begins with role, supported abilities, readiness and actual recent work. Configuration is a focused secondary destination with grouped tabs/sections; an org chart is optional context.

**Failures and return:** a saved profile is not shown as ready by default. Capability discovery, a grant, Skill activation and a successful test are distinct. Missing model or disabled/expired tool scope leads to its actual setup path. No default paid probe runs on profile open.

**Observable completion:** the owner can distinguish role definition, configuration and observed capability. The original task remains reachable without losing its draft or selected Agent identity.

## J07 — Source import, discovery and citation

**Actor and entry:** authorized Knowledge user chooses a supported file/source profile.

**Path:** select input → inspect supported type/size/scope → submit the existing import → follow actual stages → open the committed source revision → search or select an exact excerpt → inspect it in Assistant context → open the citation again from a result.

**Composition:** imports show filename, scope and real lifecycle state. Source content leads; revision/provenance/access are compact secondary information. Search results identify kind and authorized snippet.

**Failures and return:** failed replacement preserves the previous valid revision; unsupported formats are refused before an implied successful import. Revoked or changed sources invalidate citation/context selection. Search may report partial coverage; it cannot invent global totals or semantic capability.

**Observable completion:** the user can explain which revision is available and which exact content will be sent. A file upload completion is not labeled indexing completion unless recorded.

## J08 — Inspect and control memory

**Actor and entry:** owner opens Memory from Knowledge or stages a supported proposal from a completed response.

**Path:** inspect content, scope, kind, source and exact revision → accept/edit/reject a supported proposal or edit an existing record → inspect the resulting record and context eligibility → expire/forget through the existing operation → observe authorized visibility change.

**Composition:** list/content view is primary; relationship graph, timeline and advanced provenance are optional views. Show whether text is source-backed, inferred or reviewed according to actual metadata. Sharing is a distinct action.

**Failures and return:** a forgotten/revoked source invalidates dependent access under the backend policy. Rejected proposals never look active. Advanced recall, consolidation, semantic conflict resolution and team memory stay explicitly planned until their Native Memory cards are enabled and accepted for the relevant support profile.

**Observable completion:** the user understands what is remembered, where it came from and who can use it. UI confirmation never promises physical deletion of backups or external copies.

## J09 — Create and follow a routine

**Actor and entry:** authorized owner chooses Routines from Work/Goals.

**Path:** define outcome and allowed inputs → inspect supported model/tool/Project profile → choose trigger and limits → view concrete schedule/timezone preview → review exact version → activate through the supported consent path → inspect occurrences, blockers and outputs → pause or revise.

**Composition:** use a progressive builder with an always-readable review summary; keep version, next occurrence, allowance and current activation state visible. Occurrence history links to actual Runs/output candidates.

**Failures and return:** template review does not itself mean dispatch. Unsupported Project/tool/event variants are visibly unavailable. A revision creates a new draft rather than silently changing the active version. Unknown outcomes, overlap and exhausted allowance explain why no new occurrence starts.

**Observable completion:** the user can distinguish a draft, reviewed template, enabled schedule, actual occurrence and published output. Advanced multi-step workflows remain gated on their native contracts.

## J10 — Coding, Workbench and independent QA

**Actor and entry:** developer/reviewer opens a Task's supported code or Workbench action.

**Path:** inspect exact source and allowed profile → request/stage the supported candidate → inspect file set/diff → make the appropriate review → follow real job state → inspect verified output and its source/image/receipt identity → inspect separate QA evidence → make the exact permitted decision.

**Composition:** result/diff uses the main width. Source revision, file list, job state and QA are separate compact regions. Terminal-like styling is limited to actual output; no synthetic running terminal appears.

**Failures and return:** unavailable runner, unsupported command/browser mode, changed file set, expired grant or unknown job result has a named blocker. The current fixed offline Workbench profile must not be represented as a model-callable live terminal/browser. Applying a patch does not imply passing QA or deployment.

**Observable completion:** the reviewer identifies the changed bytes, the tested revision and what remains unverified. A new revision requires its own applicable evidence.

## J11 — Model spending and uncertainty

**Actor and entry:** administrator configures a connection/model or follows a budget blocker.

**Path:** save connection → register/select supported model → declare capacity and prices → set applicable budget → assign explicit preset/profile → return to exact quote → inspect reserved/reported/settled/unknown amounts → use the supported unknown-outcome administration path when necessary.

**Composition:** separate connection, model capability, pricing, assignment and budget. Explain currency and scope beside numeric inputs. A status summary links to precise remediation.

**Failures and return:** no hidden model fallback after confirmation. Changed pins require refreshed quote. Unknown provider outcome is not zero cost or failed-with-no-charge. Secret replacement never exposes the saved secret or treats rotation as request reconciliation.

**Observable completion:** the operator understands the maximum authorized reservation and can distinguish it from actual reported cost. The UI preserves native accounting semantics.

## J12 — Access, invitations and revocation

**Actor and entry:** Workspace administrator or invited user enters the existing Access/session path.

**Path:** inspect current identity and role source → create/accept a scoped invitation or preview a supported mapping change → review the exact effect → record it → inspect current membership/session state → verify subsequent UI projection reflects revocation.

**Composition:** separate people, invitations, identity mappings, sessions and service principals. Show manual versus managed role source. Do not display a service principal as a human reviewer.

**Failures and return:** expired/used invitation, changed mapping, missing group, denied role, IdP unavailability and revoked session have distinct safe states. The supported managed role profile is explicit; unsupported privileged role automation is not enabled by a new dropdown. Scoped views clear when access changes.

**Observable completion:** the administrator can identify whose authority changed, the source of that authority and when a current access check is required. No historical screenshot establishes revocation timing.

## J13 — Tools and supported protocols

**Actor and entry:** administrator opens Tools/Protocol Studio; an Agent owner follows a grant blocker.

**Path:** inspect configured connection and exact support profile → discover approved catalog → review version/schema/scope → create the supported grant separately → inspect effective capabilities → invoke only through an authorized native path → open the redacted receipt/diagnostic.

**Composition:** connection health, discovery, installation, grant and usable invocation are separate fields. Show negotiated transport/version and explicit limitations in technical detail without overwhelming the everyday work path.

**Failures and return:** schema drift, revoked grant, wrong audience, expired session, unsupported transport and unknown external outcome produce different blockers. A2A observation is not work delegation; ACP diff observation is not a full IDE lifecycle; mock conformance results never appear as live evidence.

**Observable completion:** the operator knows which concrete capability can run and who authorized it. Previewing a request does not execute it.

## J14 — Configuration change, evaluation and release

**Actor and entry:** author opens contextual history or native configuration versions.

**Path:** inspect current typed resource/revision → create a candidate change on the supported branch → inspect exact diff/dependencies → run the supported evaluation through its explicit owner → independent review → merge exact candidate → inspect release/channel state → perform activation or rollback only where the backend profile supports it.

**Composition:** sequence the workbench around Change, Evidence, Review and Release. Keep candidate identity and current stage visible. Resource History remains accessible in Agent/Skill detail; users need not start in an administration table for every comparison.

**Failures and return:** stale head, conflict, failed/not-run check, revoked reviewer, unsupported resource adapter and unavailable runtime activation each block the corresponding step. Current validation-channel selection must retain that label and must not become Activate production in the redesign.

**Observable completion:** the reviewer can explain which exact tree changed and whether it is merged, evaluated, released or active. General Arena and live canary variants remain gated on M7 source and evidence.

## J15 — Diagnose and recover

**Actor and entry:** authorized operator follows a concrete work blocker to Operations.

**Path:** identify affected Workspace/Run/job → inspect recorded state and correlated evidence → distinguish queue, worker, provider, tool, settlement or permission failure → choose a supported read-only diagnosis or explicit recovery action → inspect confirmed outcome → return to the original work.

**Composition:** lead with actionable incidents and scope. Show worker/queue/capacity data as evidence, not a decorative health score. Advanced traces and exports are bounded, redacted and role-aware.

**Failures and return:** missing telemetry is Unknown/unavailable, not Healthy. Restore acknowledgement, credential maintenance and irreversible cleanup remain their existing operator workflows. Retention preview promises no reclaimable bytes if the current backend does not support purge.

**Observable completion:** the operator can locate the last confirmed state and a supported next step without accidentally repeating an external effect or discarding evidence.

## J16 — Find, switch and return safely

**Actor and entry:** any authorized role uses global/local search, a saved direct link, browser history or the Workspace switcher.

**Path:** locate an authorized object → open its stable destination → inspect/action as permitted → return to the same list context → switch Workspace or identity → see only the new scope's state.

**Composition:** search indicates its scope, filters and coverage. Breadcrumbs name the owning object/collection; the shell consistently identifies the Workspace. Loading and stale content never look like the new scope's data.

**Failures and return:** no-results differs from unavailable index; inaccessible target provides a safe route back. Pending responses from the previous identity cannot repopulate the UI. Back/Forward does not repeat mutations. Long content, keyboard navigation, 320/390px and 200% zoom retain the primary job.

**Observable completion:** users can predict where they are and recover their place. Search does not leak inaccessible snippets, counters or titles.

## Evidence and handoff

Designers record proposed flow and source-based constraints. Implementers record changed source and compatibility. Codex owns test implementation/execution, browser observation, build, fixture/service/DB gates and evidence. Representative users and the owner provide usability/brand decisions. These are distinct records.

For each journey, retain the exact source SHA, fixture version, role, start/end routes, viewport/theme/input method, observed steps, result, failed/skipped/blocked cases and artifact references. A static design plate is a proposal, a screenshot is a visual observation, and neither is proof of a backend mutation or product-wide acceptance.

Use [Screen contracts](SCREEN_CONTRACTS.md) for screen anatomy and [Accessibility and validation](ACCESSIBILITY_AND_VALIDATION.md) for shared verification criteria. The design program ledger tracks new work separately from the original 171-card acceptance ledger.
