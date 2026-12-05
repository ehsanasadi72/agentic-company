# Releasing

The public repository starts with a reviewed snapshot and its own version history. Each release uses an annotated `vMAJOR.MINOR.PATCH` tag, optionally with a SemVer prerelease suffix. For the first candidate, the image and Web version is `0.3.0-alpha.1`. Python packages use the equivalent `0.3.0a1`.

Before tagging, run tests from a fresh checkout, scan the Git history and release tree, and check the first-run guide. Pin the exact source revision for any deployment exercise. Keep private logs, data, screenshots, infrastructure names, and credentials outside the public repository.

The **Publish release images** workflow is manually dispatched with the annotated tag. It checks ancestry on `main` and builds the API runtime and static Web server images. Images carry revision and version labels, build provenance and an SBOM attestation. The workflow publishes a version tag and a source revision tag. Copy the resulting registry digests into the release evidence and use digest references when verifying an installation.

The **CI** workflow runs API, frontend and clean Local installation checks on pull requests, including forks, and on pushes to `develop` and `main`. For a promotion, check CI on the resulting branch commit. The install job seeds the workshop and software preview projects, then repeats each seed and checks that the links stay the same. Workflow permissions are read-only. Keep deployment credentials and production environments separate from contributor workflows.

## Review a source bundle

The **Documentation** workflow attaches a review bundle to Actions runs for pull requests and for pushes to `develop` and `main`. It archives the exact PR head or pushed branch commit and builds the static docs from that archive. The bundle is retained for seven days and includes the two archives, their SHA-256 checksums and a manifest with the revision and the API and Web versions.

To reproduce the bundle locally, run from a clean Linux checkout with Python 3.12 or later, Git, GNU tar and gzip. Use a virtual environment for the docs dependencies.

```sh
python -m pip install -r requirements-docs.txt
python scripts/review_bundle.py
(cd dist/review && sha256sum -c SHA256SUMS)
```

Use `--output` with a new directory to reproduce a bundle alongside an earlier one. Compare `release.json` with the pull request head and check the checksums before extracting. Add the database migration head, exact CI runs, and installation and recovery evidence to the release record. For image distribution, retain the digests and confirm that the registry attachments correspond to those digests.

## Documentation site

Run `python -m pip install -r requirements-docs.txt` and `python -m mkdocs build --strict` from a virtual environment. Open the built site at `dist/site/index.html` through a local HTTP server. To publish reviewed docs, configure the repository's Pages source to **GitHub Actions** and dispatch **Documentation** on `main`. The deployment job publishes the artifact produced by that run.

## Integrated candidate review

Before any tag or image publication, use the [release candidate evidence contract](acceptance/release-candidate.md) and [upgrade packet](UPGRADE_RELEASE_PACKET.md). The read-only inspector records actual source identity and blocked prerequisites; a complete metadata packet still requires actual evidence inspection and the owner's promotion authorization. The current development handoff is [here](plan/CODEX_FINAL_HANDOFF.md).
