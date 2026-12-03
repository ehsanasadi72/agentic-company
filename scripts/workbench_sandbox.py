"""Run one reviewed, offline Workbench capability on the operator's local Docker daemon."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import uuid
import zlib

from functional_qa_sandbox import IDENTITY_RE, SHA_RE, SandboxInputError, read_exact, sha
from workbench_payload import MAX_OUTPUT_BYTES, PROFILE_LABEL, PROFILES, VIEWPORT, inspect_text, deterministic_result

MANIFEST_LIMIT = 4096
IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
CONTAINER_ID = re.compile(r"[0-9a-f]{64}")
CONTAINER_NAME = re.compile(r"agentic-company-wb-[0-9a-f]{32}")
RUN_LABEL = "org.agentic_company.sandbox.run"
TERMINAL_EXTENSIONS = frozenset({".txt", ".md", ".json", ".yaml", ".yml", ".csv", ".py", ".ts", ".tsx", ".js", ".css"})
BROWSER_EXTENSIONS = frozenset({".html", ".htm"})
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MOUNT_FILE_LIMIT = 16 * 1024 * 1024
MEMORY_LIMIT = 512 * 1024 * 1024
PIDS_LIMIT = 96
TIMEOUT_SECONDS = 25
SANDBOX_USER = "65534:65534"


class WorkbenchError(ValueError):
    pass


@dataclass(frozen=True)
class Manifest:
    workspace_id: str
    run_id: str
    capability: str
    source_path: str
    source_sha256: str
    image_id: str

    def __post_init__(self) -> None:
        if not IDENTITY_RE.fullmatch(self.workspace_id) or not IDENTITY_RE.fullmatch(self.run_id):
            raise WorkbenchError("INVALID_SCOPE")
        if self.capability not in PROFILES or not SHA_RE.fullmatch(self.source_sha256):
            raise WorkbenchError("INVALID_CAPABILITY_OR_SOURCE")
        if not IMAGE_ID.fullmatch(self.image_id):
            raise WorkbenchError("IMAGE_NOT_APPROVED")

    @classmethod
    def review(cls, raw: bytes, expected_sha: str, approved_image: str) -> Manifest:
        if len(raw) > MANIFEST_LIMIT or sha(raw) != expected_sha:
            raise WorkbenchError("MANIFEST_REVIEW_MISMATCH")
        try:
            fields = json.loads(raw, object_pairs_hook=_unique_keys)
        except (ValueError, RecursionError):
            raise WorkbenchError("INVALID_MANIFEST") from None
        if (not isinstance(fields, dict) or set(fields) != {
                "version", "workspace_id", "run_id", "capability", "source_path", "source_sha256", "image_id"}
                or type(fields["version"]) is not int or fields["version"] != 1
                or any(not isinstance(fields[key], str) for key in fields if key != "version")):
            raise WorkbenchError("INVALID_MANIFEST")
        if fields["image_id"] != approved_image:
            raise WorkbenchError("IMAGE_NOT_APPROVED")
        return cls(**{key: value for key, value in fields.items() if key != "version"})


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise WorkbenchError("DUPLICATE_MANIFEST_KEY")
        result[key] = value
    return result


def _read_bounded(path: Path, limit: int) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        meta = os.fstat(handle.fileno())
        if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or meta.st_size > limit:
            raise WorkbenchError("INVALID_FILE_TYPE_OR_SIZE")
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise WorkbenchError("INVALID_FILE_TYPE_OR_SIZE")
    return data


def _write_private(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _json_bytes(data: dict) -> bytes:
    return (json.dumps(data, sort_keys=True, ensure_ascii=True) + "\n").encode()


def _save_receipt(path: Path, value: dict) -> None:
    pending = path.with_name("." + path.name + ".pending")
    _write_private(pending, _json_bytes(value))
    os.replace(pending, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _private_directory(path: Path) -> Path:
    metadata = path.stat(follow_symlinks=False)
    if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.getuid() or metadata.st_mode & 0o077:
        raise WorkbenchError("PRIVATE_OUTPUT_DIRECTORY_REQUIRED")
    return path


def _read_receipt(path: Path) -> dict:
    try:
        report = json.loads(_read_bounded(path, MANIFEST_LIMIT), object_pairs_hook=_unique_keys)
    except (ValueError, RecursionError):
        raise WorkbenchError("WORKBENCH_RECEIPT_INVALID") from None
    if not isinstance(report, dict):
        raise WorkbenchError("WORKBENCH_RECEIPT_INVALID")
    return report


def screenshot_identity(attempt: dict, artifact: dict) -> dict:
    return {"version": 1, "workspace_id": attempt["workspace_id"], "run_id": attempt["run_id"],
            "manifest_sha256": attempt["manifest_sha256"], "source_sha256": attempt["source_sha256"],
            "sandbox_image_id": attempt["sandbox_image_id"], "viewport": list(VIEWPORT),
            "image_sha256": artifact["sha256"], "size_bytes": artifact["size_bytes"]}


def status(*, output_root: Path, workspace_id: str, run_id: str) -> dict:
    if not IDENTITY_RE.fullmatch(workspace_id) or not IDENTITY_RE.fullmatch(run_id):
        raise WorkbenchError("INVALID_SCOPE")
    root = _private_directory(output_root.resolve(strict=True))
    destination = root / f"{workspace_id}.{run_id}"
    scope = {"workspace_id": workspace_id, "run_id": run_id}
    try:
        attempt = _read_receipt(_private_directory(destination) / "attempt.json")
    except FileNotFoundError:
        return {**scope, "status": "unknown", "error_code": "WORKBENCH_ATTEMPT_UNAVAILABLE"}
    checked = {"container_name": CONTAINER_NAME, "manifest_sha256": SHA_RE,
               "source_sha256": SHA_RE, "sandbox_image_id": IMAGE_ID}
    if (set(attempt) != {"version", "capability", "created_at", *scope, *checked}
            or type(attempt["version"]) is not int or attempt["version"] != 1
            or any(attempt[key] != value for key, value in scope.items())
            or not isinstance(attempt["capability"], str) or attempt["capability"] not in PROFILES
            or any(not isinstance(attempt[key], str) or not pattern.fullmatch(attempt[key])
                   for key, pattern in checked.items())):
        raise WorkbenchError("WORKBENCH_RECEIPT_INVALID")
    try:
        result = _read_receipt(destination / "result.json")
    except FileNotFoundError:
        return {**scope, "status": "unknown", "error_code": "WORKBENCH_RESULT_UNCONFIRMED"}
    state = result.get("status")
    if (any(result.get(key) != value for key, value in attempt.items())
            or state not in ("completed", "failed", "blocked", "unknown")):
        raise WorkbenchError("WORKBENCH_RECEIPT_INVALID")
    if state == "completed":
        artifact = result.get("artifact")
        name = {"browser.screenshot": "screenshot.png", "terminal.inspect": "command.json", "document.outline": "outline.json", "document.pdf": "document.pdf", "document.docx": "document.docx"}[attempt["capability"]]
        if not isinstance(artifact, dict) or artifact.get("name") != name:
            raise WorkbenchError("WORKBENCH_ARTIFACT_INVALID")
        try:
            blob = _read_bounded(destination / name, MAX_OUTPUT_BYTES)
        except (OSError, WorkbenchError):
            raise WorkbenchError("WORKBENCH_ARTIFACT_INVALID") from None
        if (not blob or type(artifact.get("size_bytes")) is not int or artifact["size_bytes"] != len(blob)
                or artifact.get("sha256") != sha(blob) or result.get("exit_code") != 0):
            raise WorkbenchError("WORKBENCH_ARTIFACT_INVALID")
        view = {**scope, "status": state, "artifact": {"name": name, "sha256": sha(blob), "size_bytes": len(blob)}}
        if attempt["capability"] == "browser.screenshot":
            if not valid_screenshot(blob):
                raise WorkbenchError("WORKBENCH_ARTIFACT_INVALID")
            snapshot = result.get("snapshot")
            if snapshot is not None and snapshot != screenshot_identity(attempt, artifact):
                raise WorkbenchError("WORKBENCH_SNAPSHOT_INVALID")
            view["snapshot"] = snapshot
        return view
    return {**scope, "status": state}


class LocalDocker:
    def __init__(self, socket: Path, config: Path):
        if not socket.is_absolute() or not stat.S_ISSOCK(socket.stat().st_mode):
            raise WorkbenchError("LOCAL_DOCKER_SOCKET_REQUIRED")
        self.command = ["docker", "--config", str(config), "--host", f"unix://{socket}"]

    def call(self, *args, timeout: int = 8, capture: bool = True):
        return subprocess.run(
            [*self.command, *args], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=timeout, check=False,
            env={"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C"},
        )

    def json(self, *args) -> dict | list:
        result = self.call(*args)
        if result.returncode:
            raise WorkbenchError("SANDBOX_DOCKER_UNAVAILABLE")
        try:
            return json.loads(result.stdout)
        except ValueError:
            raise WorkbenchError("SANDBOX_METADATA_INVALID") from None

    def validate_image(self, manifest: Manifest) -> None:
        options = self.json("info", "--format", "{{json .SecurityOptions}}")
        if not isinstance(options, list) or not any(
                isinstance(item, str) and item.startswith("name=seccomp,")
                for item in options):
            raise WorkbenchError("SANDBOX_SECCOMP_REQUIRED")
        details = self.json("image", "inspect", "--format", "{{json .}}", manifest.image_id)
        if not isinstance(details, dict):
            raise WorkbenchError("SANDBOX_IMAGE_INVALID")
        config = details.get("Config")
        if (details.get("Id") != manifest.image_id or details.get("Os") != "linux" or
                not isinstance(config, dict) or config.get("Volumes") or
                not isinstance(config.get("Labels"), dict) or
                config["Labels"].get(PROFILE_LABEL) != PROFILES[manifest.capability]):
            raise WorkbenchError("SANDBOX_IMAGE_INVALID")

    def remove(self, name: str, container_id: str | None) -> bool:
        try:
            removed = self.call("container", "rm", "--force", container_id or name)
            if removed.returncode == 0:
                return True
            remaining = self.call("container", "ls", "--all", "--filter", f"label={RUN_LABEL}={name}",
                                  "--format", "{{.ID}}")
            return remaining.returncode == 0 and not remaining.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            return False


def verified_controls(details: dict | list, manifest: Manifest, source: Path, output: Path) -> dict:
    if not isinstance(details, dict) or details.get("Image") != manifest.image_id:
        raise WorkbenchError("SANDBOX_CONTROLS_UNVERIFIED")
    host, config, state, mounts = (details.get(name) for name in ("HostConfig", "Config", "State", "Mounts"))
    if not all(isinstance(value, dict) for value in (host, config, state)) or not isinstance(mounts, list):
        raise WorkbenchError("SANDBOX_CONTROLS_UNVERIFIED")
    checks = {
        "NetworkMode": "none", "ReadonlyRootfs": True, "Privileged": False,
        "Memory": MEMORY_LIMIT, "MemorySwap": MEMORY_LIMIT, "NanoCpus": 1_000_000_000,
        "PidsLimit": PIDS_LIMIT, "CapDrop": ["ALL"], "IpcMode": "private",
    }
    options = host.get("SecurityOpt") or []
    limits = host.get("Ulimits") or []
    expected_mounts = {
        (str(source), "/input/source", False), (str(output), "/output/result", True),
    }
    effective_mounts = {
        (mount.get("Source"), mount.get("Destination"), mount.get("RW"))
        for mount in mounts if isinstance(mount, dict) and mount.get("Type") == "bind"
    }
    if (state.get("Status") != "created" or config.get("User") != SANDBOX_USER or
            any(host.get(key) != value for key, value in checks.items()) or
            host.get("CapAdd") or host.get("Devices") or host.get("DeviceRequests") or host.get("PortBindings") or
            host.get("PidMode") == "host" or host.get("UsernsMode") == "host" or
            (host.get("LogConfig") or {}).get("Type") != "none" or
            "seccomp=builtin" not in options or not ({"no-new-privileges", "no-new-privileges=true"} & set(options)) or
            not any(isinstance(limit, dict) and limit.get("Name") == "fsize" and
                    limit.get("Soft") == MOUNT_FILE_LIMIT == limit.get("Hard") for limit in limits) or
            len(mounts) != len(expected_mounts) or effective_mounts != expected_mounts):
        raise WorkbenchError("SANDBOX_CONTROLS_UNVERIFIED")
    return {"network": "none", "read_only_root": True, "user": SANDBOX_USER, "seccomp": "builtin",
            "memory_bytes": MEMORY_LIMIT, "pids_max": PIDS_LIMIT, "timeout_seconds": TIMEOUT_SECONDS}


def create_args(name: str, manifest: Manifest, source: Path, output: Path) -> list[str]:
    # Docker parses mount flags as CSV. Controlled temp files can still live
    # beneath a caller-configured temporary directory with punctuation.
    if any("," in str(path) or '"' in str(path) or "\n" in str(path) or "\r" in str(path)
           for path in (source, output)):
        raise WorkbenchError("UNSUPPORTED_TEMP_LOCATION")
    return [
        "container", "create", "--name", name, "--label", f"{RUN_LABEL}={name}",
        "--pull=never", "--network=none", "--ipc=private",
        "--read-only", "--cap-drop=ALL", "--log-driver=none", "--no-healthcheck", "--init",
        "--security-opt=no-new-privileges", "--security-opt=seccomp=builtin",
        f"--pids-limit={PIDS_LIMIT}", f"--memory={MEMORY_LIMIT}", f"--memory-swap={MEMORY_LIMIT}",
        "--cpus=1", "--shm-size=32m",
        f"--ulimit=fsize={MOUNT_FILE_LIMIT}:{MOUNT_FILE_LIMIT}",
        f"--user={SANDBOX_USER}", "--workdir=/input", "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=64m",
        "--mount", f"type=bind,src={source},dst=/input/source,readonly",
        "--mount", f"type=bind,src={output},dst=/output/result",
        "--entrypoint=/usr/local/bin/python", manifest.image_id,
        "-IB", "/opt/agentic_company/workbench_payload.py", manifest.capability,
    ]


def valid_screenshot(data: bytes) -> bool:
    if not data.startswith(PNG_SIGNATURE):
        return False
    offset = len(PNG_SIGNATURE)
    has_image_data = False
    while offset + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + size + 12
        if end > len(data):
            return False
        if zlib.crc32(data[offset + 4:end - 4]) != struct.unpack_from(">I", data, end - 4)[0]:
            return False
        if offset == len(PNG_SIGNATURE):
            if kind != b"IHDR" or size != 13 or struct.unpack_from(">II", data, offset + 8) != VIEWPORT:
                return False
        elif kind == b"IHDR":
            return False
        if kind == b"IEND":
            return has_image_data and size == 0 and end == len(data)
        has_image_data = has_image_data or (kind == b"IDAT" and size > 0)
        offset = end
    return False


def _artifact(manifest: Manifest, source: bytes, result_file: Path) -> tuple[str, bytes]:
    if manifest.capability == "browser.screenshot":
        blob = _read_bounded(result_file, MAX_OUTPUT_BYTES)
        if not valid_screenshot(blob):
            raise WorkbenchError("SCREENSHOT_INVALID")
        return "screenshot.png", blob
    if manifest.capability.startswith("document."):
        blob = _read_bounded(result_file, MAX_OUTPUT_BYTES)
        if blob != deterministic_result(manifest.capability, source):
            raise WorkbenchError("DOCUMENT_EVIDENCE_INVALID")
        return {"document.outline": "outline.json", "document.pdf": "document.pdf", "document.docx": "document.docx"}[manifest.capability], blob
    blob = _read_bounded(result_file, 1024)
    expected = inspect_text(source)
    declared = json.loads(blob, object_pairs_hook=_unique_keys)
    if (declared != expected or type(declared["lines"]) is not int or type(declared["bytes"]) is not int):
        raise WorkbenchError("COMMAND_EVIDENCE_INVALID")
    return "command.json", _json_bytes(expected)


def _launch(docker: LocalDocker, name: str, manifest: Manifest, source: Path, output: Path) -> dict:
    args = create_args(name, manifest, source, output)
    container_id = None
    controls = None
    result = {"status": "blocked", "error_code": "SANDBOX_START_UNAVAILABLE"}
    try:
        created = docker.call(*args)
        if created.returncode == 0:
            identity = created.stdout.decode("ascii").strip()
            if CONTAINER_ID.fullmatch(identity):
                container_id = identity
                details = docker.json("container", "inspect", "--format", "{{json .}}", container_id)
                controls = verified_controls(details, manifest, source, output)
                docker.call("container", "start", "--attach", container_id, timeout=TIMEOUT_SECONDS, capture=False)
                state = docker.json("container", "inspect", "--format", "{{json .State}}", container_id)
                if (not isinstance(state, dict) or state.get("Status") != "exited" or
                        type(state.get("ExitCode")) is not int):
                    raise WorkbenchError("SANDBOX_EXIT_UNCONFIRMED")
                if state.get("ExitCode") == 0:
                    result = {"status": "completed", "exit_code": 0}
                else:
                    result = {"status": "failed", "exit_code": state.get("ExitCode"),
                              "error_code": "SANDBOX_PAYLOAD_FAILED"}
    except subprocess.TimeoutExpired:
        result = ({"status": "blocked", "error_code": "SANDBOX_TIMEOUT"} if container_id else
                  {"status": "unknown", "error_code": "SANDBOX_CREATE_UNCONFIRMED"})
    except KeyboardInterrupt:
        result = {"status": "blocked", "error_code": "SANDBOX_INTERRUPTED"}
    except WorkbenchError as error:
        result = {"status": "blocked", "error_code": str(error)}
    except (OSError, UnicodeError, TypeError):
        result = {"status": "blocked", "error_code": "SANDBOX_EXIT_UNCONFIRMED"}
    finally:
        stopped = docker.remove(name, container_id)
    if not stopped:
        return {"status": "unknown", "error_code": "SANDBOX_CLEANUP_UNCONFIRMED"}
    if controls is not None:
        result["verified_controls"] = controls
    return result


def run(manifest: Manifest, *, manifest_sha: str, worktree: Path, output_root: Path, socket: Path) -> dict:
    root = _private_directory(output_root.resolve(strict=True))
    destination = root / f"{manifest.workspace_id}.{manifest.run_id}"
    name = "agentic-company-wb-" + uuid.uuid4().hex
    receipt = {"version": 1, "workspace_id": manifest.workspace_id, "run_id": manifest.run_id,
               "capability": manifest.capability, "manifest_sha256": manifest_sha,
               "sandbox_image_id": manifest.image_id, "source_sha256": manifest.source_sha256,
               "container_name": name, "created_at": datetime.now(timezone.utc).isoformat()}
    extensions = BROWSER_EXTENSIONS if manifest.capability == "browser.screenshot" else ((".md", ".txt") if manifest.capability.startswith("document.") else TERMINAL_EXTENSIONS)
    try:
        source = read_exact(worktree, manifest.source_path, extensions=extensions)
    except (SandboxInputError, OSError):
        return {**receipt, "status": "blocked", "error_code": "SNAPSHOT_UNAVAILABLE"}
    if not source or sha(source) != manifest.source_sha256:
        return {**receipt, "status": "blocked", "error_code": "SOURCE_REVIEW_MISMATCH"}

    try:
        destination.mkdir(mode=0o700)
    except FileExistsError:
        raise WorkbenchError("WORKBENCH_RUN_ALREADY_RECORDED") from None
    _save_receipt(destination / "attempt.json", receipt)
    artifact = None
    try:
        with TemporaryDirectory(prefix="agentic-company-workbench-") as temporary:
            base = Path(temporary).resolve(strict=True)
            config = base / "docker-config"
            config.mkdir(mode=0o700)
            input_file, output_file = base / "snapshot", base / "result"
            input_file.write_bytes(source)
            input_file.chmod(0o444)
            output_file.touch(mode=0o600, exist_ok=False)
            output_file.chmod(0o666)
            docker = LocalDocker(socket, config)
            docker.validate_image(manifest)
            result = _launch(docker, name, manifest, input_file, output_file)
            if result["status"] == "completed":
                artifact = _artifact(manifest, source, output_file)
    except WorkbenchError as error:
        result = {"status": "blocked", "error_code": str(error)}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        result = {"status": "blocked", "error_code": "SANDBOX_INPUT_OR_OUTPUT_UNAVAILABLE"}
    if artifact is not None:
        filename, blob = artifact
        _write_private(destination / filename, blob)
        result["artifact"] = {"name": filename, "sha256": sha(blob), "size_bytes": len(blob)}
        if manifest.capability == "browser.screenshot":
            result["snapshot"] = screenshot_identity(receipt, result["artifact"])
    report = {**receipt, **result}
    _save_receipt(destination / "result.json", report)
    return report


def main() -> int:
    if sys.argv[1:2] == ["status"]:
        parser = argparse.ArgumentParser(description="Read and verify a recorded Workbench result.")
        parser.add_argument("--output-dir", type=Path, required=True)
        parser.add_argument("--workspace-id", required=True)
        parser.add_argument("--run-id", required=True)
        args = parser.parse_args(sys.argv[2:])
        try:
            report = status(output_root=args.output_dir, workspace_id=args.workspace_id, run_id=args.run_id)
        except WorkbenchError as error:
            report = {"status": "blocked", "error_code": str(error)}
        except OSError:
            report = {"status": "blocked", "error_code": "WORKBENCH_INPUT_OR_OUTPUT_UNAVAILABLE"}
        print(_json_bytes(report).decode().strip())
        return 0 if report["status"] == "completed" else 2
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--reviewed-manifest-sha256", required=True)
    parser.add_argument("--approved-image-id", required=True)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--socket", type=Path, default=Path("/var/run/docker.sock"))
    args = parser.parse_args()
    try:
        manifest = Manifest.review(_read_bounded(args.manifest, MANIFEST_LIMIT),
                                   args.reviewed_manifest_sha256, args.approved_image_id)
        report = run(manifest, manifest_sha=args.reviewed_manifest_sha256,
                     worktree=args.worktree, output_root=args.output_dir, socket=args.socket)
    except WorkbenchError as error:
        report = {"status": "blocked", "error_code": str(error)}
    except OSError:
        report = {"status": "blocked", "error_code": "WORKBENCH_INPUT_OR_OUTPUT_UNAVAILABLE"}
    print(_json_bytes(report).decode().strip())
    return 0 if report["status"] == "completed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
