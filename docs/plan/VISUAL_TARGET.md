# FND-05 visual target checkpoint

Status: source mapping prepared; acceptance remains open pending same-fixture visual review and required plan/docs evidence. This document does not approve an alternate visual design or mark FND-05 done.

## Authority

The [recovery contract](../design/RECOVERY.md) identifies the accepted `design/workspace-experience-v2` reference at `a91815fffd0259341eccabc9c007e3706dfc2cb8` and the latest owner-supplied target composition. Use the [reference prototype](../design/prototype/index.html) and its [implementation record](../design/IMPLEMENTATION.md) for precise layout and reference captures. Earlier conceptual imagery is context only. Source checkpoint: `adc97082b846919f7d88b317b47c02d799e61336`. The actual React baseline and evidence remain separate.

## Reference to production checklist

| Surface | Required reference fidelity and production mapping |
| --- | --- |
| Shell | Keep the established 218px expanded navigation, compact persisted mode, workspace breadcrumb, semantic light/dark palette and responsive drawer. Do not add a competing theme. |
| Home | Outcome heading "Let's move work forward.", compact request composer, disclosed optional context/files, next-action strip and useful work cards. Keep actual accessible task/review counts and no fake activity. |
| Assistant | Preserve draft, file and background Project context; distinguish save, quote, admission and response. Compact header and composer at laptop height; use safe Markdown rendering for actual content. |
| Work | Quick views, applied filter chips, List/Board, selected row and return/focus restoration; counts reflect actual query scope and loaded depth. |
| Mission | Lead with actual result and exact task/report/plan revision, or the real blocker/next step. No synthetic deliverable or generic approval. |
| Inbox, Team, Knowledge, Settings | Keep ordinary navigation, readable evidence and actual permission/readiness. Unimplemented functionality remains unavailable. |

## Required acceptance matrix

Compare the same populated fixture on reference and production, recording exact capture/source IDs. Include 1366x768, 1440 desktop, 1024 medium, 390 and 320 CSS pixels, both themes, keyboard and 200% zoom where applicable. Record populated, empty, loading, error, stale and forbidden states. Document a necessary real-data substitution separately from a layout mismatch. Reject clipped primary actions, lost focus, misleading success, broken contrast and whole-page horizontal overflow. A matching palette is not enough.

Review the historical production captures from [CI run 46506749565](https://github.com/ehsanasadi72/agentic-company/actions/runs/46506749565), including its read-only and Local journey artifacts, against the accepted reference. Those tests are source-bound historical evidence, not a new screenshot review of this commit. No live model, real IdP or representative-user acceptance is implied. Record exact observed discrepancies, relevant screenshots, correction decisions and current check results before completing FND-05. Do not invent a new screenshot or claim the matrix passed from a source-only checklist.
