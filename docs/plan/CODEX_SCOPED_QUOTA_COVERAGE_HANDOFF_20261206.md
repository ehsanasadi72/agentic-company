# Scoped native model quotas and development-only reporting

Base: `6da9c3e1fcc9a6804e3a03b36e1c58b1f261712d`. Source commits `69946017c75f5e9563c67e630975ea042136f468` and `5d8fc0f02f22d96ec40a7474c140f6f7592af8fc`.

## OPS-07 / OPS-06

- Preserve the existing Workspace-wide limit of 64 outstanding native model reservations. Add fixed installation defaults of 16 per Agent and 32 per Project within that same ceiling. These are source-owner policy choices, not user-provided or measured optimal values. No existing reservation is forcibly cancelled. A reserved/unknown result consumes its slot until actual settlement.
- Count scoped reservations under the existing Workspace budget transaction fence. Both Project conversation and advisory bindings count against the Project ceiling. Preserve exact replay at capacity, existing settlement and unknown outcome semantics, and both budget units.
- Use the same read-only counts for chat admission quotes and safe readiness blockers. Operations exposes only aggregate peaks and numbers of scopes at their limit, never Agent or Project identities. No new DB role grants or schema migration are introduced.
- Preserve the old Workspace quota response fields. New fields are additive. These quotas cover the native model reservation path; other work/resource families and full multi-worker fairness remain open.

## Coverage reporting

The existing source-start metric is now available for all M0–M9 via `scripts/program_plan.py coverage`, with optional `--json` and `--min-source-coverage 98`. Exclusion reasons are explicit and fixed; an unstarted source card cannot be silently removed from the denominator. The 171-card ledgers, predecessor checks and acceptance results are unchanged. Existing source/decision-bearing coverage is 154/154; canonical started coverage is 155/171; accepted is 29/171. No source-completion percentage can be inferred from these numbers.

## Codex validation

1. Reconcile this change with PR #128 and the current exact develop before executing tests. Run existing reservation, native chat, Task, routine, advisory, planning, recovery and scope regressions on SQLite and restricted PostgreSQL.
2. Exercise concurrent distinct admissions at each cap (Workspace, Agent and Project). Assert exactly the permitted number of reservations and no orphan Run/Turn on failure, exact replay at capacity, no duplicate call, unknown results retaining slots, known settlement releasing exactly one slot, scope isolation and both USD/Codex-credit units. Exercise both Project conversation and advisory paths.
3. Check role permissions and the aggregate Operations response, absence of private identifiers, user-facing quota blockers and fresh quote behavior. Check unchanged low-level budget fixture contract and replay conflicts.
4. Add focused tests for the coverage reporter using the real plan plus synthetic missing source cards, unknown exclusions, exact boundary rounding, JSON output, threshold exit status and unchanged acceptance/next/validate behavior. No release gate should depend on this source-start threshold.
5. Record exact candidate SHAs and actual evidence. Keep implementation limitations and acceptance state honest; update the canonical roadmap, README, changelog and ledgers only with independently verified results. Remove verified merged refs using the authorized Git workflow.

No tests, builds, migration execution, provider requests, deployment or new acceptance performed by the source owner.

## Scoped verification follow-up

Native Run and Task regressions passed on the reconciled `713d5d9` tree with SQLite and restricted PostgreSQL. The Agent's last-slot contention, exact replay, settlement release and aggregate projection passed in both environments. Project and Workspace quota acceptance remains open. The source-start reporter produced 154/154 eligible cards, while canonical acceptance was 32/171. [Exact verification](../acceptance/native-lifecycle-20261206.md).

## Verification checkpoint

The six scope/unit pairs passed on file-backed SQLite and PostgreSQL with restricted
roles. See the [actual acceptance evidence](../acceptance/final-integrated-20261206.md).
The broader OPS-07 card remains open for its predecessor and resource gates.
