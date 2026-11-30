#!/usr/bin/env python3
"""Run versioned local fixtures and report real-provider gates honestly."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from pytest_evidence import aggregate_status, run_pytest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "scripts/evaluations/m0_m2_v1.json"
TEST_NODE = re.compile(r"^(?:apps/api|scripts)/tests/test_[A-Za-z0-9_]+\.py::test_[A-Za-z0-9_]+$")
SCENARIO_ID = re.compile(r"^[A-Z0-9-]+$")


def load_manifest(path: Path = MANIFEST) -> tuple[dict, str]:
    raw = path.read_bytes()
    value = json.loads(raw)
    if (not isinstance(value, dict) or set(value) != {"schema", "dataset_version", "scenarios"} or
            value["schema"] != "agentic-company-evaluation-manifest-v1" or
            not isinstance(value["dataset_version"], str) or
            not re.fullmatch(r"[a-z0-9_]{1,60}", value["dataset_version"]) or
            not isinstance(value["scenarios"], list) or not 1 <= len(value["scenarios"]) <= 30):
        raise ValueError("Invalid evaluation manifest")
    seen = set()
    for scenario in value["scenarios"]:
        if not isinstance(scenario, dict) or not SCENARIO_ID.fullmatch(str(scenario.get("id", ""))):
            raise ValueError("Invalid scenario ID")
        if scenario["id"] in seen:
            raise ValueError("Duplicate scenario ID")
        seen.add(scenario["id"])
        if scenario.get("kind") == "fixture":
            if set(scenario) != {"id", "kind", "test"} or not TEST_NODE.fullmatch(str(scenario["test"])):
                raise ValueError("Invalid fixture test selector")
        elif scenario.get("kind") == "real_provider":
            if set(scenario) != {"id", "kind", "reason"} or not isinstance(scenario["reason"], str):
                raise ValueError("Invalid real-provider gate")
        else:
            raise ValueError("Unsupported scenario kind")
    return value, hashlib.sha256(raw).hexdigest()


def source_revision(root: Path = ROOT) -> str:
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal"],
                                    cwd=root, text=True)
    if dirty:
        raise ValueError("Evaluation requires a clean committed source tree")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Unknown source revision")
    return revision


def evaluate(manifest: dict, manifest_sha256: str, revision: str, *,
             python: str = sys.executable, root: Path = ROOT,
             runner=subprocess.run, knowledge_dataset: Path | None = None,
             corpus_runner=None) -> dict:
    results = []
    for scenario in manifest["scenarios"]:
        base = {"id": scenario["id"], "evidence_type": scenario["kind"]}
        if scenario["kind"] == "real_provider":
            results.append({**base, "status": "NOT_RUN", "reason": scenario["reason"]})
            continue
        start = time.monotonic()
        execution = run_pytest([scenario["test"]], root=root, python=python, runner=runner)
        result = {**base, "status": execution["status"], "test": scenario["test"],
                  "reason": execution["code"], "exit_code": execution["exit_code"],
                  "passed_count": execution["counts"]["passed"], "execution": execution}
        if "output_sha256" in execution:
            result["output_sha256"] = execution["output_sha256"]
        result["duration_ms"] = int((time.monotonic() - start) * 1000)
        results.append(result)
    if knowledge_dataset is not None:
        if not knowledge_dataset.is_absolute():
            raise ValueError("Knowledge dataset path must be absolute")
        if corpus_runner is None:
            from knowledge_benchmark import benchmark
            corpus_runner = benchmark
        start = time.monotonic()
        try:
            corpus = corpus_runner(knowledge_dataset)
            if (corpus.get("execution_kind") != "local_repository_corpus" or
                    corpus.get("status") not in {"PASS", "FAIL"} or
                    type(corpus.get("query_count")) is not int or corpus["query_count"] < 1):
                raise ValueError("Knowledge corpus did not yield a valid local report")
            result = {"id": "KN-06-LOCAL-CORPUS", "evidence_type": "local_repository_corpus",
                      "status": corpus["status"], "dataset_sha256": corpus["dataset_sha256"],
                      "corpus_sha256": corpus["corpus_sha256"], "query_count": corpus["query_count"],
                      "precision_at_5": corpus["precision_at_5"],
                      "recall_at_5": corpus["recall_at_5"]}
        except (OSError, ValueError, RuntimeError, KeyError, TypeError):
            result = {"id": "KN-06-LOCAL-CORPUS", "evidence_type": "local_repository_corpus",
                      "status": "FAIL", "reason": "CORPUS_EVALUATION_FAILED"}
        result["duration_ms"] = int((time.monotonic() - start) * 1000)
        results.append(result)
    overall = aggregate_status(item["status"] for item in results)
    return {"schema": "agentic-company-evaluation-report-v1", "created_at": datetime.now(timezone.utc).isoformat(),
            "source_revision": revision, "source_dirty": False,
            "manifest_sha256": manifest_sha256, "dataset_version": manifest["dataset_version"],
            "overall": overall, "scenarios": results}


def write_private(report: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if path.parent.stat().st_mode & 0o077:
        raise ValueError("Evaluation directory must be private")
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        json.dump(report, output, ensure_ascii=False, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--knowledge-dataset", type=Path,
                        help="Absolute path to a private local-document knowledge manifest")
    args = parser.parse_args()
    try:
        manifest, digest = load_manifest()
        revision = source_revision()
        report = evaluate(manifest, digest, revision, knowledge_dataset=args.knowledge_dataset)
        path = args.output or ROOT / ".local/evaluations" / (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + revision[:12] + ".json")
        write_private(report, path)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Evaluation not recorded: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"artifact": str(path), "overall": report["overall"],
                      "fixture_pass": sum(item["evidence_type"] == "fixture" and
                                          item["status"] == "PASS" for item in report["scenarios"]),
                      "fixture_skipped": sum(item["evidence_type"] == "fixture" and
                                              item["status"] == "SKIPPED" for item in report["scenarios"]),
                      "fixture_partial": sum(item["evidence_type"] == "fixture" and
                                              item["status"] == "PARTIAL" for item in report["scenarios"]),
                      "fixture_not_run": sum(item["evidence_type"] == "fixture" and
                                              item["status"] == "NOT_RUN" for item in report["scenarios"]),
                      "local_corpus_fail": sum(item["evidence_type"] == "local_repository_corpus" and
                                               item["status"] == "FAIL" for item in report["scenarios"]),
                      "real_not_run": sum(item["evidence_type"] == "real_provider" and
                                          item["status"] == "NOT_RUN" for item in report["scenarios"])}))
    return 1 if report["overall"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
