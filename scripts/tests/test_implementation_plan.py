"""Plan contract and CLI tests using only disposable synthetic repository files."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import importlib.util
import io
from itertools import count
import json
from pathlib import Path
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "implementation_plan.py"
SPEC = importlib.util.spec_from_file_location("implementation_plan", SCRIPT)
plan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plan)
SHA = "a" * 40
TREE = "b" * 40
IDS = count(1)


def card(task_id="FND-01", **changes):
    value = {
        "id": task_id, "title": "Synthetic task " + task_id,
        "phase": "P0", "priority": "P0", "size": "S", "executor": "economy",
        "objective": "Verify a bounded synthetic behavior.", "depends_on": [],
        "contracts": ["C1", "C9"], "read_paths": ["README.md"],
        "write_paths": ["apps/api/existing.py"],
        "new_paths": ["apps/api/proposed_" + task_id.lower().replace("-", "_") + ".py"],
        "lock_keys": ["source-contract"], "steps": ["Inspect the current contract."],
        "acceptance": ["The intended fixture executes."],
        "failure_cases": ["Missing scope is rejected."], "gates": ["api-unit", "docs"],
        "not_in_scope": ["Production deployment."],
        "evidence": ["Exact command and executed-case count."],
        "review_focus": ["Server-side authority."],
    }
    value.update(changes)
    return value


def progress_entry(status="not_started", **changes):
    value = {"status": status, "branch": None, "pr": None, "commit": None,
             "local_reason": None, "evidence": [], "notes": ""}
    value.update(changes)
    return value


def passed(gate="api-unit", **changes):
    status = changes.get("status", "PASS")
    executed = status not in {"NOT_RUN", "BLOCKED", "SKIPPED"}
    value = {"schema_version": 1, "id": f"synthetic-{gate}-{next(IDS)}", "gate": gate,
             "status": status, "evidence_class": "unit_fixture", "executed": int(executed),
             "failed": int(status == "FAIL"), "skipped": int(status == "SKIPPED"),
             "not_run": int(status in {"NOT_RUN", "BLOCKED"}),
             "commit": SHA, "source_tree": TREE, "tested_commit": SHA, "tested_tree": TREE,
             "source_binding": {"kind": "exact_commit", "reference": "docs/plan/VALIDATION.md"},
             "environment": {"kind": "local", "source_mode": "checkout",
                             "fixture_id": "synthetic-plan", "roles": ["not_applicable"]},
             "selected_checks": ["fixture.check"],
             "checks": [{"id": "fixture.check", "status": status, "executed": executed,
                         "source_paths": ["apps/api/existing.py"]}],
             "command": "synthetic check", "artifact": "docs/fixtures/synthetic-report.json"}
    value.update(changes)
    return value


def completed(**changes):
    return progress_entry("done", commit=SHA, local_reason="Local-only reviewed fixture",
                          evidence=[passed(), passed("docs")], **changes)


class ImplementationPlanTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for path in ("README.md", "AGENTS.md", "docs/ARCHITECTURE.md",
                     "docs/plan/HANDOFF.md", "docs/plan/CONTRACTS.md", "apps/api/existing.py"):
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("Synthetic fixture.\n", encoding="utf-8")
        self.backlog = {"schema_version": 1, "baseline": {"source_sha": SHA},
                        "phases": [{"id": f"P{i}", "title": f"Phase {i}"} for i in range(7)],
                        "gate_catalog": {"api-unit": {"title": "Unit contracts"},
                                         "docs": {"title": "Document review"}},
                        "tasks": [card()]}
        self.progress = {"schema_version": 1, "tasks": {"FND-01": progress_entry()}}

    def errors(self, source_index=None):
        return plan.validate(self.backlog, self.progress, self.root, source_index)

    def assert_error(self, expected):
        self.assertTrue(any(expected in error for error in self.errors()), self.errors())

    def save(self):
        directory = self.root / "docs/plan"
        (directory / "backlog.json").write_text(json.dumps(self.backlog), encoding="utf-8")
        (directory / "progress.json").write_text(json.dumps(self.progress), encoding="utf-8")

    def invoke(self, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = plan.main(list(arguments), root=self.root)
        return code, output.getvalue(), errors.getvalue()

    def test_valid_card_and_unrecorded_tasks_are_not_done(self):
        self.assertEqual(self.errors(), [])
        self.progress["tasks"] = {}
        self.assertEqual(plan.task_state(self.progress, "FND-01"), "not_started")
        self.save()
        code, output, errors = self.invoke("status")
        self.assertEqual((code, errors), (0, ""))
        self.assertIn("not_started: 1", output)
        self.assertIn("Unrecorded tasks counted as not_started: 1", output)

    def test_missing_dependency_and_cycles_are_diagnosed(self):
        self.backlog["tasks"][0]["depends_on"] = ["FND-99"]
        self.assert_error("missing dependency")
        self.backlog["tasks"] = [card("FND-01", depends_on=["FND-02"]),
                                 card("FND-02", depends_on=["FND-01"])]
        self.assert_error("dependency cycle")

    def test_duplicate_ids_and_invalid_enums_contracts_gates_are_rejected(self):
        self.backlog["tasks"].append(deepcopy(self.backlog["tasks"][0]))
        self.assert_error("duplicate task ID")
        self.backlog["tasks"] = [card(priority="P9", size="L", executor="automatic",
                                      contracts=["C10"], gates=["nonexistent"], phase="P9")]
        for message in ("invalid priority", "invalid size", "invalid executor", "unknown contract",
                        "unknown gate", "declared phase"):
            self.assert_error(message)

    def test_required_arrays_and_locks_reject_malformed_values_without_crashing(self):
        task = self.backlog["tasks"][0]
        del task["objective"]
        task.update(new_paths=None, depends_on=[[]], gates=[{}], lock_keys=[" spaced", "line\nbreak"])
        self.assert_error("missing required field objective")
        self.assert_error("invalid exclusive lock key")
        self.assert_error("new_paths must be an array")

    def test_source_index_supplements_real_files_but_does_not_hide_bad_paths(self):
        task = self.backlog["tasks"][0]
        task["read_paths"].append("apps/api/baseline_only.py")
        self.assert_error("existing read_paths path not found")
        index = {"apps/api/baseline_only.py"}
        self.assertEqual(self.errors(index), [])
        self.assertEqual(self.errors(index | {"apps/api/another.py"}), [])
        task["write_paths"].append("apps/api/typo.py")
        self.assertTrue(any("typo.py" in value for value in self.errors(index)))

    def test_proposed_new_and_existing_paths_are_distinct_and_safe(self):
        task = self.backlog["tasks"][0]
        task["new_paths"] = ["apps/api/existing.py"]
        self.assert_error("proposed new path already exists")
        self.assert_error("both existing and proposed")
        self.assertTrue(any("already in baseline" in value for value in
                            self.errors({"apps/api/existing.py"})))
        task["new_paths"] = ["../outside.py", "/tmp/outside.py", "apps/api/<next>.py"]
        self.assertEqual(sum("unsafe or nonliteral" in error for error in self.errors()), 3)

    def test_created_proposed_file_is_valid_after_task_has_started(self):
        target = self.root / self.backlog["tasks"][0]["new_paths"][0]
        target.write_text("# Implemented fixture\n", encoding="utf-8")
        self.assert_error("proposed new path already exists")
        self.progress["tasks"]["FND-01"]["status"] = "in_progress"
        self.assertEqual(self.errors(), [])
        self.progress["tasks"]["FND-01"]["status"] = "not_started"
        self.assertEqual(self.errors({"README.md", "apps/api/existing.py"}), [])

    def test_done_needs_commit_pr_or_local_reason_and_every_gate(self):
        self.progress["tasks"]["FND-01"] = progress_entry("done", evidence=[passed()])
        self.assert_error("done requires a full commit SHA")
        self.assert_error("PR or a documented local_reason")
        self.assert_error("latest PASS evidence for gate docs")
        self.progress["tasks"]["FND-01"] = completed()
        self.assertEqual(self.errors(), [])

    def test_all_skipped_or_unexecuted_pass_does_not_complete(self):
        state = completed()
        self.progress["tasks"]["FND-01"] = state
        state["evidence"][0] = passed(executed=0, skipped=10)
        self.assert_error("executed")
        state["evidence"][0] = passed(executed=10, failed=1)
        self.assert_error("failed")
        state["evidence"][0] = {"gate": "api-unit", "status": "PASS"}
        self.assert_error("missing required field executed")
        state["evidence"][0] = "Expected screenshot is not executed evidence"
        self.assert_error("must be an object")

    def test_latest_gate_evidence_controls_completion_and_commit_must_match(self):
        state = completed()
        self.progress["tasks"]["FND-01"] = state
        state["evidence"].insert(0, passed(status="FAIL"))
        self.assertEqual(self.errors(), [])
        state["evidence"].append(passed(status="NOT_RUN"))
        self.assert_error("latest PASS evidence for gate api-unit")
        state["evidence"][-1] = passed(commit="b" * 40)
        self.assert_error("evidence commit differs")
        state["evidence"][-1] = passed()
        del state["evidence"][-1]["commit"]
        self.assert_error("missing required field commit")

    def test_done_requires_completed_predecessors_and_traceable_evidence(self):
        self.backlog["tasks"].append(card("FND-02", depends_on=["FND-01"]))
        self.progress["tasks"]["FND-02"] = completed()
        self.assert_error("done requires dependency FND-01 to be done")
        self.progress["tasks"]["FND-01"] = completed()
        self.assertEqual(self.errors(), [])
        row = self.progress["tasks"]["FND-02"]["evidence"][0]
        del row["command"]
        del row["artifact"]
        self.assert_error("requires a command or artifact reference")

    def test_unknown_progress_task_and_status_are_rejected(self):
        self.progress["tasks"]["ALIEN-01"] = progress_entry()
        self.assert_error("progress references unknown task")
        self.progress["tasks"]["FND-01"]["status"] = "finished"
        self.assert_error("invalid progress status")

    def test_ready_selection_honors_dependencies_and_both_active_and_batch_locks(self):
        self.backlog["tasks"] = [
            card("FND-01"),
            card("API-01", depends_on=["FND-01"], lock_keys=["shared"]),
            card("API-02", depends_on=["FND-01"], lock_keys=["shared"]),
            card("OPS-01", lock_keys=["held"]),
            card("OPS-02", lock_keys=["held"]),
            card("UX-01", depends_on=["API-01"], lock_keys=["independent"]),
            card("UX-02", lock_keys=["independent"]),
        ]
        self.progress["tasks"]["FND-01"] = completed()
        self.progress["tasks"]["OPS-01"] = progress_entry("in_review")
        original = deepcopy(self.progress)
        self.assertEqual(self.errors(), [])
        ready = plan.ready_tasks(self.backlog, self.progress, 10)
        self.assertEqual([task["id"] for task in ready], ["API-01", "UX-02"])
        self.assertEqual(self.progress, original)
        self.progress["tasks"]["OPS-01"]["status"] = "blocked"
        self.assertNotIn("OPS-02", [task["id"] for task in plan.ready_tasks(self.backlog, self.progress, 10)])
        self.assertEqual(len(plan.ready_tasks(self.backlog, self.progress, 1)), 1)

    def test_render_is_deterministic_complete_and_does_not_edit_json(self):
        self.backlog["tasks"][0]["source_evidence"] = ["existing.py:scope_check"]
        self.save()
        originals = {name: (self.root / "docs/plan" / name).read_bytes()
                     for name in ("backlog.json", "progress.json")}
        first = plan.rendered_files(self.backlog, self.progress)
        self.assertEqual(first, plan.rendered_files(deepcopy(self.backlog), deepcopy(self.progress)))
        self.assertEqual(len(first), 8)
        phase = first["tasks-P0.md"]
        for field in (*plan.ARRAY_FIELDS, "source_evidence"):
            self.assertIn(plan.HEADINGS[field], phase)
        self.assertIn("`README.md`", phase)
        self.assertNotIn("](../../", phase)
        self.assertIn("(proposed)", phase)
        self.assertIn("existing.py:scope_check", phase)
        for _ in range(2):
            code, output, errors = self.invoke("render")
            self.assertEqual((code, errors), (0, ""))
            self.assertIn("Rendered 8", output)
            for name, content in first.items():
                self.assertEqual((self.root / "docs/plan" / name).read_text(), content)
        for name, content in originals.items():
            self.assertEqual((self.root / "docs/plan" / name).read_bytes(), content)

    def test_show_limits_prompt_to_selected_card_and_supports_json(self):
        self.backlog["tasks"].append(card("OTHER-01", title="Do not include unrelated work"))
        self.save()
        code, output, errors = self.invoke("show", "FND-01", "--format", "prompt")
        self.assertEqual((code, errors), (0, ""))
        self.assertIn("AGENTS.md", output)
        self.assertIn("docs/plan/HANDOFF.md", output)
        self.assertIn("C1, C9", output)
        self.assertIn("Native-first invariants", output)
        self.assertNotIn("Do not include unrelated work", output)
        code, output, errors = self.invoke("show", "FND-01", "--format", "json")
        self.assertEqual(json.loads(output), self.backlog["tasks"][0])
        self.assertEqual(self.invoke("show", "MISSING-01")[0], 2)

    def test_source_index_option_works_before_or_after_validate(self):
        self.backlog["tasks"][0]["read_paths"].append("baseline/unhydrated.py")
        self.save()
        (self.root / "paths.json").write_text(json.dumps(["baseline/unhydrated.py"]))
        self.assertEqual(self.invoke("validate")[0], 2)
        self.assertEqual(self.invoke("--source-index", "paths.json", "validate")[0], 0)
        self.assertEqual(self.invoke("validate", "--source-index", "paths.json")[0], 0)

    def test_duplicate_json_object_keys_fail_instead_of_overwriting_progress(self):
        self.save()
        (self.root / "docs/plan/progress.json").write_text(
            '{"schema_version": 1, "tasks": {}, "tasks": {}}', encoding="utf-8")
        code, output, errors = self.invoke("validate")
        self.assertEqual(code, 2)
        self.assertIn("Duplicate JSON key", errors)
        self.assertEqual(output, "")


class EvidenceContractTests(unittest.TestCase):
    """Synthetic receipts test enforcement, never claim project acceptance."""

    def errors(self, rows, *, done=False, gates=None):
        errors = []
        selected_gates = gates or list({row.get("gate", "api-unit") for row in rows if isinstance(row, dict)})
        state = progress_entry("done" if done else "in_review", commit=SHA, evidence=rows)
        plan.validate_evidence("FND-01", card(gates=selected_gates), state,
                               {gate: {} for gate in selected_gates}, errors)
        return errors

    def partial(self):
        row = passed()
        row.update(tested_commit=None, tested_tree=None)
        row["environment"]["source_mode"] = "partial_mirror"
        row["source_binding"] = {"kind": "applicable_source", "reference": "docs/plan/BASELINE_DELTA.md",
            "paths": [{"path": "apps/api/existing.py", "source_sha256": "c" * 64, "tested_sha256": "c" * 64}]}
        return row

    def browser(self):
        row = passed("browser", evidence_class="browser_fixture")
        row["environment"]["roles"] = ["editor"]
        row["browser"] = {"route": "/workspaces/synthetic/tasks", "entry_route": "/workspaces/synthetic",
            "fixture_id": row["environment"]["fixture_id"], "role": "editor", "theme": "dark", "mode": "intercepted",
            "viewport": {"width": 1280, "height": 900, "device_scale_factor": 1}}
        row["artifacts"] = [{"id": "synthetic-screenshot", "kind": "screenshot",
            "reference": "artifacts/synthetic/work-dark.png", "sha256": "c" * 64,
            **{key: row[key] for key in ("commit", "source_tree", "tested_commit", "tested_tree")},
            "source_binding_sha256": plan.source_binding_hash(row["source_binding"]),
            "check_ids": ["fixture.check"], "browser": deepcopy(row["browser"])}]
        return row

    def service(self, gate="postgres"):
        row = passed(gate, evidence_class="real_service")
        row["environment"].update(kind="disposable", roles=["api", "model"])
        row["service"] = {"kind": "postgres", "transport": "real_service", "instance_id": "synthetic-disposable-db",
            "configuration_sha256": "c" * 64, "role_context": "restricted_database_roles", "schema_revision": "synthetic_tip"}
        return row

    def test_published_schema_and_example_receipts_match_runtime_contract(self):
        root = SCRIPT.parents[1]
        self.assertEqual(plan.read_json(root / "docs/plan/evidence-schema.json"), plan.evidence_schema())
        valid = plan.read_json(root / "docs/fixtures/plan-evidence-valid-v1.json")
        invalid = plan.read_json(root / "docs/fixtures/plan-evidence-invalid-v1.json")
        self.assertEqual(self.errors([valid], done=True), [])
        self.assertTrue(self.errors([invalid], done=True))
        structural = []
        plan._shape(invalid, plan.evidence_schema(), "synthetic", structural)
        self.assertTrue(structural, "The published schema also rejects a PASS containing a skipped check")

    def test_unit_or_source_evidence_cannot_be_promoted_to_other_gate_classes(self):
        for gate in ("postgres", "docker", "browser", "live-model"):
            with self.subTest(gate=gate):
                self.assertTrue(self.errors([passed(gate)], done=True))
        source = passed("plan", evidence_class="source")
        self.assertEqual(self.errors([source]), [])
        self.assertTrue(self.errors([source], done=True), "Source inspection does not execute the plan gate")

    def test_exact_commit_and_pr_merge_tree_identity_are_not_interchangeable(self):
        row = passed(tested_commit="d" * 40)
        self.assertTrue(any("exact_commit" in error for error in self.errors([row])))
        row["source_binding"]["kind"] = "same_tree"
        self.assertEqual(self.errors([row], done=True), [])
        row["tested_tree"] = "e" * 40
        self.assertTrue(any("identical tree" in error for error in self.errors([row])))

    def test_partial_mirror_uses_verified_files_without_a_fictional_checkout(self):
        row = self.partial()
        self.assertEqual(self.errors([row], done=True), [])
        row["tested_commit"], row["tested_tree"] = SHA, TREE
        self.assertTrue(any("must not claim" in error for error in self.errors([row])))
        row = self.partial()
        row["source_binding"]["paths"][0]["tested_sha256"] = "d" * 64
        self.assertTrue(any("hash mismatch" in error for error in self.errors([row])))
        row = self.partial()
        row["checks"][0]["source_paths"] = ["apps/api/uncovered.py"]
        self.assertTrue(any("not covered" in error for error in self.errors([row])))

    def test_applicable_source_can_bind_explicit_changes_between_real_checkouts(self):
        row = self.partial()
        row["environment"]["source_mode"] = "checkout"
        row.update(tested_commit="d" * 40, tested_tree="e" * 40)
        self.assertEqual(self.errors([row], done=True), [])
        row["tested_commit"] = None
        self.assertTrue(any("checkout requires" in error for error in self.errors([row])))

    def test_missing_selected_case_and_duplicate_case_status_are_rejected(self):
        row = passed()
        row["selected_checks"].append("fixture.missing")
        self.assertTrue(any("exactly match" in error for error in self.errors([row])))
        row = passed()
        other = deepcopy(row["checks"][0])
        other.update(status="SKIPPED", executed=False)
        row["checks"].append(other)
        row.update(status="PARTIAL", skipped=1)
        self.assertTrue(any("contradictory check IDs" in error for error in self.errors([row])))

    def test_actual_case_outcomes_control_counts_and_overall_status(self):
        for field in ("executed", "failed", "skipped", "not_run"):
            row = passed()
            row[field] += 1
            self.assertTrue(self.errors([row]), field)
        row = passed()
        row["checks"][0]["executed"] = False
        self.assertTrue(self.errors([row]))
        row = passed(status="SKIPPED")
        self.assertEqual(self.errors([row]), [])
        self.assertTrue(self.errors([row], done=True))
        row["status"] = "PASS"
        self.assertTrue(self.errors([row]))

    def test_mixed_partial_and_blocked_receipts_remain_truthful_but_not_done(self):
        row = passed()
        row["selected_checks"].append("fixture.unavailable")
        row["checks"].append({"id": "fixture.unavailable", "status": "BLOCKED", "executed": False,
                              "source_paths": ["apps/api/existing.py"]})
        row.update(status="PARTIAL", not_run=1)
        self.assertEqual(self.errors([row]), [])
        self.assertTrue(self.errors([row], done=True))
        row["checks"][1]["executed"] = True
        row["executed"] = 2
        self.assertTrue(any("unrun check" in error for error in self.errors([row])))

    def test_duplicate_receipt_ids_cannot_hide_a_contradictory_observation(self):
        first = passed()
        second = passed(status="FAIL", id=first["id"])
        self.assertTrue(any("contradictory evidence ID" in error for error in self.errors([first, second])))

    def test_browser_evidence_binds_the_exact_screenshot_and_context(self):
        self.assertEqual(self.errors([self.browser()], done=True), [])
        for field, value in (("commit", "d" * 40), ("tested_commit", "d" * 40),
                             ("source_binding_sha256", "d" * 64)):
            row = self.browser()
            row["artifacts"][0][field] = value
            self.assertTrue(self.errors([row]), field)
        for field, value in (("theme", "light"), ("route", "/workspaces/other/tasks"),
                             ("fixture_id", "another-fixture"), ("role", "admin"),
                             ("viewport", {"width": 390, "height": 844, "device_scale_factor": 1})):
            row = self.browser()
            row["artifacts"][0]["browser"][field] = value
            self.assertTrue(any("screenshot browser context" in error for error in self.errors([row])), field)

    def test_browser_requires_artifact_coverage_and_matching_environment(self):
        row = self.browser()
        row["artifacts"][0]["kind"] = "report"
        self.assertTrue(any("bound screenshots" in error for error in self.errors([row])))
        row = self.browser()
        row["environment"]["roles"] = ["viewer"]
        self.assertTrue(any("fixture/role differs" in error for error in self.errors([row])))
        row = self.browser()
        row["artifacts"][0]["check_ids"] = ["not-selected"]
        self.assertTrue(any("unselected check" in error for error in self.errors([row])))

    def test_shared_artifact_reference_cannot_claim_two_capture_identities(self):
        first, second = self.browser(), self.browser()
        second["browser"]["theme"] = "light"
        second["artifacts"][0]["browser"]["theme"] = "light"
        self.assertTrue(any("contradictory identity" in error for error in self.errors([first, second])))

    def test_unsafe_public_references_are_rejected_without_opening_them(self):
        for reference in ("/tmp/private.json", "../private.json", ".local/private.json", "file:///tmp/private.json",
                          "http://localhost/evidence", "https://example.com/evidence", "https://token@github.com/o/r/pull/1",
                          "https://github.com/o/r/actions/runs/1?token=secret", "https://github.com/o/r/blob/main/report.json",
                          "https://github.com/o/r/blob/" + SHA + "/.local/private.json"):
            row = passed(artifact=reference)
            self.assertTrue(any("unsafe public" in error for error in self.errors([row])), reference)
        for reference in ("docs/fixtures/report.json", "https://github.com/o/r/actions/runs/42/artifacts/99",
                          "https://github.com/o/r/blob/" + SHA + "/docs/report.json",
                          "https://github.com/o/r/commit/" + SHA):
            self.assertTrue(plan.safe_public_reference(reference), reference)
        for reference in ("https://github.com/o/r/commit/main", "https://github.com/o/r/commit/" + SHA + "?token=private"):
            self.assertFalse(plan.safe_public_reference(reference), reference)

    def test_real_service_gates_require_the_real_service_and_role_context(self):
        row = self.service()
        self.assertEqual(self.errors([row], done=True), [])
        for field, value in (("kind", "docker"), ("role_context", "local_operator"), ("transport", "mock")):
            row = self.service()
            row["service"][field] = value
            self.assertTrue(self.errors([row]), field)
        row = self.service()
        row["environment"]["roles"] = ["not_applicable"]
        self.assertTrue(any("actual role contexts" in error for error in self.errors([row])))
        row = self.service("docker")
        row["service"].update(kind="docker", role_context="local_operator")
        self.assertTrue(any("image digests" in error for error in self.errors([row])))
        row["service"]["image_digests"] = ["sha256:" + "c" * 64]
        self.assertEqual(self.errors([row], done=True), [])

    def test_live_model_cannot_be_replaced_by_fixture_or_connectivity_metadata(self):
        row = passed("live-model", evidence_class="live_model")
        self.assertTrue(self.errors([row]))
        row["environment"]["roles"] = ["local_operator"]
        row["model"] = {"kind": "native_inference", "transport": "live_provider", "provider_id": "synthetic-provider-id",
            "model_id": "synthetic-model-id", "configuration_sha256": "c" * 64,
            "run_ids": ["synthetic-run"], "receipt_sha256": "d" * 64}
        self.assertEqual(self.errors([row], done=True), [])
        row["model"]["transport"] = "fixture"
        self.assertTrue(self.errors([row]))

    def test_human_review_is_distinct_and_references_the_capture_actually_reviewed(self):
        capture = self.browser()
        review = passed("browser", evidence_class="human_review")
        review["environment"] = deepcopy(capture["environment"])
        review["browser"] = deepcopy(capture["browser"])
        review["review"] = {"reviewer_kind": "human", "reviewer_id": "synthetic-reviewer",
            "method": "visual", "reviewed_evidence_ids": [capture["id"]]}
        self.assertEqual(self.errors([capture, review], done=True), [])
        self.assertTrue(self.errors([review], done=True))
        review["review"]["reviewer_kind"] = "agent"
        self.assertTrue(self.errors([capture, review]))
        review["review"]["reviewer_kind"] = "human"
        review["browser"]["theme"] = "light"
        self.assertTrue(any("does not match" in error for error in self.errors([capture, review])))

    def test_a_failed_independent_review_cannot_be_hidden_by_passing_fixture_checks(self):
        unit = passed("docs")
        source = passed("docs", status="FAIL", evidence_class="source")
        self.assertTrue(self.errors([source, unit], done=True))

    def test_malformed_nested_evidence_and_non_json_counts_fail_without_crashing(self):
        for key, value in (("checks", [None]), ("source_binding", []), ("environment", None),
                           ("executed", True), ("selected_checks", [{}]), ("artifacts", [{"id": []}])):
            row = passed()
            row[key] = value
            self.assertTrue(self.errors([row]), key)
        browser = self.browser()
        browser["browser"]["viewport"]["device_scale_factor"] = 10 ** 1000
        self.assertTrue(self.errors([browser]))
        with tempfile.TemporaryDirectory() as name:
            target = Path(name) / "invalid.json"
            target.write_text('{"count": NaN}')
            with self.assertRaisesRegex(ValueError, "Non-JSON numeric"):
                plan.read_json(target)


if __name__ == "__main__":
    unittest.main()
