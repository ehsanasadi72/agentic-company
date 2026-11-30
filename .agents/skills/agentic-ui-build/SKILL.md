---
name: agentic-ui-build
description: Implement a frontend change in the Agentic Company React app using its design tokens, shared components, route conventions, and permission-aware controls.
---

# Build Agentic Company UI

Read [DESIGN.md](../../../DESIGN.md). Inspect the target screen and use the nearest working pattern. The local `/?ux1-sheet` page shows the shared primitives and their states.

- Use [tokens.css](../../../apps/web/src/ui/tokens.css) for visual roles and [Primitives.tsx](../../../apps/web/src/ui/Primitives.tsx) for common controls. Extend the closest existing pattern when the new behavior belongs in more than one screen.
- Use [routes.ts](../../../apps/web/src/routes.ts), the existing navigation helpers, and [Access.tsx](../../../apps/web/src/Access.tsx) as applicable. Check how links behave when opened directly and when the user returns with browser Back.
- Make the primary action and its scope clear. For affected async controls, show what the user can do while loading, after a failed read, and after the application confirms a write. Keep the saved outcome distinct from an in-flight or uncertain request.
- Reuse the existing action and data contracts when changing presentation. Verify the changed path from the normal entry point in the preview and run the relevant existing frontend checks. If the change is visual, compare it in both themes and at a narrow viewport.
