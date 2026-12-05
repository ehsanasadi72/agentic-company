# Release, migration and completion criteria

## Release levels

| Level | What may be claimed | Required evidence |
| --- | --- | --- |
| Design reference | Proposed connected visual/interaction direction | Labelled synthetic data, rendered review and documented limits |
| Implemented feature | Code and focused tests for a scoped capability | Identified source commit, card acceptance and required checks |
| Native vertical slice | Supported request-to-output-to-review flow uses native agents | Configured native run, scoped sources/output/review, failure/recovery evidence |
| Private beta installation | Selected self-hosted environment is usable and operable | Identity, role isolation, budgets, sandbox, migration, restore and host capacity checks |
| Supported release | Published scope, upgrade path and artifacts are verified | Exact source/image/schema packet, all required gates, provenance/scans and honest known limitations |

A documentation PR does not advance product readiness by itself. The previous prototype remains a reference until production migration checks pass.

## Candidate packet

Record version, source commit/tree, image digests, schema head, dependency lockfiles, supported host/provider/IdP combinations, task/gate status, test execution counts, UX captures, live scenario outputs, migration/restore rehearsal, unresolved reservations, security review, license/dependency changes and known limitations. Every report points to the same candidate or explicitly explains a difference.

Reuse `verify_candidate.sh`, `review_bundle.py`, `evaluate_platform.py`, `eval_harness.py`, deployment reports and the existing image workflow. Images already emit SBOM/provenance; verify those attachments against the promoted digest rather than adding a duplicate exporter. Scanning and attestation verification have independent failure policies. Do not label a warning-free build as a security audit.

## Migration and rollout

1. Rebase the task against the current integration head and allocate the next Alembic revision centrally. The inspected baseline has existing migrations; never assume a globally free next number.
2. Prefer additive schema and compatible readers/writers. Document how old queued jobs, unknown calls, approvals, source references and output revisions survive upgrade.
3. Exercise empty install and supported previous-release upgrade on real PostgreSQL with populated synthetic work. Validate security-critical foreign keys, constraints and role grants.
4. Use the current supported single-host maintenance model for incompatible worker/schema changes: identify work, quiesce the relevant writers, create and validate backup, stop old workers, migrate, start matching images and verify.
5. A failed upgrade leaves a diagnosable stopped or restricted state under existing tooling; never erase data or unknown reservations to get a green health result.
6. Rollback means the explicitly supported binary/schema compatibility path, or restoration into an empty separate destination from a validated backup. A reverse migration must not be assumed safe for new data.

The existing operator commands are documented in `docs/OPERATIONS.md` and `docs/DEPLOYMENT.md`. They are not ordinary per-card test commands. Restore/upgrade against a real installation needs its concrete maintenance authorization and backup evidence; a synthetic rehearsal can proceed in an isolated test environment.

## Completion gates

**Core product:** the ordinary UI can create manual work without a model; configure/use native specialists; plan and run scoped work; retain context through setup; view versioned outputs; inspect sources; request changes; record exact reviews; and understand bounded stops and recovery.

**Experience:** Home/Assistant/Work/Mission/Inbox/Team/Knowledge/Settings form a coherent production experience. The selected visual direction is implemented with shared components. Populated and failure states are verified at laptop/narrow sizes and with keyboard use. User observations, internal visual review and automated fixture checks are separately identified.

**Authority and durability:** private and cross-workspace data stay scoped; new resources have role tests; revoked grants stop future use; duplicates/restarts preserve intent; unknown effects are reconciled; money and QA/review semantics remain honest.

**Operations:** the declared host supports installation, monitoring, key rotation, bounded capacity, migration, backup and restore. Missing real IdP/provider acceptance remains a named limitation and blocks the corresponding support claim.

**Documentation:** setup, concepts, first useful task, model preparation, Agent Studio, tools, outputs/reviews, routines, recovery and upgrade guides match actual production behavior. Unimplemented integrations remain labelled unavailable.

## Promotion and authorization

Prepare the complete candidate and evidence before asking for any final deployment/publishing decision that has not already been authorized. This package itself authorizes no production mutation or merge. Existing session authorization governs future implementation work; do not insert an unnecessary approval after every reversible step. A draft PR is a reviewable handoff, not an implicit release.

## After release

Track task completion and recovery success, help requests, time to first useful output, rejected/stale decisions, failure causes, unresolved costs, queue delay and source/citation correctness. Collect only purposeful operational data under explicit retention; do not add private prompt capture by default. Review recurrent failures and turn them into bounded task cards with reproducible evidence.

Improve native skills/processes through versioned proposals and held-out evaluation. A favorable model opinion or aggregate score cannot hide a scope/security regression. Each later capability enters the same contracts and release evidence; the platform grows without making its normal user flow progressively harder.

## Source-stage candidate tooling and final handoff

The read-only `scripts/release_candidate.py` inspector and its [candidate record](../acceptance/release-candidate.md) define exact source and evidence identities without running tests or promoting a release. See the [user journeys](../USER_JOURNEYS.md), [upgrade and recovery packet](../UPGRADE_RELEASE_PACKET.md), [M9 status](M9_IMPLEMENTATION_STATUS.md) and [final Codex development and validation handoff](CODEX_FINAL_HANDOFF.md). Structural packet completion is not independent evidence authenticity, acceptance or release authorization.
