# Releasing

The public repository starts with a reviewed snapshot and its own version history. Each release uses an annotated `vMAJOR.MINOR.PATCH` tag, optionally with a SemVer prerelease suffix. For the first candidate, the image and Web version is `0.3.0-alpha.1`. Python packages use the equivalent `0.3.0a1`.

Before tagging, run tests from a fresh checkout, scan the Git history and release tree, and check the first-run guide. Pin the exact source revision for any deployment exercise. Keep private logs, data, screenshots, infrastructure names, and credentials outside the public repository.

The **Publish release images** workflow is manually dispatched with the annotated tag. It checks ancestry on `main` and builds the API runtime and static Web server images. Images carry the revision and version labels, build provenance, and an SBOM attestation. It publishes both a semantic tag and an immutable source revision tag. GitHub releases and their visibility remain maintainer actions.

The **CI** workflow runs read-only API and frontend checks on temporary runners, including PRs from forks. Keep deployment credentials and production environments separate from contributor workflows.
