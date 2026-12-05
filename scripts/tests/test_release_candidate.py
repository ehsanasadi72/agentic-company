"""Release inspector contracts with disposable Git history and synthetic receipts."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_candidate as candidate
from implementation_plan import source_binding_hash
from test_implementation_plan import passed


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def commit(root, changes):
    for name, value in changes.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-qm", "Synthetic inspector fixture")
    return git(root, "rev-parse", "HEAD")


def migration(revision, parent):
    return f"revision = {revision!r}\ndown_revision = {parent!r}\n"


@pytest.fixture
def checkout(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Fixture")
    git(tmp_path, "config", "user.email", "fixture@example.com")
    git(tmp_path, "config", "commit.gpgsign", "false")
    source = commit(tmp_path, {
        "apps/api/pyproject.toml": '[project]\nversion = "1.2.3"\n',
        "apps/web/package.json": '{"version": "2.3.4"}',
        "apps/web/package-lock.json": "{}",
        "requirements-docs.txt": "mkdocs==1.6.1\n",
        "apps/api/migrations/versions/one.py": migration("one", None),
        "apps/api/migrations/versions/two.py": migration("two", "one"),
    })
    return tmp_path, source


@pytest.mark.parametrize(("revision", "parent", "error"), [
    ("two", "one", "Duplicate migration revision"),
    ("three", "absent", "Missing migration ancestor"),
    ("three", "three", "Migration ancestry cycle"),
    ("three", "one", "exactly one migration head"),
])
def test_migration_graph_contract(checkout, revision, parent, error):
    root, _ = checkout
    head = commit(root, {"apps/api/migrations/versions/three.py": migration(revision, parent)})
    with pytest.raises(candidate.CandidateError, match=error):
        candidate.migration_heads(root, head)


def test_dirty_wrong_and_metadata_only_checkouts(checkout, monkeypatch):
    root, source = checkout
    monkeypatch.setattr(candidate, "program_checkpoint", lambda *_args: ([], {}, 0))
    inspected = candidate.inspect_candidate(root)
    assert inspected["candidate"]["schema_heads"] == ["two"]
    assert inspected["candidate"]["tree"] == git(root, "rev-parse", source + "^{tree}")
    assert inspected["status"] == "BLOCKED"
    assert inspected["blockers"] == ["INTEGRATED_EVIDENCE_PACKET_MISSING"]
    (root / "untracked.txt").touch()
    with pytest.raises(candidate.CandidateError, match="clean tracked checkout"):
        candidate.inspect_candidate(root)
    (root / "untracked.txt").unlink()
    evidence = commit(root, {"docs/acceptance/result.md": "Synthetic evidence\n"})
    with pytest.raises(candidate.CandidateError, match="Check out the exact candidate"):
        candidate.inspect_candidate(root, candidate=source)
    source_change = commit(root, {"requirements-docs.txt": "mkdocs==1.5.0\n"})
    git(root, "checkout", "-q", "--detach", source)
    assert candidate.inspect_candidate(root, ledger_ref=evidence)["ledger_commit"] == evidence
    with pytest.raises(candidate.CandidateError, match="changes candidate source"):
        candidate.inspect_candidate(root, ledger_ref=source_change)
    side = commit(root, {"docs/acceptance/side.md": "Unrelated synthetic evidence\n"})
    git(root, "checkout", "-q", "--detach", evidence)
    with pytest.raises(candidate.CandidateError, match="not a descendant"):
        candidate.inspect_candidate(root, ledger_ref=side)


@pytest.mark.parametrize("data", [b'{"evidence": [], "evidence": []}', b'{"value": NaN}'])
def test_noncanonical_packet_inputs_are_rejected(data):
    with pytest.raises(candidate.CandidateError):
        candidate.json_bytes(data)


def make_packet(identity):
    keys = {
        "commit": identity["commit"], "source_tree": identity["tree"],
        "tested_commit": identity["commit"], "tested_tree": identity["tree"],
    }
    api_image = "sha256:" + "1" * 64
    web_image = "sha256:" + "2" * 64
    browser = {
        "route": "/workspaces", "entry_route": "/workspaces",
        "fixture_id": "synthetic-plan", "role": "local_operator",
        "viewport": {"width": 1280, "height": 720, "device_scale_factor": 1},
        "theme": "light", "mode": "seeded",
    }
    rows, bindings = [], {}
    for name, (gate, kind, requested_service) in candidate.SCENARIOS.items():
        record = passed(gate, **keys, evidence_class=kind)
        if kind != "unit_fixture":
            record["environment"]["roles"] = ["local_operator"]
        if kind == "real_service":
            service = requested_service or "docker"
            record["service"] = {
                "kind": service, "transport": "real_service",
                "instance_id": "synthetic-instance", "configuration_sha256": "a" * 64,
                "role_context": {"oidc": "secured_roles", "postgres": "restricted_database_roles"}
                .get(service, "local_operator"),
                "schema_revision": "two", "image_digests": [api_image, web_image],
            }
        if kind == "live_model":
            record["model"] = {
                "kind": "native_inference", "transport": "live_provider",
                "provider_id": "synthetic-provider", "model_id": "synthetic-model",
                "configuration_sha256": "a" * 64, "run_ids": ["synthetic-run"],
                "receipt_sha256": "b" * 64,
            }
        if kind in {"browser_fixture", "human_review"}:
            record["browser"] = browser
        if kind == "browser_fixture":
            record["artifacts"] = [{
                **keys, "id": name, "kind": "screenshot", "browser": browser,
                "check_ids": ["fixture.check"], "reference": f"docs/fixtures/{name}.png",
                "sha256": "c" * 64, "source_binding_sha256": source_binding_hash(record["source_binding"]),
            }]
        if kind == "human_review":
            record["review"] = {
                "reviewer_kind": "human", "reviewer_id": "synthetic-reviewer", "method": "visual",
                "reviewed_evidence_ids": [bindings["keyless_entry"]["evidence_id"]],
            }
        bindings[name] = {"evidence_id": record["id"], "check_id": "fixture.check"}
        rows.append(record)
    for gate in ("plan", "api-unit", "web"):
        rows.append(passed(gate, **keys))

    images = {}
    host_id = bindings["supported_upgrade"]["evidence_id"]
    host_row = next(row for row in rows if row["id"] == host_id)
    host_row["artifacts"] = []
    for role, digest in {"api": api_image, "web": web_image}.items():
        attestations = {}
        for kind in ("provenance", "sbom", "scan"):
            artifact = role + "-" + kind
            host_row["artifacts"].append({
                **keys, "id": artifact, "kind": "report", "check_ids": ["fixture.check"],
                "reference": f"docs/fixtures/{artifact}.json", "sha256": "d" * 64,
                "source_binding_sha256": source_binding_hash(host_row["source_binding"]),
            })
            attestations[kind] = {"evidence_id": host_id, "check_id": "fixture.check",
                                  "artifact_id": artifact, "sha256": "d" * 64}
        images[role] = {"image_id": digest, "distribution_digest": None,
                        "source_commit": identity["commit"], "attestations": attestations}
    return {
        "schema_version": 1, "candidate": identity, "images": images, "evidence": rows,
        "scenario_bindings": bindings, "unresolved_reservations": 0,
        "limitations": ["docs/fixtures/limits.md"],
        "support_matrix": [{"host_profile": "fixture", "provider_profile": "fixture",
                            "identity_profile": "fixture", "host_case": bindings["supported_upgrade"],
                            "provider_case": bindings["native_mission_delivery"],
                            "identity_case": bindings["real_identity_lifecycle"],
                            "database_case": bindings["postgres_role_isolation"]}],
    }


@pytest.mark.parametrize(("alteration", "error"), [
    ("missing_receipt", "receipt contract"),
    ("wrong_tree", "identity differs"),
    ("wrong_scenario", "incompatible evidence class"),
    ("missing_attestation", "Missing supply-chain evidence"),
    ("same_image", "image identities overlap"),
    ("aliased_image", "image identities overlap"),
    ("wrong_images", "identifies both candidate images"),
    ("unsupported_profile", "lacks matching actual environment evidence"),
    ("unselected_check", "did not execute successfully"),
])
def test_packet_failures(checkout, alteration, error):
    root, source = checkout
    identity = candidate.candidate_identity(root, source)
    packet = make_packet(identity)
    if alteration == "missing_receipt":
        packet["evidence"].pop()
    elif alteration == "wrong_tree":
        packet["candidate"] = {**identity, "tree": "a" * 40}
    elif alteration == "wrong_scenario":
        packet["scenario_bindings"]["human_acceptance"] = packet["scenario_bindings"]["keyless_entry"]
    elif alteration == "missing_attestation":
        packet["images"]["api"]["attestations"].pop("sbom")
    elif alteration == "same_image":
        packet["images"]["web"]["image_id"] = packet["images"]["api"]["image_id"]
    elif alteration == "aliased_image":
        packet["images"]["web"]["distribution_digest"] = packet["images"]["api"]["image_id"]
    elif alteration == "wrong_images":
        packet["images"]["web"]["image_id"] = "sha256:" + "e" * 64
    elif alteration == "unsupported_profile":
        packet["support_matrix"][0]["identity_case"] = packet["scenario_bindings"]["cross_scope_denial"]
    else:
        packet["scenario_bindings"]["keyless_entry"]["check_id"] = "not-run"
    gates = {gate: {} for gate in candidate.RELEASE_GATES}
    with pytest.raises(candidate.CandidateError, match=error):
        candidate.check_packet(root, identity, packet, gates)


def test_structurally_complete_packet_never_authorizes_release(checkout, monkeypatch):
    root, source = checkout
    identity = candidate.candidate_identity(root, source)
    gates = {gate: {} for gate in candidate.RELEASE_GATES}
    monkeypatch.setattr(candidate, "program_checkpoint", lambda *_args: ([], gates, 0))
    packet = json.loads(json.dumps(make_packet(identity)))
    report = candidate.inspect_candidate(root, packet=packet)
    assert report["status"] == "REVIEW_PACKET_COMPLETE", report["integrated_evidence"]
    assert report["release_authorized"] is report["published"] is report["deployed"] is False
    assert report["external_evidence_authenticity_verified"] is False
    packet["unresolved_reservations"] = 1
    blocked = candidate.inspect_candidate(root, packet=packet)
    assert blocked["status"] == "BLOCKED"
    assert blocked["blockers"] == ["UNRESOLVED_RESERVATIONS_REMAIN"]
