# Security policy

Use GitHub's private vulnerability reporting from the repository Security tab. Include the affected release, scope, conditions, and a minimal reproduction with synthetic data. Keep credentials, customer records, and live installation details out of the report body. If private reporting is unavailable, ask for a private contact channel in a public issue without including vulnerability details.

The latest tagged alpha receives fixes during the preview. Local operator access binds the web and API to loopback. A network installation uses OIDC, HTTPS, independently scoped credentials, and the deployment guide. Keep execution and write grants off unless a reviewed workflow requires them.

See [architecture](docs/ARCHITECTURE.md) for boundaries and [public readiness](docs/PUBLIC_READINESS.md) for the security work before a general release.
