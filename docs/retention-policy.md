# Native retention and audit durability policy

No installation-wide expiration period is inferred from data age. Operators define retention under their organization's requirements.

| Record | Current lifecycle | Physical removal |
|---|---|---|
| Managed artifacts | Owner-scoped preview, existing individual revoke tombstone; preserve content and revision pins | Not enabled by this policy |
| Knowledge, Skills, configuration and release revisions | Existing immutable provenance and scoped access rules | Never removed by this policy |
| Model Runs, reservations and effects | Keep charge/evidence history; unresolved effects retain authority and reserved capacity | Never removed by this policy |
| Security audit | Authoritative DB and optional redacted bounded export | No automatic deletion |
| Backup and external copies | Separate private operator retention and recovery policy | Independent lifecycle; revocation does not erase backups |

The admin-only GET `/api/workspaces/{workspace_id}/operations/retention-preview?older_than_days=90` returns count and bytes for artifacts belonging to the current principal in that Workspace. The age is an explicit selection, not an expiration policy (1–3650 days). The response contains no artifact IDs and confirms zero reclaimable bytes. A preview is not permission to delete or export any artifact. The existing per-artifact authorization still governs revoke/download.

Bounded bulk cleanup and reference-complete physical purge are intentionally not implemented in this checkpoint; they require a reviewed reference and concurrent lifecycle contract. Do not use manual SQL deletion as a fallback.

Use the current Workspace-admin audit export with `redacted: true` for the optional local sink (maximum 500 events and 512 KiB canonical envelope). Keep the exact export privately, and run `python3 scripts/store_audit_export.py --source /private/export.json --destination /private/audit-spool --workspace-id <workspace-uuid>` with a pre-existing owner-only spool directory. The tool verifies scope and SHA-256, writes a private digest-named file atomically and accepts exact repeat delivery. An integrity digest is not a signature. The DB remains authoritative if the sink fails. The export truncation flag means older matching events are omitted: it is not a complete archive. No remote delivery or automatic retention deletion is enabled.
