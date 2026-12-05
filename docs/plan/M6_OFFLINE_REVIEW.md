# Offline source review and integration handoff

Date: 2026-12-04. Status: **local candidate only; remote integration blocked**.

## Exact source boundary

- Original recovery bundle: `agentic-company-develop-integrated.bundle`.
- Recovered `develop`: `07b73469bec07a350719c38d5da3618d2eab538b` (916 tracked paths).
- Recovered `main`: `f44f6a9f1f337d2f4edf584e33bce1e27b938042`, preserved unchanged.
- Initial M6 candidate: `c5e1e97b6d81b869b9f28ac30bae715e28e57991`.
- Last owner-supplied online report: `e4f50b0e9b7ccb1ffe0f8174e73e1a514013c4f5`, PRs 66, 67 and 68 merged, 104/104 non-gate M0–M5 development cards covered. These are reported, not verified by this review. The recovered head is older and does not contain that SHA.
- The GitHub connector returned an internal error on repository and branch reads. No remote write, merge, ref change, deletion or current-head verification was possible. This is not an indication that any particular remote branch is missing.
- Scope of this review: historical refs and card ledgers, M6 contracts and the existing native Skill/Blueprint/MCP interfaces, and static review of the two offline M6 modules. This is not a comprehensive line-by-line audit of all 916 historical files or a security acceptance.

## Historical branch reconciliation

The source bundle includes 32 `refs/archive/merged-branches/*` refs. 31 are ancestors of the recovered `develop`. One, `feat/m2-offline-delivery` at `d7ec7c1eb453a206d6547c9340caffa104677a31`, has two commits outside that ancestry:

- `3c420c544d9d28a0ade1a49dec92d7505cf29d44`: typed prerequisite and current QA delivery evidence (11 source paths).
- `d7ec7c1eb453a206d6547c9340caffa104677a31`: offline delivery documentation and handoff.

Static comparison of the 11 source paths to the recovered develop shows eight identical paths and three with subsequent changes: `mission_tasks.py` adds a reviewed-plan boundary for contract-bound dependencies; `task_dispatcher.py` adds a bounded concurrent wave and a second capacity check; `task_evidence_policy.py` adds exact plan/contract evidence checks and stricter dependency declaration handling. Do not mechanically cherry-pick the two old commits or revert the newer constraints. The history is not identical even though these source changes are incorporated or extended. Compare the documentation and ledger entries against the actual current develop before treating the branch as fully superseded. The original recovery bundle retains this archive ref, the other historical refs and the original stash. The stash is not applied, exported in the new candidate, deleted or presumed to belong to M6.

The offline transport branch is `offline/m6-registry-review`. It is separate from local and remote `develop`. The transport contains this focused branch and its source ancestry, not the archived branch aliases or stash refs. The original bundle is retained unchanged as the recovery source.

## Historical ledger snapshot (acceptance, not development coverage)

These counts are read directly from the historical `program.json`, `progress.json` and `program-progress.json`. They must not replace newer online ledgers.

| Milestone | Total | Accepted | In progress | Not started | Untracked |
| --- | ---: | ---: | ---: | ---: | ---: |
| M0 | 14 | 5 | 8 | 1 | 0 |
| M1 | 11 | 2 | 8 | 1 | 0 |
| M2 | 36 | 1 | 21 | 14 | 0 |
| M3 | 19 | 0 | 2 | 13 | 4 |
| M4 | 15 | 0 | 0 | 14 | 1 |
| M5 | 18 | 0 | 0 | 0 | 18 |
| M6 | 18 | 0 | 0 | 0 | 18 |
| Total | 131 | 8 | 39 | 43 | 41 |

The later report of 104/104 M0–M5 implementation coverage excludes acceptance gates and is not equivalent to the 113 total historical M0–M5 cards. Do not overwrite either ledger or infer current acceptance from these figures. The M6 inventory and remaining integration work are listed in [M6 offline candidate](M6_OFFLINE_CANDIDATE.md). No M6 card is closed by these changes.

## Static source review changes

- `m6_registry_contracts.py`: bound display metadata and workspace identifiers; reject duplicate root identities; factor the trusted catalog index and exact resolver; compute a read-only upgrade preview with before/after lock, pin changes, reverse impact and a deterministic SHA-256 review binding over scope, roots and dependency edges. The preview must be recomputed in the authoritative native transaction; it conveys no execution authority.
- `m6_skill_archive.py`: reject nonportable device names, ZIP comments, unsupported extra fields and additional encryption flags; bound the export snapshot before constructing the archive. The supported native package profile remains deliberately strict, not a general ZIP or upstream Agent Skills importer. All packages stay inert and quarantined.
- No route registration, DB migration, grant, install, activation, network, protocol session, UI or workflow change is introduced. Existing historical native APIs remain untouched because later versions of these APIs are unavailable. New modules are not claimed to be wired into the application.

## Integration sequence — development owner

1. Through the GitHub connector, retrieve current `develop` and `main` refs, all open PRs, and the relevant merged PRs and branch heads. Confirm the reported PRs 66–68 have `develop` as their base and their merge commits or equivalent reviewed source are represented at the current head. Review M0–M5 implementation ledger and all newer changes; check actual code coverage card by card.
2. Read current `AGENTS.md`, `README.md`, `CHANGELOG.md`, plan ledgers, M6 card briefs, release/registry/Skill and authorization owners. Compare this candidate by path and behavior. Reserve only the missing work and exact write paths; do not duplicate code or bypass native services.
3. Start a focused remote feature branch from the exact verified current `develop` SHA. Port the missing source and current-context documentation only. Do not merge or push this historical recovery branch wholesale, force-update refs, restore archived aliases, or overwrite later source/ledgers.
4. Complete native registry visibility/persistence, quarantine, reviewed install/upgrade and release/grant checks; then implement the remaining M6 cards through their dependency graph, pinned protocol contracts, native authorization and receipt owners. Optional standards may be recorded as deliberate decisions, not enabled by default. Keep core operation independent of external agent runtimes.
5. Update README, CHANGELOG, roadmap, per-card implementation evidence and Codex handoff against the actual integrated source. Suggested candidate changelog text (adapt to real merged scope): "Add bounded registry lock and dependency-impact previews, plus strict quarantined native Skill archive interchange." No acceptance or compatibility claims until evidence exists.
6. Review focused diffs, create PR(s) to `develop` and merge only the intended development changes. Respect branch protection and the owner split for CI. Re-read current refs and verify actual integrated content and PR state. Keep `main` unchanged. Remove or archive only proven superseded branches using supported connector operations; never force-update unmerged work. Branch deletion is not exposed by the currently available connector actions, so record remaining deletion candidates rather than simulate deletion.

## Codex-owned verification

After integration, record the exact tested commit/tree and evidence in the native ledgers. Validate the preview determinism and changed-scope/changed-graph rejection, exact lock conflicts, historical pin availability, duplicate roots, reverse impacts and transaction stale-approval rejection. Validate archive roundtrip, rejected metadata and device names, bounded sizes, malformed and hostile packages, no extraction or execution, and native quarantine/authorization. Run the existing M0–M5 regressions and the pinned M6 protocol/IdP/peer matrix for newly integrated functionality. Verify upgrade/rollback boundaries and protected routes with synthetic data. No test, build, deployment, CI or acceptance command was run during this offline review. No result is claimed.
