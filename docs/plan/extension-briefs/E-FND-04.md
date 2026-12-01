# E-FND-04 — Workspace version-control design journeys

Status: design brief for the existing visual reference. It introduces no new primary navigation destination and no production Git bridge.

## Navigation decision

Preserve the seven primary destinations: Home, Assistant, Work, Inbox, Team, Knowledge and Settings. Workspace Version Control is a workspace-level sub-area reached from Work/Settings; Agent Studio history is nested under Team → Agent profile. Do not add a competing global Git product or a second sidebar.

## Journey 1 — Workspace configuration history

1. Open Settings → Version Control.
2. Show the active workspace, current branch/ref, latest commit, protection state and whether the tree is versioned or still unversioned.
3. Open Changes to inspect added/modified/removed typed resources, exact revision refs and secret-redaction status.
4. Open Branches to compare source and target refs, generation and divergence; branch names are not authority.
5. Open a Merge Request to inspect the immutable base/candidate diff, changed resource list, dependency locks, required reviews and pipeline checks.
6. Review and approve the exact candidate. A changed target or candidate invalidates the previous review.
7. Open Pipeline details to inspect each check as passed, failed, skipped or unknown, with exact source/config digest and logs redacted by policy.
8. Create a Release only from the reviewed commit and resolved dependency lock. Promotion/activation is a separate explicit operation; rollback creates a new ref and never revives revoked access.

## Journey 2 — Agent Studio History and Diff

- Team → Agent profile → History shows immutable profile/Skill/model-binding revision references, current active revision and who changed it.
- Diff compares two exact revisions with field-level redaction for credentials, tokens and private context.
- A proposed change is a candidate revision; it does not mutate the active profile until reviewed and explicitly activated.
- Current live grants, budget, provider availability and project scope remain outside the historical profile snapshot and are rechecked at use time.

## Required screen states

| Surface | Populated | Empty | Conflict/stale | Forbidden/revoked |
| --- | --- | --- | --- | --- |
| Version Control overview | Active ref, exact head, latest commit | "No versioned resources yet" with create-first-snapshot guidance | Stale generation and refresh/rebase action | Hidden resource names; access request path |
| Changes / diff | Exact typed-resource diff and hashes | "No changes in this candidate" | Candidate or base changed; old review invalidated | Redacted paths and no private payload |
| Merge Request | Reviewers, approvals, required checks | No open merge requests | Target moved / candidate changed | No review or merge controls |
| Pipeline | Actual check list and evidence | Not run is explicit, never green | Retry only eligible failed checks | Logs redact secrets and private records |
| Release | Exact commit, lock digest, activation state | No release yet | Incompatible schema or missing artifact blocks promotion | No release/rollback controls |
| Agent History | Revision timeline and field diff | No previous revisions | Stale active pointer requires refresh | Credentials and private context remain hidden |

## Responsive and interaction rules

- Desktop uses the existing workspace shell, page header, tabs, panels and status badges.
- At 390px, tables become stacked rows or horizontally contained diffs; primary review/promotion actions remain reachable without horizontal page overflow.
- Keyboard: all tabs, filters, diff selection, review and release controls have visible focus, stable labels and logical focus order. Dialogs restore focus to the opener.
- Empty, pending, failed, unknown and forbidden states are distinct. A skipped pipeline check never appears successful.
- No decorative branch/commit counts are presented as actual Git activity. The prototype uses clearly labeled sample data until connected to real native refs.

## Acceptance review

Review the existing prototype tokens and shell rather than inventing a new visual identity. Record desktop and 390px captures for the populated, empty, conflict and forbidden states. Compare Agent Studio history/diff and Merge Request/pipeline/release journeys to the same existing reference palette and typography. Do not mark the journey implemented in production; implementation belongs to later E-REG/E-MR/E-CI/E-REL cards.
