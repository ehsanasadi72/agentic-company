# Visual composition blueprints

Status: **proposed, synthetic and not implemented**. These static SVG diagrams make the redesign direction reviewable. They are hand-authored composition artifacts, not screenshots, interactive prototypes, observed user results or owner acceptance. No renderer, browser, test, build or deployment was run to produce them.

## Read the diagrams

| Blueprint | Purpose | Important composition decisions |
| --- | --- | --- |
| [Work desktop](blueprints/work-desktop.svg) | 1440×900 desktop queue | One Work heading, one contextual search, filter control, List/Board choice, loaded-scope count, clear owner and state in every row. No second Work queue title or boxed summary before the rows. |
| [Work mobile](blueprints/work-mobile.svg) | 390×844 compact queue | Drawer navigation and global search trigger in the shell; one task search; essential owner/state retained in stacked work items. The first item follows the short toolbar rather than a second permanent search section. |
| [Assistant desktop](blueprints/assistant-desktop.svg) | 1440×900 conversation and response | Readable request/response, composer near the conversation, optional 320px context rail, explicit distinction between saving a request and confirming a model send. |
| [Review desktop](blueprints/review-desktop.svg) | 1440×900 exact document review | The document leads. A 320px decision rail identifies the exact revision and evidence; document review and functional QA remain separate; actions name their consequences. |

![Proposed Work desktop composition](blueprints/work-desktop.svg)

![Proposed Work mobile composition](blueprints/work-mobile.svg)

![Proposed Assistant desktop composition](blueprints/assistant-desktop.svg)

![Proposed document review composition](blueprints/review-desktop.svg)

## What is fixed by the proposal

The diagrams use the geometry and semantic direction in [Design system](DESIGN_SYSTEM.md): 240px expanded desktop navigation, a restrained shell, 44px standard control frames, one primary work region, readable body text and warm neutral/teal styling. The segmented selection fill is inset inside its 44px control frame; the fill's visual height is not a proposed smaller hit target. The optional right rail appears only while the main region retains usable width.

The Work diagram specifically addresses the known hierarchy problem: the scope is visible in the shell, the page has one heading, global search is a shell entry, task search is local, and the task rows remain the main information. Counts are explicitly loaded-row counts. The mobile composition preserves the owner and precise state instead of hiding them to make rows artificially short.

The Assistant diagram shows a private conversation and a recorded-response example. The synthetic sources and Project context do not grant access or prove a provider was called. Its Save request action illustrates the existing save-versus-send boundary; actual endpoint/quote behavior remains governed by the selected screen contract.

The Review diagram illustrates one document decision. The sample hash, revision, text and participants are synthetic. Its source list is evidence context, not a QA certification. Implementers must use the exact current domain projection and reject stale/unauthorized decisions.

## What remains a future design/validation task

- These are selected composition diagrams, not a completed screen library. The catalog and [screen contracts](SCREEN_CONTRACTS.md) cover the remaining surfaces and states.
- Dark mode is specified in the token proposal and design system but has no rendered plate in this set. Do not infer dark-mode visual acceptance.
- A 390px static composition does not prove 320px, 200% zoom, text resizing, virtual-keyboard behavior or mobile interaction. Those remain explicit Codex checks.
- Fonts use an Inter/Arial fallback in SVG. Production uses the existing bundled Inter/Vazirmatn stack. Text wrapping, intrinsic control sizing and font metrics require actual browser evidence on the implemented source.
- SVG labels are static. Search, filters, rows, buttons, dialogs, keyboard behavior and server authorization are not implemented by these files.
- No interaction, ready state, count or output may be copied into production as fake data. The blueprint's global banner must remain visible wherever the diagram is presented as a design artifact.

## Implementation handoff

Assign the relevant card with this diagram's path and Git revision, the matching screen/journey and CMP IDs, and a real supported fixture. Treat the diagram as composition guidance while the [component contracts](COMPONENT_CONTRACTS.md) supply interaction semantics and [accessibility/validation contract](ACCESSIBILITY_AND_VALIDATION.md) supplies the evidence requirements.

Before a card is called visually accepted, Codex must capture the implemented normal path and reachable exception states from the exact candidate. Compare like-for-like content and viewport, record actual substitutions where the backend lacks a field, and obtain the appropriate recorded visual review. Historical FND-05 evidence and a merge of these diagrams do not establish that acceptance.
