# Candidate upgrade and recovery packet

**State:** prepared source contract, not an exercised upgrade or certified support matrix. Do not execute against production without the owner's explicit maintenance authorization.

## Candidate identity

Use the exact clean checked-out candidate from develop. Run the read-only inspector described in [candidate evidence](acceptance/release-candidate.md) to record source SHA/tree, API/Web versions, migration heads and dependency input hashes. The 2026-12-05 development source includes migration `0137_signed_skill_packages`; the inspector derives the actual current head instead of assuming this historical number is current.

Record both actual API/Web image IDs and distribution digests when applicable, matched provenance/SBOM/scan artifacts, selected host and real provider/IdP configuration references. Do not substitute tags for immutable digests. The API dependency declaration is hashed as an input; this is not a fully locked Python environment or proof of reproducible resolution. Codex must record actual resolved dependencies and image provenance.

## Supported combination matrix

| Profile | Planned evidence | Current claim |
|---|---|---|
| Local Linux x86-64, Docker Compose, loopback | Keyless first task, real browser fixture and clean installation | Candidate; exact integration evidence pending |
| Private Linux x86-64, PostgreSQL, OIDC | Restricted process roles, real Keycloak-compatible IdP lifecycle, isolated recovery and exact model-provider UAT | Unverified until a named actual combination passes |
| Other architectures, orchestrators, IdPs or providers | Separate approved compatibility evidence | Not claimed |

The operator fills the actual host, model-provider and identity profiles from the named disposable exercise. An unconfigured provider or IdP is a blocked support claim, not a skipped success.

## Data-preserving procedure

1. Read [deployment](DEPLOYMENT.md), [operations](OPERATIONS.md), the current schema/role policy and [M8 handoff](plan/CODEX_M8_HANDOFF.md). Inventory pending/unknown runs, reservations, immutable decisions, current grants, stored artifacts, signature trust, identity policy and writer services. Record the candidate SHA and exact previously installed revision.
2. On a disposable copy, create a validated backup using the existing `make server-backup` and `make server-validate-backup` paths. Preserve the matching private keys, installation settings and role credentials separately. Never put these in Git.
3. Exercise fresh installation and populated supported previous-version upgrade using the normal server commands. Stop writers, keep migration-owner credentials separate and use matching candidate source/images. Do not force migrations across active writers.
4. Verify schema parity and critical scope constraints, role restrictions, reference/artifact integrity, budget conservation, current membership/grant authority, exact review pins and run recovery. Keep old unknown effects explicit, without repeating sends.
5. Rehearse a restore into an empty isolated installation with the matching source/image/schema and validated backup. Saved browser sessions are revoked by existing restore tooling. Run the read-only restore-integrity inspector with the actual expected schema revision, then reconcile live authority before any writer is restarted. Report blocked restored state; do not edit history to obtain PASS.
6. If an upgrade fails, keep the affected writers stopped and use the validated old backup with matching prior source/images and keys in a separate empty destination. An arbitrary downgrade is not the rollback path; signed package provenance prevents destructive downgrade.
7. Record actual elapsed time, commands, results, source/tree and image/schema identities, executed/failure/skip counts, recovered artifact/budget invariants, remaining limitations and operator review. Distinguish isolated rehearsal from production rollout.

See [release criteria](plan/RELEASE.md), [candidate evidence contract](acceptance/release-candidate.md), [public readiness](PUBLIC_READINESS.md) and the [final handoff](plan/CODEX_FINAL_HANDOFF.md). None of the procedures above were executed by the development owner.
