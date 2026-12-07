# Design references and the decisions they inform

Status: research and planning sources, inspected 2026-12-07. No accessibility, usability, performance or visual acceptance was executed for this program. This document informs the proposed design contract; it does not install another component framework or claim product conformance.

## Reading order

Read the relevant screen and component contract first. Consult the source below when implementing its behavior. WCAG success criteria are the normative accessibility reference. W3C Understanding pages and the ARIA Authoring Practices Guide are informative explanations and patterns. GOV.UK examples inform interaction design, not Agentic Company's visual identity. Web Vitals inform performance targets, not proof of a fast installation.

## Primary sources

| ID | Primary source | Decision for this product |
| --- | --- | --- |
| REF-01 | [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Target the applicable A and AA success criteria across complete supported processes. A few automated checks cannot establish conformance. Record scope and exceptions. |
| REF-02 | [Understanding 1.4.3: Contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) | Verify actual rendered text/background combinations in both themes; palette values alone are insufficient when opacity, overlays and states change the result. |
| REF-03 | [Understanding 1.4.11: Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html) | Evaluate controls and meaningful graphics independently of text. Do not treat a passing label color as a passing field or focus boundary. |
| REF-04 | [Understanding 1.4.4: Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html) | Preserve information and interaction when text is enlarged to 200%. Record the actual mechanism used. |
| REF-05 | [Understanding 1.4.10: Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) | Verify the 320 CSS pixel equivalent width, including a real zoom profile. Confine necessary two-dimensional views to their own region and provide useful surrounding content. |
| REF-06 | [Understanding 1.4.12: Text Spacing](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html) | Allow user spacing overrides without clipping controls or losing text. This is a resilience check, not a required default typography preset. |
| REF-07 | [Understanding 2.4.11: Focus Not Obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html) | Prevent sticky headers, composers, banners and inspectors from hiding the focused control. The product aims to keep it fully visible. |
| REF-08 | [Understanding 2.5.8: Target Size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) | Treat AA's 24 CSS pixel rule and its exceptions accurately. Use larger touch targets as a product default rather than mislabeling 44 pixels as the AA minimum. |
| REF-09 | [Understanding 2.5.7: Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html) | Every product drag operation needs a non-drag pointer path as well as keyboard access. A keyboard alternative alone does not address all pointer users. |
| REF-10 | [Understanding 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) | Announce meaningful save, error, waiting and result status without moving focus unnecessarily; avoid narrating every streamed token. |
| REF-11 | [Understanding 3.3.8: Accessible Authentication](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html) | Preserve password-manager and paste support in supported authentication paths. Separately record external identity-provider pages and any unresolved limitation. |
| REF-12 | [ARIA APG: Modal Dialog](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/) | Define initial focus, background inertness, contained tab sequence, visible close/cancel and focus return. Use a modal only when the interaction warrants one. |
| REF-13 | [ARIA APG: Combobox](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/) | Specify one searchable-selection interaction, its popup, expanded state, active option and keyboard behavior. Prefer an ordinary native select when search is unnecessary. |
| REF-14 | [GOV.UK: Check Answers](https://design-system.service.gov.uk/patterns/check-answers/) | Make the exact target and consequences inspectable before a consequential submission. Editing the summary must return to the same decision context. |
| REF-15 | [GOV.UK: Error Summary](https://design-system.service.gov.uk/components/error-summary/) | Connect form-level guidance to named field errors and retain the user's input. Adapt the pattern to the product's page or dialog context. |
| REF-16 | [Google web.dev: Web Vitals](https://web.dev/articles/vitals) | Use LCP, INP and CLS with declared sample/environment metadata. Keep laboratory observations separate from field percentiles and from provider wait time. |

## Product decisions derived from the references

The following are proposed Agentic Company decisions, not statements that a source mandates a particular application layout:

- Keep one clear next action for the current decision. Advanced configuration and diagnostic provenance remain available through contextual disclosure.
- Preserve a visible workspace identity, private/shared scope, exact revision and current permission when they affect what an action means.
- Use a task-focused layout: useful work, deliverables and decisions precede infrastructure diagnostics on ordinary operator screens.
- Keep a stable content area during loading. Preserve typed drafts through recoverable network and navigation events; remove unauthorized remote content immediately on scope loss.
- Prefer named list, form, table and button semantics over custom interactive widgets. A visual card is not automatically an ARIA grid.
- Use a strong common visual system and reusable patterns; do not copy GOV.UK branding or an external product's navigation just because its interaction pattern is useful.
- Treat visual reference, functional correctness, accessibility, usability and owner brand acceptance as separate evidence dimensions.

## Limits of this research

No competitor feature comparison, user interview, task timing, screenshot measurement or production benchmark was performed by this research pass. Standards explain requirements and patterns; they do not tell us that a particular composition is attractive to the owner. The [validation contract](ACCESSIBILITY_AND_VALIDATION.md) defines how later observations and decisions must be recorded.

If an implementation introduces a new widget, protocol UI or identity-provider flow, the coordinator adds the relevant official reference and an explicit support profile before assignment. Do not silently adopt new library APIs or raise dependency versions from an example.
