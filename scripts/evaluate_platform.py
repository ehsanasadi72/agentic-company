#!/usr/bin/env python3
"""Run a pinned fixture evaluation without treating it as live acceptance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

from pytest_evidence import aggregate_status, run_pytest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "evals/platform_cases_v2.json"
ALLOWED_NODES = frozenset({
    "apps/api/tests/test_mission_tasks.py::test_materialization_preserves_full_approved_unicode_steps_and_replays",
    "apps/api/tests/test_migrations.py::test_initial_migration_matches_application_metadata",
    "apps/api/tests/test_security.py::test_workspace_rbac_filters_lists_and_both_path_parameter_styles",
    "apps/api/tests/test_security.py::test_workspace_routes_have_explicit_inventory_and_unknown_paths_are_denied",
    "apps/api/tests/test_model_run_results.py::test_missing_usage_never_releases_reservation_or_claims_success",
    "apps/api/tests/test_knowledge_sources.py::test_workspace_visibility_private_owner_and_role",
    "apps/api/tests/test_grounded_response.py::test_cited_answer_is_structured_and_settled",
    "apps/api/tests/test_grounded_response.py::test_no_answer_is_explicit_and_settled",
    "apps/api/tests/test_chat_tool_dispatch.py::test_confirmed_tool_turn_reads_once_and_settles_both_provider_steps",
    "apps/api/tests/test_chat_tool_dispatch.py::test_source_revoked_between_read_and_continuation_stops_second_send",
    "apps/api/tests/test_task_interactions.py::test_parent_consultation_uses_only_a_verified_child_return[none-sqlite]",
    "apps/api/tests/test_task_interactions.py::test_parent_consultation_uses_only_a_verified_child_return[finish-sqlite]",
    "apps/api/tests/test_mission_tasks.py::test_task_consultation_count_stops_additional_model_requests",
})
CASE_ID = re.compile(r"[a-z][a-z0-9_]{2,63}\Z")


class EvaluationError(Exception):
    pass


def load_manifest(path: Path = MANIFEST) -> tuple[dict, str, str]:
    raw = path.read_bytes()
    if len(raw) > 64000:
        raise EvaluationError("Manifest too large")
    try:
        manifest = json.loads(raw)
    except (ValueError, UnicodeError):
        raise EvaluationError("Invalid manifest") from None
    if not isinstance(manifest, dict) or set(manifest) != {"version", "fixture_cases", "live_cases"}:
        raise EvaluationError("Invalid manifest schema")
    if manifest["version"] not in {"platform-cases-v1", "platform-cases-v2"}:
        raise EvaluationError("Unsupported manifest version")
    fixtures, live = manifest["fixture_cases"], manifest["live_cases"]
    if not isinstance(fixtures, list) or not isinstance(live, list) or not fixtures or len(fixtures) > 30 or len(live) > 30:
        raise EvaluationError("Invalid case count")
    identifiers = set()
    nodes = set()
    for case in fixtures:
        if not isinstance(case, dict) or set(case) != {"id", "test_node"} or case["test_node"] not in ALLOWED_NODES:
            raise EvaluationError("Unapproved fixture node")
        if case["test_node"] in nodes:
            raise EvaluationError("Duplicate fixture node")
        nodes.add(case["test_node"])
    for case in fixtures + live:
        if not isinstance(case, dict) or not isinstance(case.get("id"), str) or not CASE_ID.fullmatch(case["id"]) or case["id"] in identifiers:
            raise EvaluationError("Invalid or duplicate case ID")
        identifiers.add(case["id"])
    for case in live:
        if (set(case) != {"id", "requires"} or not isinstance(case["requires"], str) or
                not 1 <= len(case["requires"]) <= 160):
            raise EvaluationError("Invalid live case")
    fixture_bytes = b"".join(node.encode("utf-8") + b"\0" + (ROOT / node.split("::", 1)[0]).read_bytes()
                             for node in sorted(nodes))
    return manifest, hashlib.sha256(raw).hexdigest(), hashlib.sha256(fixture_bytes).hexdigest()


def git_identity() -> tuple[str, str]:
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise EvaluationError("Working tree must be clean for exact-source evaluation")
    return git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")


def evaluate(manifest: dict, *, python: str = sys.executable, run=subprocess.run) -> list[dict]:
    results = []
    for case in manifest["fixture_cases"]:
        start = time.monotonic()
        execution = run_pytest([case["test_node"]], root=ROOT, python=python, runner=run)
        results.append({"id": case["id"], "kind": "fixture", "status": execution["status"],
                        "test_node": case["test_node"], "code": execution["code"],
                        "execution": execution,
                        "elapsed_ms": int((time.monotonic() - start) * 1000)})
    results.extend({"id": case["id"], "kind": "live", "status": "NOT_RUN",
                    "requires": case["requires"], "code": "LIVE_EVIDENCE_REQUIRED"}
                   for case in manifest["live_cases"])
    return results


def write_report(report: dict, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if directory.is_symlink():
        raise EvaluationError("Artifact directory cannot be a symlink")
    os.chmod(directory, 0o700)
    name = "platform-" + report["source_sha"][:12] + "-" + report["started_at"].replace(":", "").replace("-", "") + ".json"
    path = directory / name
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / ".local/evaluations")
    args = parser.parse_args()
    manifest, config_sha, dataset_sha = load_manifest()
    source_sha, tree_sha = git_identity()
    started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    results = evaluate(manifest)
    report = {"schema": "platform-eval-v1", "started_at": started,
              "source_sha": source_sha, "tree_sha": tree_sha,
              "config_version": manifest["version"], "config_sha256": config_sha,
              "dataset_sha256": dataset_sha, "results": results,
              "overall": aggregate_status(row["status"] for row in results)}
    path = write_report(report, args.output_dir)
    print(json.dumps({"artifact": str(path), "overall": report["overall"],
                      "fixture_pass": sum(row["status"] == "PASS" for row in results),
                      "fixture_fail": sum(row["status"] == "FAIL" for row in results),
                      "fixture_skipped": sum(row["kind"] == "fixture" and row["status"] == "SKIPPED" for row in results),
                      "fixture_partial": sum(row["kind"] == "fixture" and row["status"] == "PARTIAL" for row in results),
                      "fixture_not_run": sum(row["kind"] == "fixture" and row["status"] == "NOT_RUN" for row in results),
                      "live_not_run": sum(row["kind"] == "live" and row["status"] == "NOT_RUN" for row in results)}))
    return 1 if report["overall"] == "FAIL" else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (EvaluationError, OSError, subprocess.CalledProcessError) as exc:
        print(type(exc).__name__ + ": evaluation could not start", file=sys.stderr)
        raise SystemExit(2) from None
