# Optional Keycloak compatibility fixture (E-IDN-01)

This is a disposable private-host fixture, not a deployed service or a supported-version declaration. Codex selects and records a reviewed exact image digest, compatible Keycloak version, trusted HTTPS origin and actual results. Local mode must remain unaffected.

1. Prepare an owner-only external client secret file and a temporary directory outside the repository. Generate the realm JSON using `scripts/keycloak_fixture.py --public-url <application HTTPS origin> --secret-file <external file> --output <new realm JSON>`. It contains a disposable client secret; do not commit, print or distribute it. The generator does not start anything.
2. Set `KEYCLOAK_FIXTURE_IMAGE` to an explicitly reviewed `quay.io/keycloak/keycloak@sha256:...` digest, `KEYCLOAK_FIXTURE_ORIGIN` to the exact HTTPS origin, and the fixture realm/certificate/key and bootstrap env paths. In the owner-only external bootstrap environment set the compatible release's bootstrap admin username/password; do not reuse real credentials. The compose service binds to loopback only. Ensure the container user can read the mounted private fixture files, without making secrets world-readable. Provide private DNS/routing and trusted TLS that work for both the browser and the application containers. Never disable verification to make this fixture work.
3. Codex may start the isolated service with `docker compose -f compose.keycloak-fixture.yml up -d`; verify the issuer equals `<origin>/realms/agentic-company-fixture`. In the fixture admin UI set temporary passwords for the generated synthetic accounts and obtain their actual stable subjects. Configure only the exact intended bootstrap subject in the app. Use `examples/oidc.env.example` and the existing OIDC overlay with the browser client ID and distinct API audience/scope from the fixture.
4. Record the actual version, image digest, TLS/issuer, browser/client/audience, scope/mapper behavior, test commit and results. Remove the disposable volumes, generated secret realm JSON and credentials when finished. Do not remove any non-fixture data.

## Compatibility matrix

| Scenario | Required observation |
| --- | --- |
| Local mode | No Keycloak dependency or changed Local membership |
| Browser code + S256 | Exact redirect, state/nonce validation, secure cookie and CSRF |
| Logout and session replay | Local browser session revoked; IdP SSO behavior recorded separately |
| Distinct API audience | Access token only with exact API audience/scope; ID token rejected as API token |
| Invalid issuer, client, scope, expired token | Denied with no Workspace data |
| JWKS rotation | Valid rotated key accepted after bounded refresh; invalid/unknown key denied |
| Exact subject grants and invitations | Manual role lifecycle, wrong subject, wrong issuer and replay denied |
| Group/client-role claims | Capture redacted claim shape; mapping preview is not an authoritative grant |
| IdP unavailable | Explicit unavailable state; no bypass of signature or issuer validation |

The [isolated Keycloak acceptance](../acceptance/IDENTITY.md) records the cases exercised with an exact issuer image, trusted TLS, actual browser sessions and restricted PostgreSQL. Managed membership reconciliation, bounded workload revocation and service-principal delegation are separate E-IDN-02/03/04 work.

For the later draft identity slice, provision a separate disposable service client/audience and signed service marker only in the isolated fixture, not a production realm. Supply exact groups/client roles in verified login tokens. Exercise the 0115/0116 scenarios in CODEX_M3_HANDOFF.md. This is a verification requirement, not evidence that these clients or claims have already been configured.

## Optional back-channel logout acceptance

Codex: explicitly enable the feature in the disposable fixture, configure the browser client back-channel logout URL to `<public-url>/api/auth/backchannel-logout`, require a provider session ID, and exercise actual signed provider events, rejection paths, replay and concurrent sign-in/logout. Record the observed results; do not infer provider compatibility from implementation.
