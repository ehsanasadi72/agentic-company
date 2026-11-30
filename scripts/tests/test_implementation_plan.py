"""Plan contract and CLI tests using only disposable synthetic repository files."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "implementation_plan.py"
SPEC = importlib.util.spec_from_file_location("implementation_plan", SCRIPT)
plan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plan)
SHA = "a" * 40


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
    value = {"gate": gate, "status": "PASS", "executed": 1, "failed": 0, "skipped": 0,
             "commit": SHA, "command": "synthetic check", "artifact": "private-report.json"}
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
        self.assert_error("PASS requires executed > 0")
        state["evidence"][0] = passed(executed=10, failed=1)
        self.assert_error("PASS requires executed > 0")
        state["evidence"][0] = {"gate": "api-unit", "status": "PASS"}
        self.assert_error("PASS requires executed > 0")
        state["evidence"][0] = "Expected screenshot is not executed evidence"
        self.assert_error("must be an object")

    def test_latest_gate_evidence_controls_completion_and_commit_must_match(self):
        state = completed()
        self.progress["tasks"]["FND-01"] = state
        state["evidence"].insert(0, {"gate": "api-unit", "status": "FAIL"})
        self.assertEqual(self.errors(), [])
        state["evidence"].append({"gate": "api-unit", "status": "NOT_RUN"})
        self.assert_error("latest PASS evidence for gate api-unit")
        state["evidence"][-1] = passed(commit="b" * 40)
        self.assert_error("evidence commit differs")
        state["evidence"][-1] = passed()
        del state["evidence"][-1]["commit"]
        self.assert_error("done requires evidence.commit")

    def test_done_requires_completed_predecessors_and_traceable_evidence(self):
        self.backlog["tasks"].append(card("FND-02", depends_on=["FND-01"]))
        self.progress["tasks"]["FND-02"] = completed()
        self.assert_error("done requires dependency FND-01 to be done")
        self.progress["tasks"]["FND-01"] = completed()
        self.assertEqual(self.errors(), [])
        row = self.progress["tasks"]["FND-02"]["evidence"][0]
        del row["command"]
        del row["artifact"]
        self.assert_error("PASS requires a command or artifact reference")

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


if __name__ == "__main__":
    unittest.main()
