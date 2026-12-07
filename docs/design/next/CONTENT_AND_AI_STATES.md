# Product language and AI interaction states

## Contents

- [Voice and information hierarchy](#voice-and-information-hierarchy)
- [Action vocabulary](#action-vocabulary)
- [State projection](#state-projection)
- [Consent, cost and uncertainty](#consent-cost-and-uncertainty)
- [Recovery and message templates](#recovery-and-message-templates)
- [Language, density and accessibility](#language-density-and-accessibility)

## Voice and information hierarchy

Use direct English that names the user's work and the next useful action. Prefer `Review draft`, `Choose sources`, `Save task` and `Inspect request` over generic `Submit`, `Execute`, `Optimize` or congratulatory AI copy. Retain the exact endpoint meaning. A button label is not a new domain command.

For each visible page, present: **object or outcome → current meaningful state → next permitted action → supporting details**. Show technical IDs, hashes, raw traces, full model/price pins and dependency manifests in accessible detail views unless they are needed for the current decision. A reviewer still needs the target, revision, scope and consequence immediately.

Use one page title. A section heading earns its space by distinguishing a different task or region. Avoid repeating `Work`, `Tasks` and `Work queue` above the same collection. Use helpful first-use guidance once, not a permanent instructional banner over populated work. Avoid decorative activity or progress percentages derived from arbitrary step counts.

## Action vocabulary

| Actual operation | Preferred label | Required nearby information |
| --- | --- | --- |
| Save manual work | Save task | Owner and supported optional scope; saving does not start inference |
| Save Assistant intake | Save request | Where it is saved and its next state |
| Prepare a model quote | Review request | Selected Agent/model, sources, current scope and finite allowance |
| Confirm an actual model admission | Confirm model request | Exact reviewed quote; show the recorded maximum reservation and currency |
| Approve exact Mission plan | Approve plan | Plan revision and effect; contract approval remains separate if the API separates it |
| Start admitted Task work | Start task | Current attempt, supported profile, exact budget and readiness |
| Pause supported Run | Pause after current step | Stop boundary and any already-sent request; do not promise an instantaneous abort |
| Cancel queued work | Cancel queued request | Actual cancellation eligibility |
| Continue verified Task attempt | Resume current attempt | Only when RUN-06 backend support exists for this exact task; show continuation identity and incremental reservation |
| Answer missing input through new attempt | Answer and review next attempt | Previous question, typed answer and new-attempt cost/identity |
| Attach a valid result | Attach output | Exact settled eligible output and current Task version |
| Review document | Review revision | Target revision, evidence, current access and decision scope |
| Accept document | Accept revision | Exact document; not QA, deployment or business-wide completion |
| Request changes | Request changes | Required feedback and exact reviewed revision |
| Review functional QA | Review QA evidence | Exact code/test identity and trusted receipt; selected checks only |
| Save agent/profile configuration | Save changes | Version conflict handling and activation consequences |
| Stage a Skill candidate | Stage candidate | Exact diff/evaluation identity; no automatic activation |
| Merge native configuration | Merge change | Exact candidate, reviewer and branch; merge is not runtime activation |
| Select validation release | Select for validation | Supported channel only; never label it production activation |
| Resolve unknown model cost | Reconcile usage | Authorized evidence and retained outcome uncertainty |

These are recommended copy mappings. Read the actual route/client contract before adopting a label. If one endpoint combines a different set of effects, update the exact card packet rather than misleading the user with this table.

## State projection

Do not introduce a universal `status` enum. Reuse `taskStatus.ts`, `workBoard.ts` and each domain's projection. The UI can summarize the most actionable condition and expose the underlying domains together.

| Domain | Example visible state | Allowed implication | Required distinction |
| --- | --- | --- | --- |
| Saved request | Request saved | Durable intake exists | A model may not have been called |
| Business work | Pending / In progress | Current Task projection | Model execution can be paused or unknown independently |
| Readiness | Setup required / Access changed | One action lacks a prerequisite | Worker heartbeat or configured model is not universal readiness |
| Model Run | Queued / Running / Paused | Recorded native state | Do not fabricate percent complete or time remaining |
| Missing input | Waiting for your answer | A typed current question exists | It is not an attachable final deliverable |
| Output | Draft available / Output attached | Exact eligible bytes/reference exist | Useful content is not independent acceptance |
| Advisory review | Advice reviewed | Advisory decision only | It is not functional QA or release readiness |
| Document review | Revision accepted | Exact revision passed this decision | Another revision requires its own applicable decision |
| QA | Not run / Failed / Passed selected checks | Actual scoped trusted receipt | Passing selected checks is not universal correctness |
| External effect | Prepared / Awaiting approval / Sent / Unknown / Reconciled | Exact effect owner state | A timeout is not proof of failure; cancellation cannot undo a sent effect |
| Cost | Estimated / Reserved / Reported / Settled / Unresolved | Existing accounting projection | Settlement is not proof that the answer or external action succeeded |
| Support | Available / Setup required / Restricted / Planned / Unsupported | Current declared capability | A catalog entry or future screen is not usable execution |

State tone is semantic, not decorative. Use neutral for ordinary pending/inactive data, information for recorded activity, warning for attention/uncertainty, danger for known failure or destructive choices, and success only for the precise successful operation. Include text/icon; color is never the sole cue. Do not hide a failure because another domain reports success.

## Consent, cost and uncertainty

Show essential decision information next to the action: what will happen, relevant data leaving the workspace, responsible Agent/model, scope and the maximum current reservation. Advanced price/capacity snapshots and source manifests remain inspectable. Do not force users through repeated generic confirmations for already valid authority. A changed target, price, selected data or authority requires the existing exact refresh/review path.

Keep USD and Codex-credit quantities separately labeled, with accessible full values and units. Do not silently add currencies, call a reservation actual spend or claim unknown cost is zero. When an admission response is lost, inspect the existing request identity before offering another paid request. Retrying a read is distinct from repeating an effect.

The unknown state should say what is known, what remains uncertain and the one supported next step. Do not replace it with a red error plus generic `Try again`. An operator's reconciliation action has its existing role, exact generation and evidence requirements.

## Recovery and message templates

Templates below contain placeholders, not actual observed results. Replace them only with current authorized values. Do not expose an inaccessible object's title through a helpful error.

| Situation | Suggested message | Action behavior |
| --- | --- | --- |
| Empty work collection | No tasks in this view. | Offer Create task if allowed; otherwise explain available navigation. |
| Filter has no matches | No tasks match these filters. | Clear filters; preserve unrelated scope and search draft. |
| Loading first read | Loading tasks… | Stable lightweight skeleton matching the future layout; no false row count. |
| Refresh failed with authorized previous data | Could not refresh. Showing previously loaded tasks. | Retry read; show last-observed time when real. Do not show cached content after access revocation. |
| Some Home sources failed | Review information is unavailable. Your loaded work is still shown. | Retain independent authorized sources; unknown count is not zero. |
| Missing configuration | A model needs to be configured for this request. | Link to the authorized exact setup location; retain a safe private request draft. |
| Stale model quote | The model or allowance changed. Review the updated request. | Invalidate old confirmation; retain user-authored text and safe selections. |
| Unknown provider result | The provider request may have been sent. Its result is not confirmed. | Inspect request or authorized reconciliation; no automatic resend. |
| Access revoked | You no longer have access to this item. | Remove protected content and late responses; safe return to current queue. |
| Revision conflict | This item changed while you were editing. | Compare/reload through supported contract; preserve the user's own unsent edit separately. |
| Draft has unsaved changes | Keep editing or discard these changes? | Only when actual unsaved local edits would be lost; no generic warning on read-only navigation. |
| Planned capability | This capability is planned and is not available in this installation. | Informational explanation; no enabled fake action. |
| Read-only role | You can view this item. Editing requires an eligible role. | Preserve useful reads and safe explanation; do not offer unsupported grant-request automation. |

Use inline field errors next to the field and a linked form summary when multiple fields fail. Announce async outcomes with appropriate status semantics without repeating full Run logs to assistive technology. Toasts may supplement durable in-context results; a disappearing toast cannot be the only evidence of a consequential action.

## Language, density and accessibility

Keep repository-authored labels English. User names, prompts, titles, output and source excerpts retain their language; apply `dir="auto"` and isolation at content boundaries. Preserve exact code, hashes, URLs and numbers. Full RTL navigation/localization is a separate scope decision, not an accidental result of Persian sample text.

At narrow widths, shorten supporting copy and disclose detail; do not omit identity, meaningful owner, important uncertainty or review scope. Long titles can wrap; a truncated value needs an accessible full-content path. Empty state illustrations are optional and should never delay the primary action or imply live system activity.

Brand language is calm, accountable and specific. Do not call a configuration `an autonomous employee`, claim continuous work without recorded activity, or use marketing language to explain security and failure states. Use the same glossary in onboarding, settings, documentation and exported product descriptions.
