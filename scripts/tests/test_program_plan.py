"""Focused tests for program coverage, dependency and honest progress reporting."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import program_plan


class ProgramPlanTests(unittest.TestCase):
    def setUp(self):
        plan = program_plan.ROOT / "docs" / "plan"
        self.core = program_plan.read_json(plan / "backlog.json")
        self.program = program_plan.read_json(plan / "program.json")
        self.ecosystem = (plan / "ECOSYSTEM_EXTENSION.md").read_text(encoding="utf-8")
        self.progress = program_plan.read_json(plan / "progress.json")
        self.extra = {"schema_version": 1, "tasks": {}}

    def assemble(self):
        return program_plan.assemble(self.core, self.program, self.ecosystem, self.progress, self.extra)

    def test_complete_inventory_and_status(self):
        tasks, states = self.assemble()
        self.assertEqual(len(tasks), len(self.core["tasks"]) + len(self.program["ecosystem_gates"])
                         + len(self.program["assurance"]))
        rows = program_plan.summary(self.program, tasks, states)
        self.assertEqual(sum(r["total"] for r in rows), len(tasks))
        self.assertEqual(sum(r["done"] for r in rows),
                         sum(s["status"] == "done" for s in states.values()))

    def test_duplicate_assignment(self):
        self.program["milestones"][1]["tasks"].append(self.program["milestones"][0]["tasks"][0])
        with self.assertRaisesRegex(ValueError, "multiply assigned"):
            self.assemble()

    def test_missing_assignment(self):
        self.program["milestones"][0]["tasks"].pop()
        with self.assertRaisesRegex(ValueError, "unassigned"):
            self.assemble()

    def test_unknown_dependency(self):
        self.program["assurance"][0]["depends_on"].append("MISSING-01")
        with self.assertRaisesRegex(ValueError, "unknown dependency"):
            self.assemble()

    def test_cycle(self):
        self.program["assurance"][0]["depends_on"].append(self.program["assurance"][0]["id"])
        with self.assertRaisesRegex(ValueError, "cycle"):
            self.assemble()

    def test_additional_ledger_cannot_override_core(self):
        card = self.core["tasks"][0]["id"]
        self.extra["tasks"][card] = {"status": "not_started"}
        with self.assertRaisesRegex(ValueError, "incorrect ledger"):
            self.assemble()

    def test_done_without_evidence_fails_closed(self):
        card = self.program["assurance"][0]["id"]
        self.extra["tasks"][card] = {"status": "done", "commit": "a" * 40,
                                     "branch": "test", "local_reason": "synthetic", "evidence": []}
        with self.assertRaisesRegex(ValueError, "requires latest PASS"):
            self.assemble()

    def test_ready_respects_dependencies(self):
        tasks, states = self.assemble()
        for row in program_plan.ready(self.program, tasks, states, len(tasks)):
            self.assertTrue(all(states.get(dep, {}).get("status") == "done"
                                for dep in tasks[row["id"]]["depends_on"]))
            self.assertEqual(row["requires_coordinator_brief"], row["origin"] != "core")


if __name__ == "__main__":
    unittest.main()
