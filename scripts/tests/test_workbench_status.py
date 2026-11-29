"""Only read a scoped Workbench artifact after its durable receipt is present."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workbench_sandbox import WorkbenchError, _save_receipt, _write_private, sha, status


def test_status_verifies_saved_artifact_and_rejects_tampering(tmp_path):
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    scope = {"workspace_id": "store_workspace", "run_id": "inspection_run"}
    directory = root / "store_workspace.inspection_run"
    directory.mkdir(mode=0o700)
    attempt = {**scope, "version": 1, "capability": "terminal.inspect", "created_at": "2026-11-21T12:00:00Z",
        "source_sha256": "1" * 64, "manifest_sha256": "2" * 64, "sandbox_image_id": "sha256:" + "3" * 64,
        "container_name": "agentic-company-wb-" + "4" * 32}
    _save_receipt(directory / "attempt.json", attempt)
    incomplete = status(output_root=root, **scope)
    assert incomplete == {**scope, "status": "unknown", "error_code": "WORKBENCH_RESULT_UNCONFIRMED"}

    blob = b'{"fixture": "synthetic output"}'
    _write_private(directory / "command.json", blob)
    artifact = {"name": "command.json", "sha256": sha(blob), "size_bytes": len(blob)}
    _save_receipt(directory / "result.json", {**attempt, "status": "completed", "exit_code": 0, "artifact": artifact})
    assert status(output_root=root, **scope) == {**scope, "status": "completed", "artifact": artifact}

    (directory / "command.json").write_bytes(blob.replace(b"output", b"change"))
    with pytest.raises(WorkbenchError, match="WORKBENCH_ARTIFACT_INVALID"):
        status(output_root=root, **scope)


def test_status_refuses_a_run_directory_symlink(tmp_path):
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    (root / "store_workspace.inspection_run").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(WorkbenchError, match="PRIVATE_OUTPUT_DIRECTORY_REQUIRED"):
        status(output_root=root, workspace_id="store_workspace", run_id="inspection_run")
