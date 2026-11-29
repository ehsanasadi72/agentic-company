"""Pure static QA security tests. No execution of repository code."""
import hashlib
from dataclasses import replace

import pytest

from agentic_company.qa_evidence import ArtifactBinding, InvalidArtifact, verify_artifact


def checksum(value):
    return hashlib.sha256(value).hexdigest()


def model_binding(value, filename="src/example.py"):
    return ArtifactBinding(
        workspace_id="workspace-01", mission_id="mission-01", execution_id="execution-01",
        worktree_id="worktree-01", proposal_id="proposal-01", source_kind="model",
        file_path=filename, plan_sha256="a" * 64,
        proposal_sha256=checksum(value), applied_sha256=checksum(value),
    )


def write(root, name, value):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(value)
    return target


def test_valid_python_always_remains_blocked_without_functional_tests(tmp_path):
    data = b"def greet():\n    return 'ok'\n"
    write(tmp_path, "src/example.py", data)
    report = verify_artifact(tmp_path, model_binding(data))
    assert report.status == "blocked"
    assert not report.release_ready
    assert report.functional_tests == "not_run"
    assert [x.status for x in report.checks] == ["pass", "pass", "not_run"]
    assert report.evidence_sha256 == verify_artifact(tmp_path, model_binding(data)).evidence_sha256


def test_proposal_mismatch_rejected(tmp_path):
    data = b"result = 1\n"
    wrong = replace(model_binding(data), proposal_sha256="f" * 64)
    assert verify_artifact(tmp_path, wrong).checks[0].code == "PROPOSAL_HASH_MISMATCH"


def test_manual_approval_is_not_misrepresented_as_model_proposal(tmp_path):
    data = b'{"valid":true}'
    write(tmp_path, "config.json", data)
    manual = ArtifactBinding(
        mission_id="m", workspace_id="w", execution_id="e",
        worktree_id="t", file_path="config.json", plan_sha256="a" * 64,
        applied_sha256=checksum(data), source_kind="manual",
    )
    assert verify_artifact(tmp_path, manual).status == "blocked"
    with pytest.raises(InvalidArtifact):
        verify_artifact(tmp_path, replace(manual, proposal_id="forged"))


def test_missing_model_proposal_rejected(tmp_path):
    with pytest.raises(InvalidArtifact):
        verify_artifact(tmp_path, replace(model_binding(b"x"), proposal_id=None))


def test_changed_artifact_never_passes(tmp_path):
    before = b"answer=1\n"
    write(tmp_path, "src/example.py", b"answer=2\n")
    report = verify_artifact(tmp_path, model_binding(before))
    assert report.status == "failed"
    assert report.checks[0].code == "ARTIFACT_CHANGED"


def test_invalid_python_syntax_fails_without_running_it(tmp_path):
    bad = b"def invalid(:\n  pass\n"
    write(tmp_path, "src/example.py", bad)
    report = verify_artifact(tmp_path, model_binding(bad))
    assert report.status == "failed"
    assert report.checks[1].code == "STATIC_SYNTAX_INVALID"


def test_json_syntax_parser_no_execution(tmp_path):
    good = b'{"ok":true}'
    write(tmp_path, "payload.json", good)
    assert verify_artifact(tmp_path, model_binding(good, "payload.json")).checks[1].status == "pass"
    bad = b'{"ok": nope}'
    write(tmp_path, "payload.json", bad)
    assert verify_artifact(tmp_path, model_binding(bad, "payload.json")).checks[1].status == "fail"


def test_php_bytes_only_not_claimed_tested(tmp_path):
    data = b'<?php echo "hello";'
    write(tmp_path, "index.php", data)
    report = verify_artifact(tmp_path, model_binding(data, "index.php"))
    assert report.status == "blocked"
    assert report.checks[1].status == "not_run"


@pytest.mark.parametrize("filename", [
    "../secret.py", "/etc/passwd", "config/.env", ".git/config",
    "node_modules/file.py", "src/./x.py", "src//x.py",
    "src/x.py\\../../secret", "file.bin",
])
def test_unsafe_file_paths_rejected(tmp_path, filename):
    with pytest.raises(InvalidArtifact):
        verify_artifact(tmp_path, model_binding(b"x", filename))


def test_symlink_target_and_parent_are_not_followed(tmp_path):
    outside = tmp_path.parent / "outside-file.py"
    outside.write_text("secret\n")
    src = tmp_path / "src"
    src.mkdir()
    (src / "example.py").symlink_to(outside)
    assert verify_artifact(tmp_path, model_binding(b"secret\n")).status == "failed"
    (src / "example.py").unlink()
    src.rmdir()
    src.symlink_to(tmp_path.parent, target_is_directory=True)
    assert verify_artifact(tmp_path, model_binding(b"secret\n", "src/outside-file.py")).status == "failed"


def test_does_not_execute_embedded_python_code(tmp_path, monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: pytest.fail("Unexpected shell"))
    data = b"import os\nos.system('echo never-run')\n"
    write(tmp_path, "src/example.py", data)
    report = verify_artifact(tmp_path, model_binding(data))
    assert report.status == "blocked"


def test_missing_artifact_never_passes(tmp_path):
    assert verify_artifact(tmp_path, model_binding(b"not present")).status == "failed"
