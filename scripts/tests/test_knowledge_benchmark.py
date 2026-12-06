"""The benchmark detects missing and leaked results, not only a green fixture."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import knowledge_benchmark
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


def test_versioned_retrieval_corpus_reports_reproducible_authorized_scores():
    dataset = DATASET.with_name("knowledge_retrieval_v2.json")
    first = benchmark(dataset)
    second = benchmark(dataset)
    for result in (first, second):
        assert result["status"] == "PASS"
        assert result["query_count"] == 11 and result["executed_count"] == 14
        assert result["failed_count"] == result["skipped_count"] == 0
        assert result["denied_hit_count"] == result["invalid_citation_count"] == result["stale_hit_count"] == 0
        assert result["exact_match_rate"] == result["precision_at_5"] == result["recall_at_5"] == 1
        assert len(result["pinned_citation_rejections"]) == 3
        assert all(rejection["passed"] for rejection in result["pinned_citation_rejections"])
    for key in ("dataset_sha256", "corpus_sha256", "exact_match_rate", "precision_at_5", "recall_at_5"):
        assert first[key] == second[key]


@pytest.mark.parametrize(("damage", "counter"), [
    ("private-result", "denied_hit_count"),
    ("stale-revision", "stale_hit_count"),
    ("wrong-quote", "invalid_citation_count"),
])
def test_benchmark_rejects_relevant_but_unverifiable_hits(tmp_path, monkeypatch, damage, counter):
    fixture = json.loads(DATASET.with_name("knowledge_retrieval_v2.json").read_text())
    first = fixture["phases"][0]
    query_id = "private-denial" if damage == "private-result" else "exact-identifier"
    first["queries"] = [query for query in first["queries"] if query["id"] == query_id]
    fixture["phases"] = [first]
    manifest = tmp_path / "scoped-citation.json"
    manifest.write_text(json.dumps(fixture))

    search = knowledge_benchmark.search_visible_knowledge

    def controlled_hit(session, workspace_id, principal_id, query, *, limit):
        actor = "local-operator" if damage == "private-result" else principal_id
        hit, = search(session, workspace_id, actor, query, limit=limit)
        if damage == "stale-revision":
            hit = replace(hit, revision=hit.revision + 1)
        elif damage == "wrong-quote":
            hit = replace(hit, quote=hit.quote + " Unverified text.")
        return [hit]

    monkeypatch.setattr(knowledge_benchmark, "search_visible_knowledge", controlled_hit)
    result = benchmark(manifest)
    assert result["status"] == "FAIL" and result["failed_count"] == 1
    assert result[counter] == 1
    assert result["cases"][0]["authorized_verified"] == []


def test_empty_benchmark_cannot_report_success(tmp_path):
    fixture = json.loads(DATASET.read_text())
    fixture["phases"] = [{"name": "unexecuted", "actions": [], "queries": []}]
    manifest = tmp_path / "empty.json"
    manifest.write_text(json.dumps(fixture))
    with pytest.raises(ValueError, match="No benchmark queries were executed"):
        benchmark(manifest)
