#!/usr/bin/env python3
"""Measure the native lexical baseline on a fixed, disposable two-Workspace corpus."""
import hashlib
import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/api"))
from agentic_company.db import KnowledgeRevisionRow, KnowledgeSourceRow, make_session_factory  # noqa: E402
from agentic_company.knowledge_search import search_visible_knowledge  # noqa: E402
from agentic_company.main import create_app  # noqa: E402

DATASET = ROOT / "scripts/evaluations/knowledge_lexical_v1.json"


def corpus_text(path: str) -> tuple[str, str]:
    """Read a bounded local document without following a final symlink."""
    target = Path(path)
    if not target.is_absolute():
        raise ValueError("Corpus paths must be absolute")
    descriptor = os.open(target, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 100_000:
            raise ValueError("Corpus document must be a bounded regular file")
        raw = stream.read(100_001)
    if not raw or len(raw) > 100_000 or b"\x00" in raw:
        raise ValueError("Corpus document has invalid content")
    try:
        content = raw.decode("utf-8")
    except UnicodeError:
        raise ValueError("Corpus document must be UTF-8 text") from None
    return content, hashlib.sha256(raw).hexdigest()


def benchmark(dataset_path: Path = DATASET) -> dict:
    raw = dataset_path.read_bytes()
    fixture = json.loads(raw)
    if fixture.get("schema") != "agentic-company-knowledge-benchmark-v1":
        raise ValueError("Unsupported benchmark dataset")
    if not fixture.get("documents"):
        raise ValueError("Benchmark needs documents")
    file_backed = ["path" in item for item in fixture["documents"]]
    if any(file_backed) and not all(file_backed):
        raise ValueError("Do not mix synthetic and local corpus documents")
    corpus_hashes = {}
    cases = []
    with tempfile.TemporaryDirectory(prefix="agentic-company-knowledge-benchmark-") as directory:
        url = f"sqlite:///{Path(directory) / 'benchmark.db'}"
        engine, factory = make_session_factory(url)
        try:
            with TestClient(create_app(url)) as client:
                workspaces = {name: client.post("/api/workspaces", json={
                    "name": f"Benchmark {name}", "blueprint_id": "blank"}).json()["id"]
                    for name in ("alpha", "beta")}
                documents = {}
                for item in fixture["documents"]:
                    wid = workspaces[item["workspace"]]
                    if file_backed[0]:
                        content, corpus_hashes[item["key"]] = corpus_text(item["path"])
                    else:
                        content = item["content"]
                    response = client.post(f"/api/workspaces/{wid}/knowledge/sources", json={
                        "request_id": str(uuid4()), "title": item["title"],
                        "content": content, "format": "text",
                        "visibility": item["visibility"]})
                    if response.status_code != 201:
                        raise RuntimeError("Benchmark document setup failed")
                    documents[item["key"]] = response.json()["id"]
                keys = {value: key for key, value in documents.items()}
                for phase in fixture["phases"]:
                    for action in phase["actions"]:
                        item = next(doc for doc in fixture["documents"] if doc["key"] == action["key"])
                        wid, sid = workspaces[item["workspace"]], documents[action["key"]]
                        base = f"/api/workspaces/{wid}/knowledge/sources/{sid}"
                        version = client.get(base).json()["version"]
                        if action["kind"] == "revise":
                            result = client.post(base + "/revisions", json={
                                "request_id": str(uuid4()), "expected_version": version,
                                "content": action["content"]})
                            expected_status = 201
                        elif action["kind"] == "revoke":
                            result = client.delete(base, params={"expected_version": version})
                            expected_status = 204
                        else:
                            raise ValueError("Unsupported benchmark action")
                        if result.status_code != expected_status:
                            raise RuntimeError("Benchmark action failed")
                    for case in phase["queries"]:
                        wid = workspaces[case["workspace"]]
                        actor = "local-operator" if case["actor"] == "owner" else "benchmark-viewer"
                        with factory() as session:
                            hits = search_visible_knowledge(session, wid, actor, case["query"], limit=5)
                            observed = [keys[hit.source_id] for hit in hits]
                            quotes_valid = True
                            for hit in hits:
                                source = session.get(KnowledgeSourceRow, hit.source_id)
                                revision = session.scalar(select(KnowledgeRevisionRow).where(
                                    KnowledgeRevisionRow.source_id == hit.source_id,
                                    KnowledgeRevisionRow.revision == hit.revision))
                                quotes_valid &= bool(source and revision and source.workspace_id == wid and
                                    source.status == "active" and source.current_revision == hit.revision and
                                    (source.visibility == "workspace" or source.owner_principal_id == actor) and
                                    hashlib.sha256(revision.content.encode()).hexdigest() == hit.content_sha256 and
                                    revision.content[hit.start:hit.end] == hit.quote)
                        expected = case["expected"]
                        correct = len(set(observed) & set(expected))
                        precision = correct / len(observed) if observed else float(not expected)
                        recall = correct / len(expected) if expected else float(not observed)
                        cases.append({"phase": phase["name"], "query": case["query"],
                            "workspace": case["workspace"], "actor": case["actor"],
                            "expected": expected, "observed": observed,
                            "exact": set(observed) == set(expected), "quotes_valid": quotes_valid,
                            "precision_at_5": precision, "recall_at_5": recall})
        finally:
            engine.dispose()
    passed = all(case["exact"] and case["quotes_valid"] for case in cases)
    return {"schema": "agentic-company-knowledge-benchmark-report-v1",
            "dataset_version": fixture["dataset_version"],
            "dataset_sha256": hashlib.sha256(raw).hexdigest(),
            "execution_kind": "local_repository_corpus" if any(file_backed) else "synthetic_fixture",
            "corpus_sha256": hashlib.sha256(json.dumps(corpus_hashes, sort_keys=True).encode()).hexdigest()
                if corpus_hashes else None,
            "status": "PASS" if passed else "FAIL",
            "query_count": len(cases),
            "exact_match_rate": sum(case["exact"] for case in cases) / len(cases),
            "precision_at_5": sum(case["precision_at_5"] for case in cases) / len(cases),
            "recall_at_5": sum(case["recall_at_5"] for case in cases) / len(cases),
            "cases": cases}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DATASET)
    args = parser.parse_args()
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise RuntimeError("Benchmark artifact requires a clean source tree")
    result = benchmark(args.dataset)
    result["source_sha"] = sha
    result["recorded_at_utc"] = datetime.now(timezone.utc).isoformat()
    folder = ROOT / ".local/evaluations"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    if folder.is_symlink():
        raise RuntimeError("Evaluation directory cannot be a symlink")
    os.chmod(folder, 0o700)
    name = "knowledge-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + sha[:12] + ".json"
    fd = os.open(folder / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2, sort_keys=True)
        output.write("\n")
    print(json.dumps({"status": result["status"], "execution_kind": result["execution_kind"],
        "query_count": result["query_count"], "precision_at_5": result["precision_at_5"],
        "recall_at_5": result["recall_at_5"], "artifact": str(folder / name)}))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
