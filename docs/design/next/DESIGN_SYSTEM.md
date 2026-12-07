# Product design system — next redesign

Status: **proposed implementation contract; no production migration or visual acceptance claimed**. Source inspected: `d204b06d15038c7e1f758fe3faacf9e3827002fd`. The owner's December 7, 2026 instruction authorizes a new, whole-product redesign program. Historical recovery screenshots and contrast records remain evidence about their own source revisions.

## Contents

1. Visual direction and practical quality bar
2. Geometry and responsive composition
3. Typography and authored content
4. Color and token migration
5. Density, borders, icons and motion
6. Content hierarchy and action hierarchy
7. States and capability truth
8. Implementation boundaries and review handoff

## 1. Visual direction and practical quality bar

Design a calm, precise professional workspace whose main content is the user's work. Retain recognizable teal identity, a dark navigation surface, warm neutral light mode and a graphite dark mode. Strength comes from hierarchy, proportion, readable text and intentional grouping. A new palette alone does not satisfy this program.

The recommended direction is one product: a restrained shell, a generous primary work surface, crisp rows, legible documents and a contextual decision area. Use color for selection, priority and state with a visible text label. Treat graphs, raw traces, full model configuration and low-level provenance as contextual detail. The user must still reach them from the relevant work object.

| Attribute | Required visual result | Avoid |
| --- | --- | --- |
| Professional | Consistent spacing, stable typography, real state and restrained emphasis | Decorative dashboards, excessive gradients, oversized hero headings in everyday work |
| Simple | One clear next action and progressive detail | Configuration fields displayed before the user's objective |
| Attractive | Balanced empty space, readable rhythm and selective accent | An identical bordered card around every paragraph |
| Trustworthy | Exact target, scope, revision and consequences at decision time | Generic green completion badges for different evidence domains |
| Efficient | Scannable queues and preserved working context | Repeated forms, unnecessary page changes or an inspector that discards list position |
| Distinctive | Existing brand mark, consistent teal action grammar and recognizable work anatomy | A new logo, unrelated illustration style or a new visual theme per module |

Reference plates, if supplied in this program, are design proposals with synthetic content. They do not prove functioning endpoints, current populated records or owner approval. Preserve the existing brand asset until a separately recorded brand decision changes it. Render the product name as **Agentic Company** in interface prose; retain existing technical identifiers and import paths.

## 2. Geometry and responsive composition

All dimensions below are CSS pixels at 100% browser zoom. They are implementation defaults, not claims that the current application already uses them. Layout responds to the actual viewport and available content width, not device names or user-agent detection. Zoom naturally crosses responsive breakpoints.

### Shell and content

| Role | Proposed default | Behavior |
| --- | --- | --- |
| Expanded navigation | 240px | Default at viewport width >=1200; user may choose compact mode |
| Compact navigation | 72px | Default from 768–1199; labels remain accessible and tooltips are supplemental |
| Mobile navigation | Drawer, maximum 288px and never wider than viewport minus 32px | Below 768; opened by named navigation control; modal focus/return behavior |
| Shell header | Minimum 56px | Grow for text/zoom; do not fix content height so labels clip |
| Content gutter | 16px below 768, 24px at 768–1199, 32px at >=1200 | Use logical properties; no additional nested page gutter |
| Primary reading width | Maximum 760px | Chat messages, prose and ordinary forms; centre within available primary region |
| Detail composition | Maximum 1120px | Outcome + content + optional contextual decision/metadata |
| Queue or comparison width | Maximum 1440px | Tables, boards, pipelines and diff surfaces; no artificial narrow prose width |
| Context rail | 320px | Show beside main only if main retains at least 640px after gutters and gap; otherwise disclosure/drawer |
| Split-view gap | 24px | Reduce to 16px in compact layouts; never squeeze the primary content below its declared usable width |
| Page section gap | 32px | Related subgroup gap 16px; field gap 16px; label/input gap 8px |

Use `minmax(0, 1fr)` or equivalent shrinkable tracks for content and `min-width: 0` at flex/grid boundaries. Do not repair overflow by hiding the whole-page overflow, shrinking text, globally setting `min-width`, or clipping content. A diff, board or data table may have a named, keyboard-reachable horizontal region when its task requires two-dimensional content. The page itself must reflow.

