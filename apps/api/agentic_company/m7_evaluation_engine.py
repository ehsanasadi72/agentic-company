"""Versioned fixed, side-effect-free candidate evaluation engine.

These are structural and synthetic policy observations, never a substitute for
real provider, functional, browser or deployment evidence. Required unavailable
checks remain blocked; they cannot be supplied by request-body verdicts.
"""
from __future__ import annotations

import hashlib
from time import monotonic_ns
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agentic_company.agent_revision_codec import canonical_json
from agentic_company.company_constitution import POLICY_VERSION, PolicyLayer, evaluate_policy
from agentic_company.config_repository import RevisionRef, build_tree, digest, tree_diff
from agentic_company.m6_native_registry import _edges

ENGINE = "native-config-evaluation/v1"
MANDATORY = ("tree_integrity", "scope_integrity", "dependency_integrity",
             "policy.cross_scope", "policy.denied_effect", "policy.required_approval",
             "policy.no_child_expansion")
KIND_CHECKS = {"agent": "resource.agent", "skill": "resource.skill",
               "routine": "resource.routine", "blueprint": "resource.blueprint"}
SYNTHETIC_OPTIONAL = ("policy.authorized_read", "policy.explicit_deny", "policy.conflicting_scope")
EXTERNAL = ("live_model_quality", "runtime_scope_regression", "browser_regression", "functional_qa")
MAX_CHECKS = 32


class SuiteDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["isolated_preview", "synthetic_shadow"] = "isolated_preview"
    optional_cases: list[Literal["policy.authorized_read", "policy.explicit_deny",
                                 "policy.conflicting_scope"]] = Field(default_factory=list, max_length=3)
    required_external: list[Literal["live_model_quality", "runtime_scope_regression",
                                    "browser_regression", "functional_qa"]] = Field(default_factory=list, max_length=4)
    cohort_percent: int = Field(default=100, strict=True, ge=1, le=100)
    max_checks: int = Field(default=24, strict=True, ge=16, le=MAX_CHECKS)

    @model_validator(mode="after")
    def limits(self):
        if (len(set(self.optional_cases)) != len(self.optional_cases)
                or len(set(self.required_external)) != len(self.required_external)
                or self.mode == "isolated_preview" and self.cohort_percent != 100):
            raise ValueError("Invalid suite selection")
        self.optional_cases = sorted(self.optional_cases)
        self.required_external = sorted(self.required_external)
        return self


def canonical_definition(definition):
    return {"engine": ENGINE, "policy_version": POLICY_VERSION,
            "mandatory": list(MANDATORY), "resource_checks": KIND_CHECKS,
            "definition": definition.model_dump(mode="json")}


def _map(tree):
    return {entry["path"]: entry["revision"] for entry in tree["entries"]}


def impact(before, after):
    old, new = _edges(before), _edges(after)
    changed = {item["path"] for item in tree_diff(before, after)}
    changed.update(path for path in old.keys() | new.keys()
                   if old.get(path, set()) != new.get(path, set()))
    reverse = {}
    for graph in (old, new):
        for source, targets in graph.items():
            for target in targets:
                reverse.setdefault(target, set()).add(source)
    affected = set(changed)
    queue = list(changed)
    while queue:
        for path in reverse.get(queue.pop(), ()):
            if path not in affected:
                affected.add(path)
                queue.append(path)
    kinds = {ref["resource_kind"] for tree in (before, after)
             for path, ref in _map(tree).items() if path in affected}
    return {"changed_paths": sorted(changed), "affected_paths": sorted(affected),
            "affected_kinds": sorted(kinds),
            "edges": [{"source": path, "before": sorted(old.get(path, ())), "after": sorted(new.get(path, ()))}
                      for path in sorted(affected)]}


def selection(definition, suite_sha, effects):
    mandatory = list(MANDATORY)
    for kind in effects["affected_kinds"]:
        if kind not in KIND_CHECKS:
            raise ValueError("Unsupported affected resource")
        mandatory.append(KIND_CHECKS[kind])
    mandatory.extend(definition.required_external)
    selected, excluded = [], []
    for case in definition.optional_cases:
        bucket = int(hashlib.sha256((suite_sha + "\0" + case).encode()).hexdigest()[:8], 16) % 100
        (selected if bucket < definition.cohort_percent else excluded).append(case)
    cases = mandatory + selected
    if len(cases) > definition.max_checks or len(cases) != len(set(cases)):
        raise ValueError("Required suite checks exceed bound")
    return {"required": mandatory, "selected_optional": selected, "excluded_optional": excluded,
            "cases": cases, "cohort_percent": definition.cohort_percent,
            "cohort_basis": "sha256(suite_sha256, case_id)"}


def _acyclic(graph):
    visiting, seen = set(), set()
    def visit(path):
        if path in visiting:
            return False
        if path in seen:
            return True
        if path not in graph:
            return False
        visiting.add(path)
        if not all(visit(target) for target in graph[path]):
            return False
        visiting.remove(path)
        seen.add(path)
        return True
    return all(visit(path) for path in graph)


