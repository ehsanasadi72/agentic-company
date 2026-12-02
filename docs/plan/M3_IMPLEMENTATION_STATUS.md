# M3 implementation status

M3 contains 19 canonical cards. The implementation and acceptance ledgers remain separate.

| Card | Production implementation | Remaining |
| --- | --- | --- |
| ORG-04 | Invitation table and migration 0105, exact OIDC issuer/subject binding, finite single-use token, create/list/revoke/accept routes, current admin and atomic audit/membership transitions | API-unit, API-scope and PostgreSQL evidence |
| ORG-05 | Existing Workspace Administration invitation create/copy/revoke/history and standalone authenticated fragment landing; local mode explanation and session/permission handling | UX-17/UX-21 broader journeys and required evidence |

No email matching, external notification or identity-provider mutation is performed. Direct member grants supersede target invitations; issuer demotion/revocation permanently invalidates pending invitations. A used token cannot be accepted again. Secret recovery is deliberately unsupported: refresh history, revoke an unwanted pending invitation and explicitly create another. The share link places the token in a fragment; the recipient's landing keeps it only in tab memory, allows sign-in in a separate tab and requires explicit acceptance. The API requires the exact target identity, not merely possession of the link. Existing local access is unchanged.

Apply 0104 and 0105 in sequence, with matched API/worker deployment and current DB role grants. The invitation table is API-only. No tests, builds, deployments or validation were initiated. M3 currently has 0/19 accepted, 2 in progress and 17 not started; M4 remains unimplemented in this pass.

Implementation PR: [#39](https://github.com/ehsanasadi72/agentic-company/pull/39).
