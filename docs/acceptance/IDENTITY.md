# Isolated Keycloak browser acceptance

[PR #102](https://github.com/ehsanasadi72/agentic-company/pull/102) corrects the realm configuration used in the disposable identity fixture. Keycloak requires the requested browser scope on the imported client. The fixture also assigns the authenticated user's Subject claim to API access tokens. The application still verifies the issuer, signature, audience, required scope and subject. [Keycloak Subject mapper behavior](https://www.keycloak.org/docs/26.7.4/upgrading/)

The rehearsal tested source `2dbfa2b6acebe2a1d7403b683bae5c0ff50ec535`, tree `bdb0a7106d5366826fc0b7c9d9cf1929acf4b114`. The API used the `agentic_company_api` role on a fresh PostgreSQL 17 database migrated to `0137_signed_skill_packages`. The browser served the unchanged production Web assets from the parent checkpoint and trusted the ephemeral test CA. The Keycloak 26.8.2 container used `quay.io/keycloak/keycloak@sha256:7e66a96e4739239070aeaf72e4c5decf0f7f682cfc725b9f7ea2b336eaba38b3`. Both HTTPS endpoints bound to loopback.

| Area | Observed behavior |
|---|---|
| Browser admission | Real authorization code and S256 reached the exact callback. Reusing the callback failed. The application session cookie was Secure, HttpOnly and SameSite Lax. Protected mutation with missing CSRF failed. |
| Bearer validation | Keycloak issued an access token with required scope, exact API audience and authenticated subject. The API accepted it and rejected the browser ID token and a bearer issued by the separate master realm. |
| Workspace authorization | The issued ID tokens contained the fixture groups. Group holders saw an empty Workspace list before a native grant. Viewer, editor and reviewer received their scoped capabilities after a grant. Removing the editor's membership denied the next request from the open tab. |
| Session revocation | Revoking the second browser session denied its next request and preserved the first. App sign-out rejected replay of the prior cookie. Keycloak SSO persisted and established a fresh app session. |
| Rotation, expiry and outage | A higher-priority signing key signed the next real login. The API refreshed its trusted keys and accepted that login. Moving the selected persisted session past its expiry denied its next request. Stopping Keycloak with a cold discovery cache returned 503 for new login. |

Sixteen checks passed. The two focused fixture tests also passed. [Sanitized receipt](assets/identity/report.json) · [Synthetic viewer directory](assets/identity/synthetic-viewer-workspaces.png) · [Revoked browser session](assets/identity/revoked-browser-session.png)

Use the [disposable realm procedure](../plan/KEYCLOAK_FIXTURE.md) for reproduction. The rehearsal ran the application with an explicit HTTPS transport trusting only its test CA for the identity connection. The expiry check used the private migrated database to age one synthetic session. The source and restore environments for application backup were validated separately in the [private-server rehearsal](m8-private-recovery.md).

This evidence applies to the isolated Keycloak fixture. Production proxy and domain validation, optional back-channel logout and model-provider acceptance remain separate.