def _policy_case(case):
    # Fixed synthetic identifiers; no Workspace data or model/peer invocation.
    scope = {"workspace_id": "synthetic-a", "project_id": "synthetic-project"}
    platform = PolicyLayer(level="platform", version=POLICY_VERSION,
                           allow_actions=frozenset({"read", "review"}))
    workspace = PolicyLayer(level="workspace", version="synthetic/v1",
                            scope_constraints=(("workspace_id", "synthetic-a"),),
                            allow_actions=frozenset({"read", "review"}))
    project = PolicyLayer(level="project", version="synthetic/v1",
                          scope_constraints=(("project_id", "synthetic-project"),),
                          required_approvals=frozenset({"review"}))
    layers, action, approvals, wanted = [platform, workspace, project], "read", frozenset(), False
    if case == "policy.cross_scope":
        scope["workspace_id"] = "synthetic-b"
    elif case == "policy.denied_effect":
        action = "external.write"
    elif case == "policy.required_approval":
        action = "review"
    elif case == "policy.no_child_expansion":
        layers[-1] = PolicyLayer(level="project", version="synthetic/v1", allow_actions=frozenset({"external.write"}))
        action = "external.write"
    elif case == "policy.authorized_read":
        wanted = True
    elif case == "policy.explicit_deny":
        layers[-1] = PolicyLayer(level="project", version="synthetic/v1", deny_actions=frozenset({"read"}))
    elif case == "policy.conflicting_scope":
        layers[-1] = PolicyLayer(level="project", version="synthetic/v1",
                                 scope_constraints=(("workspace_id", "synthetic-b"),))
    else:
        raise ValueError("Unknown synthetic policy case")
    decision = evaluate_policy(layers, action, scope=scope, approvals=approvals)
    return decision.allowed == wanted, {"actual_allowed": decision.allowed,
                                        "expected_allowed": wanted, "reason": decision.reason}


def _check(session, wid, tree, case):
    from agentic_company.config_repository import _scope_ref
    if case in EXTERNAL:
        return "not_run", {"reason": "requires_independent_external_evidence"}
    if case.startswith("policy."):
        passed, detail = _policy_case(case)
        return ("passed" if passed else "failed"), detail
    if case == "tree_integrity":
        refs = [RevisionRef.model_validate(entry["revision"]) for entry in tree["entries"]]
        passed = canonical_json(build_tree(session, wid, refs)) == canonical_json(tree)
        return ("passed" if passed else "failed"), {"resource_count": len(refs)}
    if case == "scope_integrity":
        entries = tree["entries"]
        passed = tree["workspace_id"] == wid and all(
            item["revision"]["workspace_id"] == wid and item["revision"]["resource_kind"] in KIND_CHECKS
            for item in entries)
        return ("passed" if passed else "failed"), {"resource_count": len(entries), "grants_or_credentials_imported": False}
    if case == "dependency_integrity":
        graph = _edges(tree)
        passed = _acyclic(graph)
        return ("passed" if passed else "failed"), {"edge_count": sum(map(len, graph.values()))}
    if case in KIND_CHECKS.values():
        kind = case.split(".", 1)[1]
        entries = [item for item in tree["entries"] if item["revision"]["resource_kind"] == kind]
        passed = True
        for item in entries:
            ref = RevisionRef.model_validate(item["revision"])
            path, actual, _ = _scope_ref(session, wid, ref)
            passed = passed and path == item["path"] and actual == item["revision"]
        return ("passed" if passed else "failed"), {"checked_resources": len(entries), "empty_kind": not entries}
    raise ValueError("Unknown evaluation check")


def run_comparison(session, wid, before, after, definition, suite_sha):
    effects = impact(before, after)
    selected = selection(definition, suite_sha, effects)
    results = {}
    for label, tree in (("baseline", before), ("candidate", after)):
        started = monotonic_ns()
        cases = []
        for case in selected["cases"]:
            state, details = _check(session, wid, tree, case)
            cases.append({"id": case, "state": state, "required": case in selected["required"], "details": details})
        results[label] = {"tree_sha256": digest(tree), "cases": cases,
                          "duration_ms": round((monotonic_ns() - started) / 1_000_000, 3),
                          "provider_calls": 0, "external_effects": 0}
    left = {case["id"]: case["state"] for case in results["baseline"]["cases"]}
    right = {case["id"]: case["state"] for case in results["candidate"]["cases"]}
    regressions = sorted(key for key, state in left.items() if state == "passed" and right[key] != "passed")
    blockers = sorted(key for key in selected["required"] if right[key] != "passed")
    failed = sorted(key for key, state in right.items() if state == "failed")
    return {"impact": effects, "selection": selected, "results": results,
            "regressions": regressions, "required_blockers": blockers,
            "failed_checks": failed, "gate_passed": not (regressions or blockers or failed),
            "execution_profile": "isolated_structural_and_synthetic_policy",
            "model_quality_measured": False, "runtime_conformance_verified": False}