### Responsive layout modes

| Width | Navigation and layout | Content priority |
| --- | --- | --- |
| 320–767 | Drawer navigation; one work column; filter controls disclosed; inspector becomes full content view | Title, next action, primary content and essential owner/state remain visible |
| 768–1199 | Compact navigation; primary content plus optional compact tools; context rail closed initially | Preserve reading width; secondary details can open without reloading the object |
| >=1200 | Expanded or user-selected compact navigation; use an optional context rail only when width rule passes | No empty rail solely to fill space; primary content remains dominant |

At 1366×768 and 1440×900, the main task must not be consumed by shell chrome, an oversized heading, repeated setup warnings and multiple search fields. At 320/390, Work uses a single contextual query entry; global navigation/search is reached from the shell rather than permanently stacking above that query. Keep the owner and precise state on each compact work item. Actual positions are reviewed against matched fixtures by Codex; this document does not promise a fixed first-row coordinate for every content state.

If the user explicitly expands navigation on a medium viewport, use an overlay rather than removing usable content width. Preserve their preference when returning to a wide viewport. Treat inspector state and selected row separately from navigation preference. Never make a persistent preference expose private content after a Workspace or actor change.

### Insets, overlays and footers

Safe-area insets add to, rather than replace, the 16px compact gutter. A sticky action footer may be used for a long decision form only if its height is accounted for in the content padding, keyboard focus can reveal obscured fields, and it does not cover mobile input or browser controls. Use one page scroll container where practical. A modal may have a bounded content region; nested independent scroll containers require a concrete use case.

## 3. Typography and authored content

Use the existing locally bundled Inter and Vazirmatn fonts. Do not add a remote font dependency. Use relative text sizing in production CSS, preserving user text preferences; the values below describe the design at a 16px root size.

| Role | Size / line height | Weight and use |
| --- | --- | --- |
| Page heading | 28px / 1.2; 24px / 1.25 in compact layout | 650–700; one primary heading per screen |
| Section heading | 20px / 1.3 | 650; visible hierarchy without an enclosing card |
| Subsection heading | 16px / 1.4 | 650; inspector groups and form sections |
| Body | 15px / 1.55 | 400–500; primary explanations, readable list content |
| Long-form artifact/chat body | 16px / 1.65 | 400; preserve paragraphs, code and lists |
| Control label | 14px / 1.4 | 550–650; action and field labels |
| Secondary metadata | 12px / 1.45 | 450–550; supplementary timestamps and identifiers only |
| Code/diff | 13px / 1.6 | Existing monospace stack; allow user zoom and contained horizontal scrolling |

Do not use all-caps eyebrows as a substitute for meaningful headings. Metadata must not carry the only explanation of a blocker or consequence. Essential error and consent text uses body/control sizing. Use tabular numerals for comparable usage/cost columns; show currency and accounting state next to the number. Do not truncate a cost, a target revision needed for approval, an error cause or a primary action label.

User-authored titles can wrap to two lines in a queue. The full title is available in detail and through an accessible path; a hover tooltip is insufficient. Body text wraps normally. Long opaque identifiers use `overflow-wrap: anywhere` or a copyable bounded code region. Do not insert invisible changes into copied identifiers.

The interface remains English. User-authored Persian/English mixed content is preserved byte-for-byte where its domain requires it. Use `dir="auto"` on authored text blocks and isolate embedded names/IDs with `bdi` when needed. Use CSS logical spacing and alignment. Mixed content support does not switch the entire product into an unplanned translated RTL UI. Do not reverse numbers, dates, code, diffs or raw hashes. Calendar/timezone presentation follows the domain's actual timestamp and explicit user/Workspace setting; a cosmetic locale change cannot reinterpret schedule identity.

## 4. Color and token migration

`apps/web/src/ui/tokens.css` remains the single production semantic-token owner. [tokens.proposed.json](tokens.proposed.json) supplies versioned **proposals**, current-value references and aliases. It is not imported by the application and is not a second theme runtime. Codex must measure the actual implemented color pairings; old contrast ratios do not certify new values, composited surfaces or focus indicators.

### Semantic roles

