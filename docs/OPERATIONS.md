# Operations and recovery

## Find a failed or stalled service

Use `make local-status` or `make server-status` on the corresponding installation. Use `make server-logs SERVICE=api` for the server API, or set `SERVICE` to the affected worker. `make local-smoke` verifies the browser origin and its API path. `make server-smoke` checks the server HTTP and anonymous access boundaries.

In a Workspace, open **Settings → Access, audit and operations**. Compare the queued count, oldest work, running work, unknown outcomes and observation time. Capture the exact installation revision with `make server-report`. Store the report privately.

For an unknown model outcome, open **Run details** and check the provider-side record before dispatching again. A workspace administrator can follow **Review unresolved model requests** and reconcile usage against the provider receipt. Preserve the original outcome and record what was observed. [Model connection guide](MODEL_CONNECTIONS.md#request-and-inspect-one-reply)

In OIDC mode, **Workspace members** identifies your effective role and describes the role selected in the form. After updating a member, check the new role and corresponding audit entry. In **Security audit**, select **Filter by action** to query the recorded history for this workspace, or use **Load older events** to continue from the displayed page. **Search loaded events** searches fetched events by details such as actor, affected member and request ID.

**Export audit JSON** includes up to the 500 most recent events for the selected action. The file records the workspace, applied action, export request ID and whether older matching records were omitted. The action filter applies to the export. Search text applies to the on-screen results. Each export is recorded in the workspace audit history. Keep exports private.

In OIDC mode, open **Account → Manage sessions** to see active browser sessions for your own account. Select **Revoke session** and confirm to sign out another browser on its next request. Use **Account → Sign out** for this browser. A start time can be unavailable for sessions created before this feature. Revocation ends an application session. If the identity provider still has an active sign-in, that browser may be able to sign in again through the provider.

## Back up and restore a server installation

Create a backup to a new private directory on the deployment host.

```sh
make server-backup BACKUP=/path/to/new/private-backup
make server-validate-backup BACKUP=/path/to/new/private-backup
```

The backup quiesces application writers while it captures PostgreSQL and workspace files. Preserve its manifest with both archives. Store server configuration, credentials, and encryption keys separately with appropriate access. Test recovery on an isolated installation using the backed-up source and images, a fresh Compose project and empty volumes.

```sh
make server-restore ENV_FILE=.local/recovery.env BACKUP=/path/to/new/private-backup CONFIRM=RESTORE_EMPTY
```

Restore leaves application services stopped and revokes saved browser sessions. Review the restored configuration and credentials, apply the matching DB role grants when enabled, then run the follow-up health and access checks before opening the destination. Verify a sample of Workspace data and stored artifacts.

## Upgrade and roll back

Schedule a maintenance window and keep a validated backup. Use a clean checkout of the reviewed revision with a matching `AGENTIC_COMPANY_RELEASE`.

```sh
make server-doctor
make server-upgrade CONFIRM=UPGRADE_PRIVATE_SERVER
make server-smoke
```

If upgrade fails, the tool leaves application writers stopped and reports the backup location. Recover into an empty Compose project with the prior matching source, images, and backup. Review the recovered state before changing the browser destination.

For an incident, record the first observed time, version, affected scope and sanitized evidence. Use synthetic data in a public issue. The repository's **Security** tab describes how to submit a private report.
