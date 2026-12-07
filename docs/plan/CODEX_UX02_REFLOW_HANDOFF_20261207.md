# Codex handoff — UX-02 component sheet reflow (#114)

Status: production CSS correction only, not accepted. Base develop: `630a66e05ff849c6c85979bd921f7f258374e464`. Preserve the existing provisional visual decision and do not close #114 or mark UX-02 accepted from static inspection.

The validation report in PR #136 records a document width of 640 px at the 390 px viewport with 200% zoom in both themes. The global body minimum of 320 CSS px imposed an artificial lower bound under magnification. This change removes that floor and permits the real component sheet, controls, swatches, icons, form fields, modal, measurement examples and task-map fixture to shrink or wrap according to their available inline space. The task-map narrow layout and controls also permit intrinsic shrinking. No clipping, page-level overflow hiding, zoom suppression, typography reduction or changes to keyboard/focus behavior are used.

## Codex validation

- Rebuild the exact merged web source and repeat the original /__design/components acceptance case at 390 px and 200% zoom in both themes, using the same magnification mechanism as #136. Document scroll width must not exceed the visible viewport; every non-exempt component must remain readable and operable without horizontal page scrolling.
- Exercise 320 px and 390 px at normal zoom, 200% zoom, and a standard desktop viewport. Inspect controls, labels, swatches, icons, form input, modal, and dependency map. Check open dialogs, visible focus, tab order, Escape/focus return, long English and Persian labels, and light/dark contrast.
- Check normal Assistant, Work, Task detail, and navigation layout at existing supported viewport widths, because removal of the shared body minimum affects all routes below 320 CSS px. Preserve intentional local graph scrolling where necessary and do not hide overflowing content to make a metric pass.
- Run the existing UX-02 web/browser gates and preserve failed and skipped evidence. Record exact source SHA, viewport, magnification mechanism, client/scroll widths, screenshots and failed elements if any. Broader product-wide visual acceptance remains separate.

No test, browser, build, validator, CI job or deployment was executed by the development owner.