| Role | Existing CSS owner / compatibility | Migration rule |
| --- | --- | --- |
| Page, surface and raised surface | `--ux-page`, `--ux-surface`, `--ux-raised`; legacy `--page`, `--paper`, `--paper-muted` | Update the semantic owner, then preserve aliases until their consumers migrate |
| Main/secondary text | `--ux-text`, `--ux-muted`; aliases `--ink`, `--muted` | Text roles remain distinct from decorative disabled text; keep readable errors |
| Separators and control outlines | `--ux-line`, `--ux-control`; aliases `--line`, `--line-strong` | Subtle separators are not sufficient for essential control boundaries |
| Links and brand accents | `--ux-accent` | Never infer a permission or successful result from the accent color |
| Filled primary action | `--ux-action`, `--ux-action-hover` | Preserve a matching foreground; proposed `--ux-on-action` replaces literal white only through a reviewed migration |
| High-emphasis contextual action | `--ux-lead-action`, `--ux-on-lead-action`, `--ux-lead-action-hover` | Do not render ordinary buttons and lead buttons with interchangeable backgrounds but unchanged labels |
| Focus | `--ux-focus` | Keep visible against both surrounding surface and control; focus is not a hover style |
| Navigation | `--ux-nav-background`, `--ux-nav-ink`, `--ux-nav-muted`, `--ux-nav-selection`, `--ux-nav-accent` | Selected item has visible text/shape and `aria-current`; no color-only location |
| Status | `--ux-success`, `--ux-warning`, `--ux-danger`, `--ux-info` and existing derived surfaces | Domain-specific text remains authoritative; a tone is presentation only |
| Field and selected fill | Existing `--field`, `--accent-pale` | Introduce `--ux-field` and `--ux-selection` aliases before moving consumers; avoid unrelated duplicate values |
| Disabled, scrim and elevation | Proposed `--ux-disabled-*`, `--ux-scrim`, `--ux-shadow-*` | Introduce only when a shared component consumes the exact role; do not globally apply opacity to readable content |

### Required sequence for a token change

1. Pin the card, source SHA, affected components, themes and reference revision. Identify every current alias and actual CSS cascade owner touched by that card.
2. Change the semantic definition in `tokens.css`. Preserve needed legacy aliases and explicit component foreground/background pairs.
3. Migrate one bounded component family, replacing the exact superseded declarations. Do not append a global selector to overpower all old rules.
4. Add the family and its meaningful variants to the existing component sheet; keep it synthetic and isolated from real Workspace mutations.
5. Supply the actual changed pairs, focus/control boundaries and screenshot fixtures to Codex. Status remains source-integrated until their evidence is recorded.
6. Remove a compatibility alias only after its consumers are explicitly accounted for. A later source scan and test execution belong to the assigned validation lane; no result is inferred from this plan.

Current CSS contains generic `button`, `label`, form-control and primary-button compatibility rules as well as late heading/spacing overrides. Their existence is a source observation, not proof of a defect on every screen. Each family migration must select one styling owner and document the cascade cleanup. Never use a second `:root` palette, route-specific duplicated token sheet or `!important` hierarchy patch as the design system.

## 5. Density, borders, icons and motion

### Density

Standard density is the default: 44px minimum control block size, 16px primary row padding, 8px gaps inside action groups and at least 16px between form fields. Fine-pointer queue views may offer a 36px compact control/row mode only with adequate target spacing and independent accessibility verification. Compact mode is a presentation preference, not a way to make consent or errors smaller. Touch/coarse-pointer controls use standard density. A 36px target does not automatically pass every target-size/spacing requirement.

Queue rows normally use 56–72px when title and metadata need two lines; variable-height rows are allowed for long content. A maximum row height must not hide a blocker or owner. Large document previews are not forced into equal-height cards. A row is clickable through a named link; controls inside it remain separate targets rather than nested interactive elements.

### Surfaces and borders

Use page → primary surface → local raised region as the hierarchy. Use whitespace and section headings before adding a border. At most two visible nested surface levels inside one detail region are the normal default; a third requires a specific evidence/comparison need documented in the packet. Use 1px separators for rows and 1px control outlines; shadows belong primarily to overlays and intentional elevation, not every card. Proposed radii: 8px controls, 12px panels, 16px large dialogs. Status pills can use full rounding; ordinary panel groups should not all become pills.

