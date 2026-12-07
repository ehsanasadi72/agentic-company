# Design system and semantic contrast

> Historical current-token/contrast record. The [new design-system proposal](next/DESIGN_SYSTEM.md) and [proposed token data](next/tokens.proposed.json) are separate, unverified future inputs. Do not apply these historical ratios to changed colors.

The shared visual system lives in `apps/web/src/ui/tokens.css`, `Primitives.tsx` and the component sheet at `/__design/components`. The component sheet is synthetic and read-only; it does not inspect workspace data or perform mutations.

## Contrast method

The paired light/dark semantic tokens are measured with the WCAG relative-luminance formula. Normal text and status labels target at least 4.5:1. The executable test `apps/web/tests/appearance.test.mjs` reads the actual source token pairs and fails if a future change falls below AA.

| Pair | Light | Dark |
| --- | ---: | ---: |
| Body text / page | 13.93:1 | 15.88:1 |
| Muted text / page | 5.46:1 | 8.58:1 |
| Accent / surface | 6.61:1 | 11.68:1 |
| White / primary action | 7.11:1 | 6.50:1 |
| Lead-action label / lead action | 7.11:1 | 9.84:1 |
| Navigation ink / navigation background | 14.63:1 | 16.46:1 |
| Navigation muted / navigation background | 9.36:1 | 10.52:1 |

Semantic success, warning, danger, info, orange and research colors also pass 4.5:1 against the page surface in both themes.

## Acceptance boundaries

Text contrast does not prove non-text contrast, focus visibility, keyboard order, screen-reader semantics or zoom behavior. The browser acceptance separately captures light/dark, 320px and 390px layouts, 200% zoom, empty/loading/error/forbidden states, mixed-direction content, the Work Board, responsive navigation and the workspace command menu. Manual representative-user review remains a separate evidence class.

