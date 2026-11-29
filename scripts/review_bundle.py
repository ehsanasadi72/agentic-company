"""Build revision-bound source and static documentation archives for review."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def build_docs(source: Path, site: Path, epoch: str) -> None:
    subprocess.run([sys.executable, "-m", "mkdocs", "build", "--strict", "--site-dir", str(site)],
                   cwd=source, env={**os.environ, "SOURCE_DATE_EPOCH": epoch}, check=True)


def build_bundle(root: Path, output: Path) -> None:
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("Use a clean checkout to build a review bundle.")
    output = output.resolve()
    if output.exists():
        raise ValueError("Choose a new output directory for the review bundle.")
    revision = git(root, "rev-parse", "--verify", "HEAD")
    epoch = git(root, "show", "-s", "--format=%ct", revision)
    prefix = f"agentic-company-{revision}"
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".review-", dir=output.parent) as temporary:
        scratch = Path(temporary)
        result = scratch / "result"
        result.mkdir()
        source_tar = result / f"{prefix}.tar"
        git(root, "-c", "tar.umask=0022", "archive", "--format=tar",
            f"--prefix={prefix}/", f"--output={source_tar}", revision)
        subprocess.run(["tar", "-xf", str(source_tar), "-C", str(scratch)], check=True)
        source = scratch / prefix
        site = scratch / "site"
        build_docs(source, site, epoch)
        docs_tar = result / f"agentic-company-docs-{revision}.tar"
        subprocess.run(["tar", "--sort=name", "--owner=0", "--group=0", "--numeric-owner",
                        "--mode=u=rwX,go=rX", f"--mtime=@{epoch}", "-cf", str(docs_tar),
                        "-C", str(site), "."], check=True)

        artifacts = []
        for archive in (source_tar, docs_tar):
            subprocess.run(["gzip", "-n", str(archive)], check=True)
            compressed = archive.with_suffix(".tar.gz")
            with compressed.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            artifacts.append({"name": compressed.name, "sha256": checksum, "bytes": compressed.stat().st_size})
        api = tomllib.loads((source / "apps/api/pyproject.toml").read_text(encoding="utf-8"))
        web = json.loads((source / "apps/web/package.json").read_text(encoding="utf-8"))
        manifest = {"revision": revision, "api_version": api["project"]["version"], "web_version": web["version"],
                    "artifacts": artifacts}
        (result / "release.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        (result / "SHA256SUMS").write_text(
            "".join(f"{item['sha256']}  {item['name']}\n" for item in artifacts), encoding="utf-8",
        )
        result.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/review"))
    args = parser.parse_args()
    try:
        root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))
        build_bundle(root, args.output)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Review bundle written to {args.output}")


if __name__ == "__main__":
    main()
