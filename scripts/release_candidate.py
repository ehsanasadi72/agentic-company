#!/usr/bin/env python3
"""Assemble a read-only release candidate checkpoint; never build, test or promote.

The source checkout and an optional later, metadata-only ledger commit are
separate identities. The latter prevents an evidence record from having to
contain the SHA of the very commit that records it. Evidence is not rewritten,
and a structurally complete packet is not an authenticated acceptance decision.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tomllib

from implementation_plan import safe_public_reference, validate, validate_evidence
from program_plan import assemble

ROOT = Path(__file__).resolve().parents[1]
SHA1 = re.compile(r"[0-9a-f]{40}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
MAX_JSON = 16 * 1024 * 1024
LEDGER_PATHS = frozenset({
    "docs/plan/progress.json", "docs/plan/program-progress.json", "docs/plan/TASKS.md",
})
INPUTS = (
    "apps/api/pyproject.toml", "apps/web/package.json",
    "apps/web/package-lock.json", "requirements-docs.txt",
)
RELEASE_GATES = (
    "plan", "docs", "api-unit", "api-scope", "postgres", "docker",
    "web", "browser", "live-model",
)
# These are release scenario keys, not invented test selectors. Each one must
# link to an actual selected and executed case in a typed evidence record.
SCENARIOS = {
    "keyless_entry": ("browser", "browser_fixture", None),
    "native_mission_delivery": ("live-model", "live_model", None),
    "independent_output_rework": ("browser", "browser_fixture", None),
    "cross_scope_denial": ("api-scope", "real_service", None),
    "postgres_role_isolation": ("postgres", "real_service", "postgres"),
    "real_identity_lifecycle": ("api-scope", "real_service", "oidc"),
    "interruption_and_recovery": ("docker", "real_service", None),
    "supported_upgrade": ("docker", "real_service", None),
    "backup_restore": ("docker", "real_service", None),
    "protocol_authority": ("api-scope", "real_service", None),
    "reservation_reconciliation": ("postgres", "real_service", "postgres"),
    "english_publication": ("docs", "unit_fixture", None),
    "human_acceptance": ("browser", "human_review", None),
}


class CandidateError(ValueError):
    """A missing or inconsistent source or evidence boundary."""


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(
        ["git", "-C", str(root), *args], stderr=subprocess.DEVNULL, timeout=30
    )


def git_text(root, *args):
    return git(root, *args).decode("utf-8").strip()


def require(condition, message):
    if not condition:
        raise CandidateError(message)


def strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def invalid_constant(_value):
    raise CandidateError("Non-finite JSON value")


def json_bytes(raw):
    require(len(raw) <= MAX_JSON, "JSON input exceeds bound")
    return json.loads(raw, object_pairs_hook=strict_pairs, parse_constant=invalid_constant)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_commit(root, revision):
    require(isinstance(revision, str) and SHA1.fullmatch(revision),
            "Use a full lowercase Git commit SHA")
    actual = git_text(root, "rev-parse", "--verify", revision + "^{commit}")
    require(actual == revision, "Revision is not the selected commit")
    return actual


def source_bytes(root, commit, path):
    return git(root, "show", f"{commit}:{path}")


def ledger_path_allowed(path):
    return path in LEDGER_PATHS or (
        path.startswith("docs/acceptance/") and path.endswith(".md")
        and "/" not in path.removeprefix("docs/acceptance/")
    )


def check_ledger_ref(root, source, ledger):
    exact_commit(root, ledger)
    try:
        git(root, "merge-base", "--is-ancestor", source, ledger)
    except subprocess.CalledProcessError:
        raise CandidateError("Ledger commit is not a descendant of the candidate") from None
    changed = git(root, "diff", "--no-renames", "--name-only", "-z", source, ledger)
    paths = [item.decode("utf-8") for item in changed.split(b"\0") if item]
    require(all(ledger_path_allowed(path) for path in paths),
            "Ledger commit changes candidate source or release documentation")
    return ledger


def migration_identity(source):
    values = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name) and target.id in {"revision", "down_revision"}:
                require(target.id not in values, "Repeated migration identity")
                values[target.id] = ast.literal_eval(node.value)
    require(set(values) == {"revision", "down_revision"}, "Missing migration identity")
    revision, parent = values["revision"], values["down_revision"]
    require(isinstance(revision, str) and revision, "Invalid migration revision")
    parents = () if parent is None else (parent,) if isinstance(parent, str) else parent
    require(isinstance(parents, (list, tuple)) and all(isinstance(p, str) and p for p in parents),
            "Invalid migration ancestry")
    return revision, tuple(parents)


def migration_heads(root, commit):
    prefix = "apps/api/migrations/versions/"
    paths = git(root, "ls-tree", "-r", "--name-only", "-z", commit, "--", prefix)
    nodes = {}
    for raw in paths.split(b"\0"):
        if not raw:
            continue
        path = raw.decode("utf-8")
        if not path.endswith(".py") or path.endswith("/__init__.py"):
            continue
        revision, parents = migration_identity(source_bytes(root, commit, path))
        require(revision not in nodes, "Duplicate migration revision")
        nodes[revision] = parents
    require(bool(nodes), "No tracked migrations")
    referenced = {parent for parents in nodes.values() for parent in parents}
    require(referenced <= nodes.keys(), "Missing migration ancestor")
    visiting, visited = set(), set()

    def visit(revision):
        require(revision not in visiting, "Migration ancestry cycle")
        if revision in visited:
            return
        visiting.add(revision)
        for parent in nodes[revision]:
            visit(parent)
        visiting.remove(revision)
        visited.add(revision)

    for revision in nodes:
        visit(revision)
    heads = sorted(nodes.keys() - referenced)
    require(len(heads) == 1, "Candidate requires exactly one migration head")
    return heads


def candidate_identity(root, commit):
    inputs = {path: source_bytes(root, commit, path) for path in INPUTS}
    api = tomllib.loads(inputs[INPUTS[0]].decode("utf-8"))
    web = json_bytes(inputs[INPUTS[1]])
    return {
        "commit": commit, "tree": git_text(root, "rev-parse", commit + "^{tree}"),
        "api_version": api["project"]["version"], "web_version": web["version"],
        "schema_heads": migration_heads(root, commit),
        "input_sha256": {path: sha256(value) for path, value in inputs.items()},
    }


def program_checkpoint(root, source, ledger):
    def read(commit, name):
        return json_bytes(source_bytes(root, commit, "docs/plan/" + name))

    core, program = read(source, "backlog.json"), read(source, "program.json")
    progress = read(ledger, "progress.json")
    additional = read(ledger, "program-progress.json")
    # Use the existing authoritative validation rules; do not introduce a second
    # completion ledger or turn a source inspection into executed evidence.
    errors = validate(core, progress, root)
    tasks, states = assemble(
        core, program, source_bytes(root, source, "docs/plan/ECOSYSTEM_EXTENSION.md").decode("utf-8"),
        progress, additional,
    )
    rows = []
    for milestone in program["milestones"]:
        items = []
        for card_id in milestone["tasks"]:
            state = states.get(card_id, {})
            status = state.get("status", "untracked")
            items.append({
                "id": card_id, "status": status,
                "unresolved_dependencies": [
                    dep for dep in tasks[card_id]["depends_on"]
                    if states.get(dep, {}).get("status") != "done"
                ],
            })
        rows.append({"id": milestone["id"], "title": milestone["title"],
                     "total": len(items), "accepted": sum(x["status"] == "done" for x in items),
                     "cards": items})
    return rows, core["gate_catalog"], len(errors)


def valid_digest(value, pattern):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def evidence_case(receipts, link):
    require(isinstance(link, dict) and set(link) == {"evidence_id", "check_id"},
            "Invalid release scenario binding")
    require(isinstance(link["evidence_id"], str) and isinstance(link["check_id"], str),
            "Invalid release scenario identity")
    record = receipts.get(link["evidence_id"])
    require(record is not None and record["status"] == "PASS", "Release evidence is missing or not passing")
    check = next((item for item in record["checks"] if item["id"] == link["check_id"]), None)
    require(check is not None and check["status"] == "PASS" and check["executed"] is True,
            "Release case did not execute successfully")
    return record


def check_packet(root, identity, packet, gates):
    required = {"schema_version", "candidate", "images", "evidence", "scenario_bindings",
                "unresolved_reservations", "limitations", "support_matrix"}
    require(isinstance(packet, dict) and set(packet) == required
            and type(packet["schema_version"]) is int and packet["schema_version"] == 1,
            "Unsupported release packet structure")
    require(packet["candidate"] == identity, "Release packet candidate identity differs")
    rows = packet["evidence"]
    require(isinstance(rows, list) and 1 <= len(rows) <= 512, "Invalid release receipt count")
    errors = []
    validate_evidence("RELEASE-CANDIDATE", {"gates": list(RELEASE_GATES)},
                      {"status": "done", "commit": identity["commit"], "evidence": rows},
                      gates, errors)
    require(not errors, "Release receipt contract is incomplete or invalid")
    receipts = {}
    for row in rows:
        require(row["commit"] == identity["commit"] and row["source_tree"] == identity["tree"]
                and row["tested_tree"] == identity["tree"]
                and row["source_binding"]["kind"] in {"exact_commit", "same_tree"}
                and row["environment"]["source_mode"] == "checkout",
                "Integrated receipt is not bound to the exact candidate checkout")
        tested = exact_commit(root, row["tested_commit"])
        require(git_text(root, "rev-parse", tested + "^{tree}") == identity["tree"],
                "Tested checkout tree differs")
        receipts[row["id"]] = row

    bindings = packet["scenario_bindings"]
    require(isinstance(bindings, dict) and set(bindings) == set(SCENARIOS),
            "Integrated release scenario inventory is incomplete")
    for name, (gate, kind, service) in SCENARIOS.items():
        record = evidence_case(receipts, bindings[name])
        require(record["gate"] == gate and record["evidence_class"] == kind,
                "Release scenario uses an incompatible evidence class")
        if service is not None:
            require(record.get("service", {}).get("kind") == service,
                    "Release scenario uses the wrong actual service")
        if record.get("service", {}).get("kind") == "postgres":
            require(record["service"].get("schema_revision") in identity["schema_heads"],
                    "PostgreSQL receipt schema differs from candidate")

    images = packet["images"]
    require(isinstance(images, dict) and set(images) == {"api", "web"}, "Missing candidate image identity")
    for image in images.values():
        require(isinstance(image, dict) and set(image) == {
            "image_id", "distribution_digest", "source_commit", "attestations"
        }, "Invalid image binding")
        require(valid_digest(image["image_id"], DIGEST)
                and (image["distribution_digest"] is None or valid_digest(image["distribution_digest"], DIGEST))
                and image["source_commit"] == identity["commit"], "Image source or digest mismatch")
        attestations = image["attestations"]
        require(isinstance(attestations, dict) and set(attestations) == {"provenance", "sbom", "scan"},
                "Missing supply-chain evidence")
        for item in attestations.values():
            require(isinstance(item, dict) and set(item) == {"evidence_id", "check_id", "artifact_id", "sha256"}
                    and valid_digest(item["sha256"], SHA256), "Invalid image evidence identity")
            record = evidence_case(receipts, {"evidence_id": item["evidence_id"], "check_id": item["check_id"]})
            require(any(a["id"] == item["artifact_id"] and a["sha256"] == item["sha256"]
                        and item["check_id"] in a["check_ids"] for a in record.get("artifacts", [])),
                    "Image attestation is not an identified evidence artifact")
    image_references = [
        {image["image_id"], image["distribution_digest"]} - {None}
        for image in images.values()
    ]
    require(image_references[0].isdisjoint(image_references[1]),
            "API and Web image identities overlap")

    observed_images = [
        set(row["service"].get("image_digests", []))
        for row in rows if row["status"] == "PASS" and row["evidence_class"] == "real_service"
        and row["service"]["kind"] in {"docker", "native_stack"}
    ]
    require(any(all(references & observed for references in image_references)
                for observed in observed_images),
            "No actual integrated service receipt identifies both candidate images")

    matrix = packet["support_matrix"]
    require(isinstance(matrix, list) and 1 <= len(matrix) <= 32, "Missing bounded supported combination matrix")
    profile_pattern = re.compile(r"[a-z0-9][a-z0-9._-]{0,79}\Z")
    profiles = set()
    for combination in matrix:
        require(isinstance(combination, dict) and set(combination) == {
            "host_profile", "provider_profile", "identity_profile",
            "host_case", "provider_case", "identity_case", "database_case"
        }, "Invalid supported combination")
        profile = tuple(combination[key] for key in ("host_profile", "provider_profile", "identity_profile"))
        require(all(isinstance(value, str) and profile_pattern.fullmatch(value) for value in profile)
                and profile not in profiles, "Invalid or duplicate supported combination identity")
        profiles.add(profile)
        host = evidence_case(receipts, combination["host_case"])
        provider = evidence_case(receipts, combination["provider_case"])
        identity_record = evidence_case(receipts, combination["identity_case"])
        database = evidence_case(receipts, combination["database_case"])
        require(host["gate"] == "docker" and host["evidence_class"] == "real_service"
                and host["service"]["kind"] in {"docker", "native_stack"}
                and all(references & set(host["service"].get("image_digests", []))
                        for references in image_references)
                and provider["gate"] == "live-model" and provider["evidence_class"] == "live_model"
                and identity_record["gate"] == "api-scope" and identity_record["evidence_class"] == "real_service"
                and identity_record["service"]["kind"] == "oidc"
                and database["gate"] == "postgres" and database["evidence_class"] == "real_service"
                and database["service"]["schema_revision"] in identity["schema_heads"],
                "Supported combination lacks matching actual environment evidence")

    unresolved = packet["unresolved_reservations"]
    require(type(unresolved) is int and unresolved >= 0, "Invalid unresolved reservation count")
    limitations = packet["limitations"]
    require(isinstance(limitations, list) and 1 <= len(limitations) <= 64
            and all(safe_public_reference(item) for item in limitations),
            "Missing safe known-limitation references")
    return {"receipt_count": len(receipts), "scenario_count": len(bindings),
            "image_ids": {key: value["image_id"] for key, value in images.items()},
            "unresolved_reservations": unresolved, "limitation_reference_count": len(limitations),
            "support_combination_count": len(matrix),
            "external_artifact_authenticity_verified": False}


def inspect_candidate(root, candidate=None, ledger_ref=None, packet=None):
    require(not git_text(root, "status", "--porcelain", "--untracked-files=normal"),
            "Candidate inspection requires a clean tracked checkout")
    head = git_text(root, "rev-parse", "--verify", "HEAD")
    source = exact_commit(root, candidate or head)
    require(head == source, "Check out the exact candidate before inspection")
    ledger = check_ledger_ref(root, source, ledger_ref or source)
    identity = candidate_identity(root, source)
    milestones, gates, catalog_error_count = program_checkpoint(root, source, ledger)
    total = sum(row["total"] for row in milestones)
    accepted = sum(row["accepted"] for row in milestones)
    blockers = []
    if catalog_error_count:
        blockers.append("CORE_CATALOG_VALIDATION_FAILED")
    if accepted != total:
        blockers.append("PROGRAM_CARDS_NOT_ACCEPTED")
    detail = None
    if packet is None:
        blockers.append("INTEGRATED_EVIDENCE_PACKET_MISSING")
    else:
        try:
            detail = check_packet(root, identity, packet, gates)
            if detail["unresolved_reservations"]:
                blockers.append("UNRESOLVED_RESERVATIONS_REMAIN")
        except CandidateError as error:
            blockers.append("INTEGRATED_EVIDENCE_PACKET_INVALID")
            detail = {"contract_error": str(error)}
        except (ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
            blockers.append("INTEGRATED_EVIDENCE_PACKET_INVALID")
    return {"schema_version": 1, "status": "BLOCKED" if blockers else "REVIEW_PACKET_COMPLETE",
            "candidate": identity, "ledger_commit": ledger,
            "milestones": milestones, "accepted": accepted, "total": total,
            "core_catalog_error_count": catalog_error_count, "blockers": blockers,
            "required_scenarios": list(SCENARIOS), "integrated_evidence": detail,
            "external_evidence_authenticity_verified": False,
            "release_authorized": False, "published": False, "deployed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", help="Exact checked-out source SHA; defaults to HEAD")
    parser.add_argument("--ledger-ref", help="Exact descendant evidence-only ledger SHA")
    parser.add_argument("--packet", type=Path, help="Private integrated evidence JSON")
    args = parser.parse_args()
    try:
        packet = None
        if args.packet is not None:
            with args.packet.open("rb") as stream:
                packet = json_bytes(stream.read(MAX_JSON + 1))
        report = inspect_candidate(ROOT, args.candidate, args.ledger_ref, packet)
    except (OSError, ValueError, KeyError, TypeError, SyntaxError, RecursionError, subprocess.SubprocessError):
        # Do not print raw data, Git error output or private paths.
        report = {"schema_version": 1, "status": "BLOCKED",
                  "blockers": ["SOURCE_OR_LEDGER_INSPECTION_FAILED"],
                  "release_authorized": False, "published": False, "deployed": False}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "REVIEW_PACKET_COMPLETE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