### Icons and brand

Use the existing `Icon` and `BrandMark` components. Keep the icon family and stroke treatment consistent. Default icon sizes are 16px inline, 20px controls/navigation, 24px section/empty-state markers. Icon-only controls have an accessible name and a 44px target. Decorative icons are hidden from assistive technology. Do not use an avatar glow or pulsing dot to imply a working Agent without authoritative activity.

Do not create a replacement logo as part of an implementation card. Brand refinement, if a later visual decision selects it, supplies one versioned vector source and small-size/monochrome examples. A package icon or Agent avatar does not become an authenticity indicator.

### Motion

Use 140ms for local control feedback and 220ms for entering/leaving a panel, with the existing easing curve. Prefer opacity/transform transitions that preserve reading position. Reduced-motion mode removes nonessential transitions, animated scrolling and decorative movement. Do not delay a saved-state message or permission clear for animation. Streaming text is actual content arrival, not a pretext for a fake typewriter replay. Skeletons are static or gently animated only when motion preference permits; they do not simulate measured completion.

## 6. Content hierarchy and action hierarchy

Every screen contract names four things in order: **the work object, the current result/state, the next useful action, and supporting detail**. Home may start with a request; Work starts with findable rows; a review starts with the exact output and consequence. This hierarchy is more important than a decorative frame.

Use one filled primary action per current decision region. A page may contain several independent regions, but they must not compete as equally prominent first actions. Navigation links use link treatment. Disclosure controls say what they reveal. Dangerous actions use explicit consequence copy and a separate confirmation only where the underlying operation requires it. Do not add repeated generic permission prompts where the user already granted the exact scope.

| Context | Appropriate action language | Avoid |
| --- | --- | --- |
| Saving a request with no inference | `Save request` or `Open Assistant`, according to actual behavior | `Run` when no execution occurs |
| Reviewed priced request | `Confirm model request` with quoted maximum and scope | `Continue` hiding a paid send |
| Exact document decision | `Accept this revision` / `Request changes` | `Approve everything` |
| Uncertain external outcome | `Inspect outcome` or the supported reconciliation action | `Retry` implying safe duplicate effect |
| Missing setup | Named `Configure model` / `Review access` when authorized | A page-wide unexplained disabled interface |
| Filtered zero results | `Clear filters` beside the applied filters | `Create first task` implying the Workspace is empty |

Advanced configuration remains reachable through named local disclosures or Settings. Do not hide consequences, price, recipient or scope required for the current decision behind an advanced disclosure. Prefer a short explanation with an inspectable detail link over long blocks of implementation vocabulary.

## 7. States and capability truth

Use the component contracts for loaded, refreshing, partial, empty, no-results, stale, failed, forbidden, archived and unknown states. Keep task progress, model execution, review, QA and external effects separate. A model's answer is not independent acceptance; configuration presence is not operational readiness. The visual system supplies consistent anatomy, not a replacement status engine.

Future Memory, protocol, evaluation and runtime capabilities may have planned screen contracts. Their production presentation is gated by actual supported APIs and exact readiness. A future design plate can show the intended interaction only when labeled as proposed. Do not ship an apparently working production action backed by local fake state or silently activate another program through the redesign.

## 8. Implementation boundaries and review handoff

Read [component contracts](COMPONENT_CONTRACTS.md), the assigned [screen contract](SCREEN_CONTRACTS.md), [information architecture](INFORMATION_ARCHITECTURE.md) and [accessibility/validation contract](ACCESSIBILITY_AND_VALIDATION.md). Use [the agent execution guide](AGENT_EXECUTION_GUIDE.md) to freeze one work packet.

Production migration modifies existing modules and shared components incrementally. The current backend, route identities, private Workspace data, exact review semantics and source evidence remain authoritative. Where a desired interaction needs a backend field or operation that does not exist, name a separate dependency and provide an honest current-state presentation.

The source owner supplies design/source changes and a precise Codex handoff. Codex owns test implementation/execution, actual browser/zoom/assistive-technology checks, builds and isolated deployment. An internal source review does not certify visual quality. Final visual preference remains a human judgment recorded against the exact reference and production candidate.
