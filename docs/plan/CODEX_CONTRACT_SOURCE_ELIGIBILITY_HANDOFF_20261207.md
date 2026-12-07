# A-03 — Mission contract input eligibility repair

Reported by [Issue #127](https://github.com/ehsanasadi72/agentic-company/issues/127). Base `81898b73ba5b01149f9e391830f85726ee270ba3`; source commit `60b34d64c1d9149baf9d92e0b0a2848166f4aca7`. Production ownership: contract reference eligibility only. No schema or DB-role changes.

## Source behavior

Before approval, independent reviewer authority, approved plan and coverage remain mandatory. The same transaction resolves every declared source reference before changing the contract state, superseding an earlier revision or binding Tasks. Missing, inaccessible, revoked, stale, corrupt and unsupported references return a controlled conflict. The native Task quote also rechecks declared inputs, including previously approved contracts that predate this fence. Neither the reference nor its successful resolution grants a model or worker permission to read source contents.

Supported source identity profiles:

| Kind | Object ID | Revision | SHA-256 |
| --- | --- | --- | --- |
| artifact | Exact managed artifact UUID | `1` (immutable artifact) | Verified actual content digest |
| knowledge | Exact source UUID | Current positive decimal source revision | Verified revision text digest; backing artifact must remain eligible |
| skill | Workspace Skill slug | Current active revision number or exact revision UUID | Verified schema-valid Skill manifest digest |

The shared contract cannot admit another principal's private source, or a narrower Project document reference merely because a reviewer can open it. Local single-operator mode permits its own private source. Workspace-scoped documents still use the existing document provenance and visibility checks. Repository and decision references remain draft-only until an exact, supported provenance resolver is defined; the old permissive shape is not treated as proof. This conservative policy is a deliberate source-owner decision, not an assertion that every reference kind has been implemented. General dispatch-time source revocation and wider Project-scoped source admission remain A-05/A-06 work.

## Codex validation

1. Run the exact archived #127 reproduction in `docs/acceptance/assets/lifecycle-20261206/test_contract_reference_eligibility.py` on file-backed SQLite and restricted PostgreSQL. Approval must conflict; the draft, previous approved revision and all Task pins remain unchanged.
2. Positive cases: no refs, exact visible artifact, current text Knowledge revision (including artifact-backed), exact active schema-valid Skill. Negative cases: nonexistent/foreign workspace ID, private OIDC source, revoked or replaced source, stale revision, wrong or corrupt digest, invalid Skill pointer/manifest and unsupported repository/decision kind. Check that project-scoped document references do not cross the shared contract boundary.
3. Exercise separate reviewer authorization, archived Workspace/Mission, concurrent revocation/activation/replacement versus approval, previous-contract supersession rollback and the original #124 approval regression. Verify no provider, network or host I/O.
4. Quote a previously approved contract with a now-unavailable input through the native Task route. It must not create a Run or reservation.
5. Preserve original evidence and validate exact integrated source tree. No issue closure or card acceptance without executed, passing required gates. Coordinate RUN-04/#131 separately.

The source owner performed code changes and source review only; no tests, builds, migration, CI trigger, deployment or new acceptance were performed.
