# M9 — Release & Adoption: source preparation

Date: 2026-12-05. [PR #95](https://github.com/ehsanasadi72/agentic-company/pull/95) targets develop from `cd42ab9a97e3c3c1755d4faa902e1cd91475d214`. The roadmap contains ten milestones M0–M9, not M10.

| Card | State |
|---|---|
| REL-03 | Source/runbook prepared: integrated user journeys, explicit support limits and upgrade/recovery contract. Actual operator and documentation acceptance pending. |
| REL-04 | Source prepared: read-only exact-candidate inspector, typed integrated receipt contract, image/source/schema and support-matrix binding, prepared candidate record. Actual execution and reviewed release evidence pending. |
| GATE-06 | Not started: requires accepted predecessors and exact integrated evidence. |
| E-GATE-05 | Not started: requires accepted extension and production-readiness evidence. |
| A-17 | Not started: requires exact mission delivery, real service/model/browser and actual human review, and English-only publication evidence. |

M9 source-bearing card coverage: 2/2; canonical started coverage: 2/5 (40.0%); accepted: 0/5. These counts do not claim functional or release completion. All current phase source gaps and validation transfer to Codex per the owner's next-stage direction.

- [User journeys](../USER_JOURNEYS.md)
- [Upgrade and recovery packet](../UPGRADE_RELEASE_PACKET.md)
- [Candidate evidence record](../acceptance/release-candidate.md)
- [Final Codex development and validation handoff](CODEX_FINAL_HANDOFF.md)

No new migration, build, test, deployment, provider request, tag, release publication or acceptance was performed by the development owner.

## Codex integration pass — 2026-12-06

[PR #96](https://github.com/ehsanasadi72/agentic-company/pull/96) adds inspector regression tests, fixes integration defects and runs isolated validation. The [actual integration evidence](../acceptance/m9-integration-evidence.md) identifies the full API run, reviewed regression checks, browser journeys and built images by source revision. The release inspector still blocks on unaccepted program cards and an incomplete integrated packet. REL-03 and REL-04 remain in progress.
