# Compact private conversation

From the repository root, build the production web app, run its disposable preview on a dedicated loopback port, and execute:

```sh
PYTHONPATH=scripts COMPACT_PREVIEW=http://127.0.0.1:46143 CHROMIUM_EXECUTABLE=/path/to/chrome \
  COMPACT_SCREENSHOTS=/tmp/compact-shots python -m pytest -q -o junit_family=legacy \
  docs/acceptance/assets/compact-thread-20261207/compact/test_thread.py --junitxml=/tmp/compact.xml
```

All eight cases use one fictional private conversation and a mixed-direction title with a long identifier. They resize the visual viewport 390 x 844 → 440 → 300 → 844 in light and dark. The final run passed six of eight (zero skips). Archived and denied workspaces offered no available Send. Task-linked conversations exposed their exact Task link without a composer. Editable cases preserved the multiline draft, all three long image filenames, focus identity, positive transcript height, horizontal containment, a readable quote warning and zero writes through the resize sequence. Two quiet samples after settling showed stable geometry. No physical device IME, actual browser zoom or review by a human was exercised.

**Open mobile defect:** at 390 x 300 in both themes, keyboard-focus the textarea with three images attached and scroll it into view. The center of its 52 px high box at y=69.34375 hits `nav.app-section-nav`. It retains keyboard focus. The panel is 290 px high with 693 px of scrollable content, scroll offset 398 px; the transcript is 64 px high. The remove controls and Send receive their expected center hit. This finding concerns occlusion of the focused textarea, not missing draft data or proof that manual scrolling can never reveal it. Inspect the fit handler in `apps/web/src/ConversationsPanel.tsx` and compact layout rules in `apps/web/src/AssistantDesk.css`. Compare the focused states at [300 px](edit-light-300-miss-1.png) and [440 px](edit-light-390x440.png). Keep UX-02 open until focus visibility is verified on the corrected source.

[Machine observations](observations.json) record the source and build identities, JUnit and screenshot hashes, intermediate geometry and control hits. The first run used an incomplete readiness response and failed six cases. The second revealed the focus failure and also expected a disabled button where the denied role intentionally hides it. The final test independently checks the disabled input and absence of Send. The original component matrix and complete Assistant smoke remain independent checks.
