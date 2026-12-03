# Opt-in Staging draft summary provider contract

Source: [PR #66](https://github.com/ehsanasadi72/agentic-company/pull/66). This defines a second concrete external effect; it is not a claim that an existing WooCommerce or arbitrary Staging endpoint implements it.

The provider exposes the following authenticated JSON resources under the existing /agentic_company/v1 root, using a distinct summary-specific token:

- GET /drafts/{resource_id}/summary: exact object with resource_id (UUID string), revision (positive integer), summary (single line, at most 160 characters).
- PUT /drafts/{resource_id}/summary: exact JSON body {"summary": "..."}; require If-Match containing the reviewed summary revision and Idempotency-Key containing the operation UUID. Atomically update only this field and its revision, and persist the operation receipt before returning success. A changed revision or conflicting operation ID must not mutate the target. An exact repeated operation returns the recorded outcome. No draft publication.
- GET /summary-operations/{operation_id}: exact object with operation_id, resource_id, operation_kind ("draft.summary.set"), previous_revision, revision (previous + 1), summary_sha256 (SHA-256 of exact UTF-8 summary). The receipt must describe the actual applied operation, not a promise or a generic response.

Provision a private worker-owned credential file named {workspace_id}.{environment_id}.summary.json inside AGENTIC_COMPANY_EXTERNAL_OPERATION_SECRETS_DIR. Its exact keys are origin (approved Staging HTTPS origin), resource_id, operation_kind ("draft.summary.set"), and token. Permissions must be owner-only; no secrets in Git. The existing label credential file cannot authorize this effect.

The human-reviewed proposal pins the workspace, Project, Site, environment revision/origin, resource UUID, field effect/version, expected revision, exact new field value and proposer. The secured reviewer must be independent and live. The worker commits its dispatch marker before sending and never repeats a potentially sent write automatically. After an ambiguous response, only bounded GET readback is performed. A valid operation receipt and compatible current revision establish a recorded application, not functional QA or continuing content equality after later writes. An inconclusive receipt remains unknown. Provider implementation and verification are deployment prerequisites. No synthetic evidence is accepted.
