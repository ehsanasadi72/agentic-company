# REL-04 — Integrated release candidate record

**Status:** blocked for integrated acceptance. The [Codex integration record](m9-integration-evidence.md) covers scoped test and deployment results. GATE-06 acceptance remains open.

## Exact candidate inspector

From a clean full Git checkout at the selected develop candidate, Codex runs:

```sh
python3 scripts/release_candidate.py
```

The inspector reads committed source identity, actual migration ancestry, dependency input hashes and both canonical progress ledgers. It returns JSON and exits 2 while any card, ledger validation or integrated evidence remains blocked. It does not run tests, builds, migrations, provider calls, Docker or network operations; it does not change Git or a deployment.

After actual validation, use a separate exact descendant commit for ledger/evidence metadata if needed. The permitted changes relative to the source candidate are the two canonical progress JSON ledgers, generated TASKS.md and top-level acceptance Markdown records. Candidate source and release documentation must stay unchanged. Keep a clean checkout of the original source candidate and the metadata commit available in Git.

```sh
python3 scripts/release_candidate.py \
  --candidate "$CANDIDATE_SHA" \
  --ledger-ref "$EVIDENCE_LEDGER_SHA" \
  --packet /private/integrated-release-evidence.json
```

This separation avoids pretending that a later evidence-recording commit was the previously tested source. Any actual source change requires a new candidate and new applicable integrated evidence.

## Private evidence input

The packet is one bounded JSON object with these exact top-level fields:

| Field | Contract |
|---|---|
| schema_version | Integer 1 |
| candidate | The exact candidate object emitted by the inspector, including commit, tree, versions, schema_heads and input_sha256 |
| images | Exactly api and web; each has image_id, distribution_digest (null for undistributed candidate), source_commit and attestations |
| evidence | Actual typed [v1 receipts](../plan/evidence-schema.json), using exact_commit or same_tree on the candidate checkout |
| scenario_bindings | One evidence_id/check_id link per required integrated scenario emitted by the inspector |
| support_matrix | Named actual host/provider/identity combinations, with the four required evidence links below |
| unresolved_reservations | Actual nonnegative count, including unknown outcomes; a nonzero count blocks completion |
| limitations | One or more safe repository-relative or immutable public references to documented known limitations |

Each image's attestations object has exactly provenance, sbom and scan entries. Each entry identifies evidence_id, check_id, artifact_id and the actual SHA-256 of the corresponding typed artifact. At least one real-service receipt must identify both candidate images. A supported combination has exactly host_profile, provider_profile, identity_profile, host_case, provider_case, identity_case and database_case. Profiles are bounded lowercase identifiers, not credentials or host addresses. Each case is an evidence_id/check_id link to actual Docker/native-stack, live-model, real secured OIDC or restricted PostgreSQL evidence respectively.

Scenario IDs are coverage keys, not invented test selectors. Link them to the actually selected and executed case IDs. The required scenarios include keyless entry, native mission delivery, independent output rework, cross-scope denial, PostgreSQL roles, real identity lifecycle, interruption/recovery, supported upgrade, restore, protocol authority, reservation reconciliation, English publication and human acceptance. The human reviewer must be actual, not a model claiming to be human. Missing prerequisites are BLOCKED/NOT_RUN.

The inspector checks structural consistency using the existing receipt validator and exact Git checkout identity. It does not authenticate a report's signer, fetch artifacts, inspect external image attestations, prove the asserted environment or certify the meaning of scenario links. Codex and the independent reviewer verify actual report bytes, image subjects, provenance, scans and support-combination applicability before acceptance. A structurally complete packet is reported as REVIEW_PACKET_COMPLETE, not a release authorization.

## Remaining gate ownership

REL-03 requires the actual operator-followed [user journeys](../USER_JOURNEYS.md) and [upgrade/recovery packet](../UPGRADE_RELEASE_PACKET.md). REL-04 requires all predecessor gates and exact integrated receipts. GATE-06, E-GATE-05 and A-17 remain unaccepted; Codex records actual evidence under the [final handoff](../plan/CODEX_FINAL_HANDOFF.md). Main, release tags, registries and production deployments remain untouched until separately authorized.
