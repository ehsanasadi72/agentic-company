import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile

import pytest

from scripts import review_bundle


@pytest.fixture
def checkout(tmp_path):
    root = tmp_path / "checkout"
    root.mkdir()
    def git(*args):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    git("init")
    git("config", "user.name", "Sample Author")
    git("config", "user.email", "sample@example.invalid")
    git("config", "commit.gpgsign", "false")
    files = {
        ".gitignore": ".env\n",
        "apps/api/pyproject.toml": '[project]\nversion = "1.0.0"\n',
        "apps/web/package.json": '{"version":"1.0.0"}\n',
        "docs/index.md": "# Sample\n",
    }
    for name, value in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "Create sample project")
    (root / ".env").write_text("IGNORED_FIXTURE=local\n", encoding="utf-8")
    return root


def test_bundle_records_exact_revision_and_is_reproducible(checkout, tmp_path, monkeypatch):
    def build_docs(source: Path, site: Path, epoch: str) -> None:
        assert source != checkout
        assert not (source / ".env").exists()
        assert epoch == review_bundle.git(checkout, "show", "-s", "--format=%ct", "HEAD")
        site.mkdir()
        (site / "index.html").write_text((source / "docs/index.md").read_text(), encoding="utf-8")

    monkeypatch.setattr(review_bundle, "build_docs", build_docs)
    first, second = tmp_path / "first", tmp_path / "second"
    review_bundle.build_bundle(checkout, first)
    previous_umask = os.umask(0o002)
    try:
        review_bundle.build_bundle(checkout, second)
    finally:
        os.umask(previous_umask)
    manifest = json.loads((first / "release.json").read_text())
    assert manifest["revision"] == review_bundle.git(checkout, "rev-parse", "HEAD")
    assert manifest["api_version"] == manifest["web_version"] == "1.0.0"
    for entry in manifest["artifacts"]:
        artifact = first / entry["name"]
        content = artifact.read_bytes()
        assert hashlib.sha256(content).hexdigest() == entry["sha256"]
        assert len(content) == entry["bytes"]
        assert content == (second / artifact.name).read_bytes()
    assert (first / "SHA256SUMS").read_bytes() == (second / "SHA256SUMS").read_bytes()
    with tarfile.open(first / manifest["artifacts"][0]["name"]) as source:
        assert all(not name.endswith("/.env") for name in source.getnames())


def test_dirty_checkout_cannot_create_bundle(checkout, tmp_path):
    (checkout / "docs/index.md").write_text("Uncommitted content", encoding="utf-8")
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="clean checkout"):
        review_bundle.build_bundle(checkout, output)
    assert not output.exists()
