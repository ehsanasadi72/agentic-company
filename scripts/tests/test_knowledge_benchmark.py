"""The benchmark detects missing and leaked results, not only a green fixture."""
import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knowledge_benchmark import DATASET, benchmark, corpus_text


def test_fixed_lexical_dataset_covers_scope_revision_revoke_and_no_answer():
    result = benchmark()
    assert result["execution_kind"] == "synthetic_fixture"
    assert result["status"] == "PASS"
    assert result["query_count"] == 12
    assert result["exact_match_rate"] == result["precision_at_5"] == result["recall_at_5"] == 1
    assert all(case["quotes_valid"] for case in result["cases"])


def test_benchmark_detects_a_wrong_expected_source(tmp_path: Path):
    changed = json.loads(DATASET.read_text())
    changed["phases"][0]["queries"][0]["expected"] = ["b_catalog"]
    path = tmp_path / "wrong.json"
    path.write_text(json.dumps(changed))
    result = benchmark(path)
    assert result["status"] == "FAIL"
    assert result["exact_match_rate"] < 1


def test_local_corpus_measurement_uses_real_file_hashes_and_workspace_scope(tmp_path: Path):
    alpha = tmp_path / "alpha.md"
    beta = tmp_path / "beta.md"
    alpha.write_text("Alpha specifies a bounded catalogue review before publishing.")
    beta.write_text("Beta describes a private inventory reconciliation schedule.")
    manifest = {
        "schema": "agentic-company-knowledge-benchmark-v1", "dataset_version": "local-test-1",
        "documents": [
            {"key": "alpha_doc", "workspace": "alpha", "title": "Alpha", "path": str(alpha),
             "visibility": "workspace"},
            {"key": "beta_doc", "workspace": "beta", "title": "Beta", "path": str(beta),
             "visibility": "workspace"},
        ],
        "phases": [{"name": "baseline", "actions": [], "queries": [
            {"workspace": "alpha", "actor": "viewer", "query": "bounded catalogue review",
             "expected": ["alpha_doc"]},
            {"workspace": "alpha", "actor": "viewer", "query": "private inventory reconciliation",
             "expected": []},
        ]}],
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    result = benchmark(path)
    assert result["execution_kind"] == "local_repository_corpus"
    assert result["status"] == "PASS"
    assert result["corpus_sha256"] and result["corpus_sha256"] != result["dataset_sha256"]
    assert all(case["quotes_valid"] for case in result["cases"])
    assert str(alpha) not in json.dumps(result)


def test_local_corpus_reader_rejects_final_symlink(tmp_path: Path):
    original = tmp_path / "original.md"
    original.write_text("Private text")
    linked = tmp_path / "link.md"
    linked.symlink_to(original)
    with pytest.raises(OSError):
        corpus_text(str(linked))
