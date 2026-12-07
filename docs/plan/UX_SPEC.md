# Product and UX execution specification

> The owner requested a complete new product redesign plan on 2026-12-07. [The detailed design program](../design/next/README.md) supersedes this document's recovery-only presentation freeze for assigned redesign work. Preserve its domain contracts and historical evidence; use the new screen/journey contracts for future slices.

## Quality bar

The historical recovery direction fixed the workspace-experience-v2 reference and supplied target screenshot as its implementation baseline. The earlier permission to explore a fundamental redesign does not authorize implementers to substitute a new visual direction. Restore its hierarchy, composition, spacing, surface roles and connected journeys while displaying authoritative production records. A palette match alone does not meet this brief. Further visual exploration needs a separately scoped design decision.

Use the existing [redesign specification](../design/REDESIGN.md), reference prototype and root `DESIGN.md` for shared visual roles. FND-05 compares populated Home, Work and Mission with that reference at the same viewport and documents necessary production-data substitutions. Do not produce alternate compositions or silently restyle the product. Keep the seven destinations and established geometry; correct an observable accessibility or responsive defect with a narrowly documented adjustment. Prototype-only output/activity must be replaced by accurately labeled existing records until its backend contract exists.

## Everyday journey

1. Enter an existing workspace or create one with a useful purpose and optional template. A keyless sample demonstrates actual manual work.
2. State the desired outcome in one clear request entry. Pick a specialist or context only when the intent requires it; preserve the draft across setup.
3. See what will happen: proposed work, responsible roles, sources, bounded access/cost and any necessary decision.
4. Start authorized native work. Follow recorded progress, meaningful waiting reasons and a visible next action.
5. Open the actual deliverable, its revision and sources; inspect supporting tasks and receipts as needed.
6. Approve the stated decision or request a change against that exact revision. Return to the previous queue with context preserved.
7. Save a successful reviewed process as a bounded routine when repetition is useful.

## Screen contracts

| Surface | Default composition | Capabilities that remain discoverable | What must move out of the primary path |
| --- | --- | --- | --- |
| Workspace directory | Useful workspace list, last work and one clear creation action | Templates and keyless example, owner/access context | Oversized empty hero without a next step |
| Home | Outcome entry or continuation; decisions and blockers; meaningful recent work | Start task, plan mission, inspect output, prepare a needed agent | Zero-only metric walls, deep architecture map and unrelated provider diagnostics |
| Assistant | Readable conversation plus structured proposal/output; responsive history/context | Named specialist, attachments, selected sources, cost/preflight, run inspection | Mandatory conversation-title/project form before the simple path; repeated nested panels |
| Work | Compact toolbar and scannable list/board; clear filters and state | Tasks, Projects, Missions, Goals; owner/dependency/attention; add work | Always-expanded filter form and redundant descriptions on every row |
| Task/Mission | Outcome, owner, current plan or real deliverable; next decision | Linked tasks, discussion, versions, evidence, dependency graph, run controls | Raw execution/configuration detail ahead of the user's output |
| Inbox | Why this needs you; exact target/revision; preview and consequences | Approve/reject/request changes according to the actual kind, jump to evidence | Generic approvals detached from scope; skill-improvement administration mixed into ordinary decisions |
| Team/Agent Studio | Role, supported abilities, readiness and recent work; normal Add agent | Identity, model assignment, skills, context, tool grants, test session, version history | Org graph and configuration-only profile language as the sole entry |
| Knowledge | Browse/search, selected source content and revision/provenance | Import, access, citations, memory, expiry/forgetting and skills where appropriate | Wide empty inspection panes and technical metadata before content |
| Settings | Purpose groups: Models, Access, Tools, Operations, Workspace | Exact blocker remediation, grants, spending, workers/recovery, lifecycle | One giant accordion of admin internals with unrelated refresh buttons |

## Visual system

Use a readable text-plus-icon desktop sidebar, strong workspace identity and one clear page heading. A compact mode is a saved preference. At laptop width, collapse secondary context before compressing the main reading area. On narrow screens, show one useful panel at a time and preserve navigation/focus history.

Use semantic tokens for page, surface, raised surface, text, muted text, border, focus, action and status. The reference’s established visual direction uses warm neutral light surfaces, restrained teal action emphasis, an ink navigation area and a graphite dark counterpart. Verify its established semantic roles in the reference-aligned multi-screen compositions; do not add a second CSS theme alongside the current production tokens.

Initial implementation targets: body text 14–16px; metadata normally 12–13px; page headings around 28–32px; 4/8/12/16/24/32 spacing roles; readable prose/form width around 640–800px; work queues can use more width. These are tested design targets, not hard values for every component. Avoid long lines, nested border boxes, five equal empty columns and walls of identical primary buttons. Use measured contrast and visible focus; color never carries status alone.

A prominent action names the result it causes. Cancel is nearby and visually secondary. Entered content survives recoverable errors. Search/filters show applied scope and support clearing. Empty workspace, no matches, unavailable data and failed refresh have different messages. A disabled action explains the missing prerequisite when doing so is safe.

Keep English product labels while preserving the language of authored content. Use the existing font stack and appropriate automatic direction/isolation for names, messages, source text, links and identifiers. Do not create a full RTL product mode as an accidental side effect.

## Native capability discovery

Show a role in plain language and a small list of supported abilities: for example, inspect selected sources, draft a document, review a specific change. Explain missing readiness in the context of the intended action. An enabled profile, discovered MCP catalog or live worker heartbeat is not a promise that the requested capability can run.

A compact local command menu initially finds pages and permitted actions. Federated record search is a later server-backed task. Work details and Agent Studio should link to filtered actual records; do not present an unfiltered workspace list as a specialist's work history.

## Collaboration and outputs

The mission is the shared context for discussion, inputs, responsibilities and output revisions. A mention chooses an authorized participant; dispatch remains a separate typed action with normal preflight. Private conversations do not become team-visible because they link to work. Deliverables lead when present; the plan/current step leads before a deliverable exists.

Preview safe text/Markdown first. Code diffs and QA retain dedicated viewers. New formats require actual export/rendering capability. Every review displays the exact revision and what acceptance means. A new revision preserves past feedback and requires its own relevant decision.

## Validation scenarios

Use the same synthetic release-brief scenario for baseline and redesign. Test a fresh keyless workspace, a returning user with work, missing model setup, price/context changed before dispatch, a slow or failed provider, worker restart, revoked source, unknown external result, stale review, long content and an archived workspace. Do not optimize only the all-empty state.

Required compositions: Home, Work, Mission, Assistant, Inbox and Agent Studio. Reference viewports: 1366×768 laptop, 1440 desktop, 1024 medium, 390 and 320 CSS pixels; include 200% zoom and both themes for shared styling changes. Boards/diffs can have an intentional contained horizontal region; the whole page must not overflow. Keyboard users can start the main action, inspect the result, decide, and return without a focus trap or lost row.

Usability checks are proposed acceptance targets, not results: a first-time tester can identify the starting action without coaching; a returning tester can explain what needs them; a reviewer can locate the right output and describe the decision's scope. Record wrong turns, help requests and time to locate the output. Separate provider wait from interaction comprehension. Use a small representative group for directional feedback, then repeat critical failures after fixes; do not claim statistical proof from a few testers.

## Production migration rule

Apply shared primitives first, then migrate complete screen journeys. Keep old URLs and effect APIs working. Where the prototype assumes a missing backend contract, ship an honest existing-data presentation until that contract is implemented. Production acceptance requires actual records and actions; a synthetic interactive reference and a screenshot alone are insufficient.

