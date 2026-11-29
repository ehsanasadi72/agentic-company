# Releasing

The public repository starts with a reviewed snapshot and its own version history. Each release uses an annotated `vMAJOR.MINOR.PATCH` tag, optionally with a SemVer prerelease suffix. For the first candidate, the image and Web version is `0.3.0-alpha.1`. Python packages use the equivalent `0.3.0a1`.

Before tagging, run tests from a fresh checkout, scan the Git history and release tree, and check the first-run guide. Pin the exact source revision for any deployment exercise. Keep private logs, data, screenshots, infrastructure names, and credentials outside the public repository.

The **Publish release images** workflow is manually dispatched with the annotated tag. It checks ancestry on `main` and builds the API runtime and static Web server images. Images carry revision and version labels, build provenance and an SBOM attestation. The workflow publishes a version tag and a source revision tag. Copy the resulting registry digests into the release evidence and use digest references when verifying an installation.

The **CI** workflow runs API, frontend and clean Local installation checks on temporary runners, including PRs from forks. The install job seeds the workshop and software preview projects, then repeats each seed and checks that the links stay the same. Workflow permissions are read-only. Keep deployment credentials and production environments separate from contributor workflows.

## Review a source bundle

Run from a clean checkout of the candidate. Archive committed files with the Git revision and record the checksum alongside the bundle. The following commands create a local review bundle.

```sh
set -eu
revision="$(git rev-parse --verify HEAD)"
mkdir -p dist
review_dir="$(mktemp -d dist/release-review.XXXXXX)"
archive="agentic-company-${revision}.tar.gz"
git archive --format=tar --prefix="agentic-company-${revision}/" \
  --output="$review_dir/${archive%.gz}" "$revision"
gzip -n "$review_dir/${archive%.gz}"
(cd "$review_dir" && sha256sum "$archive" > "$archive.sha256")
```

Check the checksum in a fresh directory and review the archive contents. Record the API and Web version, database migration head, exact CI runs, and tested environments in the release evidence. For image distribution, retain the digests and confirm that the registry attachments correspond to those digests. Include installation and recovery evidence from the same candidate. Human review and live acceptance are recorded separately.

## Documentation site

Run `python -m pip install -r requirements-docs.txt` and `python -m mkdocs build --strict` from a virtual environment. Open the built site at `dist/site/index.html` through a local HTTP server. The repository's **Documentation** workflow validates pull requests that change site inputs. To publish reviewed docs, configure the repository's Pages source to **GitHub Actions** and dispatch **Documentation** on `main`. The deployment job publishes the artifact produced by that run.
