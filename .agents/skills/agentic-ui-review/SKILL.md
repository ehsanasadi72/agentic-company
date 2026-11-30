---
name: agentic-ui-review
description: Review Agentic Company UI changes for usability, accessibility, and regressions. Use to verify an implemented journey, its keyboard and mobile behavior, or an observed interface defect.
---

# Review Agentic Company UI

Read the matching guidance in [DESIGN.md](../../../DESIGN.md). Use the affected route, a Local or fixture-backed preview, and synthetic records for any writes. Record the starting state and the expected outcome before reproducing the issue.

- Follow the actual user path. Check primary action, accessible labels, visible focus, dialog focus return, and browser Back when relevant to that path.
- Check narrow layout and containment of wide regions. For color and text changes, compare light and dark themes and use a long mixed-direction title when user text appears on the screen.
- Exercise the states the change can reach, including a failed or stale read and restricted access when applicable. A saved task, completed run, and review decision each need their own evidence.
- Reuse the relevant [browser accessibility](../../../scripts/smoke_ux1_accessibility_browser.py), [responsive](../../../scripts/smoke_ux1_responsive_data_browser.py), or [Assistant](../../../scripts/smoke_workspace_assistant_browser.py) smoke check. Read its arguments and fixture requirements before running it. A fixture result supports the UI behavior it covers. Record real-service behavior separately.

Report findings in order of user impact with the route, viewport or role, expected and observed behavior, and how to reproduce it. State which cases were verified and which require a different environment or manual evaluation.
