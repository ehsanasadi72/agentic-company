# E-FND-02 — Typed resource, revision and workspace commit contract

Status: design contract for the native workspace repository. No production Git bridge, merge request service or release activation is implied.

## Canonical types

All references are workspace-scoped and schema-versioned. Identifiers are opaque; paths are logical, normalized relative paths, never filesystem paths supplied by a caller.

| Type | Required fields | Invariant |
| --- | --- | --- |
| ResourceRef | schema_version, workspace_id, resource_kind, resource_id | The referenced resource is resolved through its authoritative domain service and current visibility check. |
| RevisionRef | resource_ref, revision_id, revision_number, content_sha256 | Immutable content identity; a mutable current pointer is not a revision. |
| WorkspaceResource | resource_ref, current_revision, generation, status | Current pointer changes use expected generation (compare-and-swap). |
| DependencyLock | resource_ref, revision_ref, required, resolved_at | A build/evaluation resolves exact dependency revisions, never a floating latest alias. |
| WorkspaceCommit | schema_version, workspace_id, parent_commit_ids, tree_sha256, author, created_at, message | Commit is immutable and references a canonical tree. Parent order is significant. |
| TreeEntry | logical_path, resource_ref, revision_ref, mode | Paths are unique after normalization; references must belong to the same workspace. |
| BranchRef | workspace_id, name, head_commit_id, generation, protection | Ref updates are compare-and-swap; protected branches require review policy. |
| MergeRequest | source_ref, target_ref, base_commit_id, candidate_commit_id, diff_sha256, review_state, checks | Review is bound to the exact candidate diff and target generation. |
| PipelineRun | candidate_commit_id, config_digest, check_ids, result, started_at, finished_at | Each check is passed, failed, skipped or unknown; missing/skipped required checks never become success. |
| WorkspaceRelease | workspace_id, release_id, commit_id, lock_digest, manifest_digest, state | Release points to an exact reviewed commit and dependency lock. Activation/rollback is a separate authorized operation. |

## Canonical digest

1. Serialize a typed object as UTF-8 JSON with deterministic key ordering and compact separators.
2. Normalize strings to Unicode NFC; normalize logical paths to POSIX separators and reject absolute paths, dot/dot-dot, duplicate normalized paths and control characters.
3. Reject duplicate JSON keys, non-finite numbers, unknown required enum values and unsupported schema versions. Do not silently drop unknown fields from a newer required schema.
4. Represent binary/content data by SHA-256 and size; never inline secret bytes or private conversation payloads.
5. Compute SHA-256 over the canonical bytes. The digest covers schema version, scope, references, revisions and ordered parent IDs; timestamps/signatures are included only where the schema explicitly says they are identity-bearing.

## Scope, history and compatibility

- Every resource, revision, commit, branch, merge request, pipeline and release carries the same workspace_id; cross-workspace references are rejected before reads or writes.
- Reads re-check current principal, membership, resource visibility and revocation. A historical reference does not preserve old access.
- Ref mutations require expected_generation; stale updates return conflict and preserve both candidates.
- Commit history is immutable. Reverting creates a new commit; it does not delete history or restore revoked grants, credentials, approvals, effects or costs.
- Legacy resources with no immutable revision remain unversioned until an explicit reviewed snapshot is created. Do not invent a historical revision or claim reproducibility.
- Unknown schema versions fail closed for activation; read-only metadata may be displayed as unsupported without parsing arbitrary fields.

## Required golden and negative fixtures

- Golden: identical typed trees with different input key order produce the same canonical bytes and digest.
- Golden: parent order and schema version change the commit digest.
- Reject: cross-workspace resource/revision, duplicate normalized path, absolute/traversal path, unknown required schema, malformed digest, secret-bearing field.
- Reject: stale branch generation, changed merge target, changed candidate diff and dependency lock mismatch.
- Compatibility: legacy unversioned resources remain visible as unversioned but cannot be activated as a reproducible release.

## Ownership and gate

- Design owner: docs/plan/extension-briefs/E-FND-02.md.
- Future implementation ownership is assigned by domain: native registry/commit service owns immutable tree and refs; domain services own resource revisions; identity/security owns current read and activation authorization.
- No migration is allocated in this design card. A future table requires a separate migration number and lock reservation after schema review.
- Gates: plan, docs. Run python3 scripts/program_plan.py validate and strict documentation checks on the exact completion commit.
