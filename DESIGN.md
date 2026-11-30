---
version: alpha
name: Agentic Company
description: Design guidance for a self-hosted workspace that organizes, delegates, and reviews human and agent work.
colors:
  light:
    page: "#f5f7f5"
    surface: "#ffffff"
    raised: "#e8f0eb"
    text: "#17251e"
    muted: "#4e6259"
    control: "#667f72"
    accent: "#006956"
    action: "#006956"
    focus: "#006956"
    success: "#006a45"
    warning: "#7a4900"
    danger: "#9d263b"
    info: "#1f539b"
  dark:
    page: "#0a121c"
    surface: "#171d25"
    raised: "#132132"
    text: "#eaecef"
    muted: "#aebfd0"
    control: "#647b93"
    accent: "#67e2e7"
    action: "#2962ff"
    focus: "#9af1f3"
    success: "#0ecb81"
    warning: "#f0b90b"
    danger: "#f6465d"
    info: "#58a6ff"
typography:
  body:
    fontFamily: "Inter, Vazirmatn, ui-sans-serif, system-ui"
    fontSize: 14px
    lineHeight: 1.58
  label:
    fontSize: 13px
  metadata:
    fontSize: 12px
  heading:
    fontSize: 28px
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 20px
  xxl: 24px
  section: 32px
rounded:
  control: 6px
  panel: 8px
---

# Agentic Company Design

## Overview

The workspace helps people find the work that matters, see who owns it, and decide what to do next. Use a calm, compact interface with clear headings, restrained accents, and enough space to scan long queues comfortably.

- **Home** gives a new operator a place to start and a returning operator a way back to current work. Make the most relevant next action prominent.
- **Assistant** preserves the request, project context, and related work in the conversation. Make proposed work, run outcomes, and saved results identifiable at a glance.
- **Work** connects tasks, projects, missions, and goals. List and Board present the same records. Preserve filters and selection when moving between a queue and its detail views.
- **Inbox and Decisions** take the operator from the item that needs attention to its exact evidence and the action available to their role.
- **Team, Knowledge, and Settings** make ownership, source provenance, and configuration scope clear at the point of use.

## Colors

Use the CSS custom properties in [tokens.css](apps/web/src/ui/tokens.css). The values above describe the current palette. Update this reference when an approved change alters those tokens.

- Use page, surface, and raised for the shell, content, and grouped controls.
- Use accent for links and selection, action for the primary button, and focus for keyboard indication. Dark mode deliberately uses different values for accent and action.
- Pair semantic colors with a status label. Use subdued metadata for timestamps and secondary details, and keep blockers and required actions in readable text.

## Typography

Use the shared Inter and Vazirmatn font stack and existing type variables. Reserve monospace for revisions, commands, and technical identifiers. Use `dir="auto"` for user-authored titles and messages and isolate mixed-direction identifiers with `bdi` when their ordering matters.

## Layout

Use the existing workspace shell and responsive navigation. Keep scope visible near the heading when an item belongs to a particular Workspace or Project. Give the current step one prominent action and place alternatives beside their context. Keep related information together on a narrow screen. Contain wide tables, boards, diffs, and dependency maps within their regions, with the page itself fitting the viewport.

## Elevation & Depth

Use surface changes and borders to group information. Reserve stronger elevation for dialogs and other overlays. Keep the reading order clear when secondary panes collapse.

## Shapes

Use the shared control and panel radii. Use the existing badge shape for compact status labels and the existing icon set for familiar actions.

## Motion & Micro-interaction

Use shared motion tokens for simple transitions and respect reduced-motion preferences. Preserve focus across dialogs and route changes. Indicate progress near the action that started it and keep pending writes from looking available for a second submission.

## Voice & Content Strategy

Use concise English for interface copy and preserve the language of workspace content. Prefer action labels that name the outcome, such as **Save completion report**. Use headings, descriptions, and badges where they change what the operator understands or can do.

- Give empty, loading, stale, forbidden, failed, and unknown states distinct messages. Pair each with the next safe action when one is available.
- Describe a prerequisite or missing configuration by name and link to the relevant record when the operator can access it.
- Keep task progress, Agent Run state, review decisions, and external effects distinct. A submission can be pending, a model reply can be ready, and the underlying work can still need evidence or review.
- Expose the exact revision and supporting evidence for decisions where the product records them. Keep the active workspace and actor's permissions in view around sensitive actions.

## Components

- **Buttons, status badges, panels, form labels, state notices, dialogs and drawers.** Use `@apps/web/src/ui/Primitives.tsx` and refer to the existing variants before adding another one.
- **Permission-aware actions and forms.** Use `@apps/web/src/Access.tsx` and preserve the server authorization check.
- **Workspace shell and navigation.** Use `@apps/web/src/workspaceNavigation.ts` with `@apps/web/src/routes.ts` to keep URL behavior and workspace scoping consistent.
- **Visual reference.** Open `/?ux1-sheet` locally to see representative components with synthetic data. The sheet lives in `@apps/web/src/ui/ComponentSheet.tsx`.

## Do's and Don'ts

- Start a UI change with a user goal, the first affected route, and an observable result.
- Test a changed journey with keyboard and narrow-screen navigation as relevant. Check both themes for color changes and mixed-direction content where users enter text.
- Show what happened after a write and where the operator can recover, using the state confirmed by the application.
- Preserve direct links, browser history, access checks, and evidence links when rearranging a flow.
