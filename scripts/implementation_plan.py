#!/usr/bin/env python3
"""Validate and read the implementation plan; never execute implementation work.

Only ``render`` writes files, and only the generated Markdown reading views.
Progress evidence uses gate/status and executed/failed/skipped counts. A PASS
means at least one required check executed, with zero failures and skips. For
manual review gates, one completed review counts as one executed check.
"""

from __future__ import annotations

import argparse
from collections import Counter, deque
import json
from pathlib import Path, PurePosixPath
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
TASK_ID = re.compile(r"[A-Z][A-Z0-9]*-[0-9]{2,3}\Z")
COMMIT = re.compile(r"[0-9a-fA-F]{40}\Z")
STATUSES = ("not_started", "in_progress", "blocked", "in_review", "done", "deferred")
ACTIVE = frozenset({"in_progress", "in_review", "blocked"})
VERDICTS = frozenset({"PASS", "FAIL", "SKIPPED", "NOT_RUN", "PARTIAL", "BLOCKED"})
CONTRACTS = frozenset(f"C{i}" for i in range(1, 10))
ARRAY_FIELDS = (
    "depends_on", "contracts", "read_paths", "write_paths", "new_paths",
    "lock_keys", "steps", "acceptance", "failure_cases", "gates",
    "not_in_scope", "evidence", "review_focus",
)
TEXT_FIELDS = ("id", "title", "phase", "priority", "size", "executor", "objective")
TASK_FIELDS = frozenset(TEXT_FIELDS + ARRAY_FIELDS)
PROGRESS_FIELDS = frozenset({"status", "branch", "pr", "commit", "local_reason", "evidence", "notes"})
ENUMS = {"priority": {"P0", "P1", "P2"}, "size": {"S", "M"},
         "executor": {"economy", "standard", "senior-review"}}
HEADINGS = {
    "depends_on": "Dependencies", "contracts": "Contracts", "read_paths": "Read paths",
    "write_paths": "Existing write paths", "new_paths": "Proposed new paths",
    "lock_keys": "Exclusive lock keys", "steps": "Implementation steps",
    "acceptance": "Acceptance criteria", "failure_cases": "Failure cases",
    "gates": "Required validation gates", "not_in_scope": "Out of scope",
    "evidence": "Expected completion evidence", "review_focus": "Reviewer focus",
    "source_evidence": "Source evidence pointers",
}
def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def safe_path(value):
    if not nonempty(value) or "\\" in value or any(c in value for c in "\n\r\0*?<>[]{}"):
        return False
    path = PurePosixPath(value)
    return (not path.is_absolute() and ".." not in path.parts and path.parts
            and str(path) == value.rstrip("/") and not re.match(r"^[A-Za-z]:", value))


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_json)
    except (OSError, ValueError) as error:
        raise ValueError(f"Cannot read {path}: {error}") from error


def source_exists(root, path, source_index):
    return ((root / path).exists() or (source_index is not None and
            (path.rstrip("/") in source_index or
             any(item.startswith(path.rstrip("/") + "/") for item in source_index))))


def validate_evidence(task_id, task, state, gates, errors):
    rows = state.get("evidence")
    if not isinstance(rows, list):
        errors.append(f"{task_id}: progress evidence must be an array of check objects")
        return
    latest = {}
    for number, row in enumerate(rows, 1):
        label = f"{task_id}: evidence {number}"
        if not isinstance(row, dict):
            errors.append(f"{label} must be an object, not an expected-evidence string")
            continue
        gate, verdict = row.get("gate"), row.get("status")
        if not isinstance(gate, str) or gate not in gates:
            errors.append(f"{label} has unknown gate {gate!r}")
        else:
            latest[gate] = row
        if not isinstance(verdict, str) or verdict not in VERDICTS:
            errors.append(f"{label} has invalid status {verdict!r}")
        for count in ("executed", "failed", "skipped"):
            if count in row and (type(row[count]) is not int or row[count] < 0):
                errors.append(f"{label}: {count} must be a nonnegative integer")
        if verdict == "PASS" and not (
                type(row.get("executed")) is int and row["executed"] > 0
                and type(row.get("failed")) is int and row["failed"] == 0
                and type(row.get("skipped")) is int and row["skipped"] == 0):
            errors.append(f"{label}: PASS requires executed > 0, failed = 0 and skipped = 0")
        if verdict == "PASS" and not any(nonempty(row.get(key)) for key in ("command", "artifact")):
            errors.append(f"{label}: PASS requires a command or artifact reference")
        if "commit" in row and (not isinstance(row["commit"], str) or not COMMIT.fullmatch(row["commit"])):
            errors.append(f"{label}: commit must be a full 40-character Git SHA")
    if state.get("status") != "done":
        return
    for gate in task.get("gates", []) if isinstance(task.get("gates"), list) else []:
        if not isinstance(gate, str):
            continue
        row = latest.get(gate)
        if row is None or row.get("status") != "PASS":
            errors.append(f"{task_id}: done requires latest PASS evidence for gate {gate}")
        elif (not isinstance(row.get("commit"), str) or not COMMIT.fullmatch(row["commit"])
              or row["commit"].lower() != str(state.get("commit", "")).lower()):
            errors.append(f"{task_id}: latest {gate} evidence commit differs or is missing; "
                          "done requires evidence.commit matching the completed commit")


def validate(backlog, progress, root, source_index=None):
    """Return diagnostics; do not mutate source, progress, or either input object."""
    errors = []
    if (not isinstance(backlog, dict) or type(backlog.get("schema_version")) is not int
            or backlog["schema_version"] != 1):
        return ["backlog must be an object with schema_version 1"]
    if not isinstance(backlog.get("baseline"), dict) or not backlog["baseline"]:
        errors.append("backlog baseline must be a nonempty object")
    raw_phases = backlog.get("phases")
    phases = set()
    if not isinstance(raw_phases, list) or not raw_phases:
        errors.append("phases must be a nonempty array")
    else:
        for phase in raw_phases:
            if (not isinstance(phase, dict) or not isinstance(phase.get("id"), str)
                    or phase["id"] not in {f"P{i}" for i in range(7)} or not nonempty(phase.get("title"))):
                errors.append("each phase needs an ID P0..P6 and a title")
            elif phase["id"] in phases:
                errors.append(f"duplicate phase {phase['id']}")
            else:
                phases.add(phase["id"])
    gates = backlog.get("gate_catalog")
    if not isinstance(gates, dict) or not gates:
        errors.append("gate_catalog must be a nonempty object")
        gates = {}
    else:
        for gate, spec in gates.items():
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", gate) or not isinstance(spec, dict):
                errors.append(f"invalid gate catalog entry {gate!r}")
    raw_tasks = backlog.get("tasks")
    if not isinstance(raw_tasks, list) or not raw_tasks:
        return errors + ["tasks must be a nonempty array"]
    by_id = {}
    for number, task in enumerate(raw_tasks, 1):
        if not isinstance(task, dict):
            errors.append(f"task {number} must be an object")
            continue
        task_id = task.get("id")
        label = task_id if isinstance(task_id, str) else f"task {number}"
        for key in sorted(TASK_FIELDS - task.keys()):
            errors.append(f"{label}: missing required field {key}")
        for key in sorted(task.keys() - TASK_FIELDS - {"source_evidence"}):
            errors.append(f"{label}: unknown task field {key}")
        for key in TEXT_FIELDS:
            if not nonempty(task.get(key)):
                errors.append(f"{label}: {key} must be nonempty text")
        if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
            errors.append(f"{label}: ID must match PREFIX-01")
        elif task_id in by_id:
            errors.append(f"duplicate task ID {task_id}")
        else:
            by_id[task_id] = task
        for field, allowed in ENUMS.items():
            if not isinstance(task.get(field), str) or task[field] not in allowed:
                errors.append(f"{label}: invalid {field}; expected {', '.join(sorted(allowed))}")
        if not isinstance(task.get("phase"), str) or task["phase"] not in phases:
            errors.append(f"{label}: phase must reference a declared phase")
        for field in (*ARRAY_FIELDS, "source_evidence"):
            if field == "source_evidence" and field not in task:
                continue
            values = task.get(field)
            if not isinstance(values, list) or not all(nonempty(v) for v in values):
                errors.append(f"{label}: {field} must be an array of nonempty strings")
                continue
            if len(values) != len(set(values)):
                errors.append(f"{label}: duplicate values in {field}")
        for field in ("steps", "acceptance", "gates", "evidence"):
            if isinstance(task.get(field), list) and not task[field]:
                errors.append(f"{label}: {field} cannot be empty")
        for contract in task.get("contracts", []) if isinstance(task.get("contracts"), list) else []:
            if not isinstance(contract, str) or contract not in CONTRACTS:
                errors.append(f"{label}: unknown contract {contract!r}; expected C1..C9")
        for gate in task.get("gates", []) if isinstance(task.get("gates"), list) else []:
            if not isinstance(gate, str) or gate not in gates:
                errors.append(f"{label}: unknown gate {gate!r}")
        for lock in task.get("lock_keys", []) if isinstance(task.get("lock_keys"), list) else []:
            if not isinstance(lock, str) or lock.strip() != lock or any(c in lock for c in "\n\r\0"):
                errors.append(f"{label}: invalid exclusive lock key")

    if (not isinstance(progress, dict) or type(progress.get("schema_version")) is not int
            or progress["schema_version"] != 1 or not isinstance(progress.get("tasks"), dict)):
        errors.append("progress must have schema_version 1 and a tasks object")
        states = {}
    else:
        states = progress["tasks"]
    for task_id, state in states.items():
        if task_id not in by_id:
            errors.append(f"progress references unknown task {task_id}")
            continue
        if not isinstance(state, dict):
            errors.append(f"{task_id}: progress entry must be an object")
            continue
        for key in sorted(PROGRESS_FIELDS - state.keys()):
            errors.append(f"{task_id}: progress is missing {key}")
        for key in sorted(state.keys() - PROGRESS_FIELDS):
            errors.append(f"{task_id}: unknown progress field {key}")
        if not isinstance(state.get("status"), str) or state["status"] not in STATUSES:
            errors.append(f"{task_id}: invalid progress status")
        for field in ("branch", "commit", "local_reason"):
            if state.get(field) is not None and not nonempty(state[field]):
                errors.append(f"{task_id}: {field} must be nonempty text or null")
        if state.get("pr") is not None and not (nonempty(state["pr"]) or
                                                type(state["pr"]) is int and state["pr"] > 0):
            errors.append(f"{task_id}: pr must be a PR reference, positive number, or null")
        if not isinstance(state.get("notes"), str):
            errors.append(f"{task_id}: notes must be text")
        if state.get("commit") is not None and (not isinstance(state["commit"], str) or not COMMIT.fullmatch(state["commit"])):
            errors.append(f"{task_id}: commit must be a full 40-character Git SHA")
        if state.get("status") == "done":
            if not isinstance(state.get("commit"), str) or not COMMIT.fullmatch(state["commit"]):
                errors.append(f"{task_id}: done requires a full commit SHA")
            if not state.get("pr") and not nonempty(state.get("local_reason")):
                errors.append(f"{task_id}: done requires a PR or a documented local_reason")
        validate_evidence(task_id, by_id[task_id], state, gates, errors)

    reverse = {task_id: [] for task_id in by_id}
    indegrees = dict.fromkeys(by_id, 0)
    for task_id, task in by_id.items():
        dependencies = task.get("depends_on", [])
        if not isinstance(dependencies, list):
            continue
        for dependency in dependencies:
            if not isinstance(dependency, str) or dependency not in by_id:
                errors.append(f"{task_id}: missing dependency {dependency!r}")
            else:
                reverse[dependency].append(task_id)
                indegrees[task_id] += 1
                state, predecessor = states.get(task_id, {}), states.get(dependency, {})
                if (isinstance(state, dict) and state.get("status") == "done"
                        and (not isinstance(predecessor, dict) or predecessor.get("status") != "done")):
                    errors.append(f"{task_id}: done requires dependency {dependency} to be done")
    queue = deque(sorted(task_id for task_id, count in indegrees.items() if count == 0))
    while queue:
        for child in reverse[queue.popleft()]:
            indegrees[child] -= 1
            if indegrees[child] == 0:
                queue.append(child)
    cycles = sorted(task_id for task_id, count in indegrees.items() if count)
    if cycles:
        errors.append("dependency cycle or dependency on a cycle: " + ", ".join(cycles))

    created = set()
    for task_id, task in by_id.items():
        state = states.get(task_id, {})
        if isinstance(state, dict) and state.get("status") in ACTIVE | {"done"}:
            paths = task.get("new_paths", [])
            if isinstance(paths, list):
                created.update(p for p in paths if isinstance(p, str))
    for task_id, task in by_id.items():
        old_paths, new_paths = set(), set()
        for field in ("read_paths", "write_paths", "new_paths"):
            if not isinstance(task.get(field), list):
                continue
            for path in task[field]:
                if not safe_path(path):
                    errors.append(f"{task_id}: {field} has unsafe or nonliteral path {path!r}")
                    continue
                if field == "new_paths":
                    new_paths.add(path)
                    if source_index is not None and path.rstrip("/") in source_index:
                        errors.append(f"{task_id}: proposed new path is already in baseline: {path}")
                    elif source_index is None and (root / path).exists() and path not in created:
                        errors.append(f"{task_id}: proposed new path already exists: {path}")
                else:
                    old_paths.add(path)
                    if not source_exists(root, path, source_index):
                        errors.append(f"{task_id}: existing {field} path not found: {path}")
        for path in sorted(old_paths & new_paths):
            errors.append(f"{task_id}: path cannot be both existing and proposed new: {path}")
    return errors


def task_state(progress, task_id):
    return progress["tasks"].get(task_id, {}).get("status", "not_started")


def sorted_tasks(backlog):
    phases = {phase["id"]: index for index, phase in enumerate(backlog["phases"])}
    return sorted(backlog["tasks"], key=lambda task: (phases[task["phase"]], task["priority"], task["id"]))


def ready_tasks(backlog, progress, limit=5):
    """Suggest a compatible batch without acquiring locks or changing progress."""
    held = set()
    for task in backlog["tasks"]:
        if task_state(progress, task["id"]) in ACTIVE:
            held.update(task["lock_keys"])
    selected = []
    for task in sorted_tasks(backlog):
        if task_state(progress, task["id"]) != "not_started":
            continue
        if any(task_state(progress, dependency) != "done" for dependency in task["depends_on"]):
            continue
        if held.intersection(task["lock_keys"]):
            continue
        selected.append(task)
        held.update(task["lock_keys"])
        if len(selected) >= limit:
            break
    return selected


def task_link(task):
    return f"[{task['id']}](tasks-{task['phase']}.md#{task['id'].lower()})"


def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def card_markdown(task, by_id):
    lines = [f"## {task['id']}", "", f"### {task['title']}", "",
             "| Phase | Priority | Size | Executor |", "| --- | --- | --- | --- |",
             f"| {task['phase']} | {task['priority']} | {task['size']} | {task['executor']} |", "",
             "**Objective:** " + task["objective"], ""]
    for field in (*ARRAY_FIELDS, "source_evidence"):
        if field not in task:
            continue
        lines.extend([f"#### {HEADINGS[field]}", ""])
        if not task[field]:
            lines.extend(["None.", ""])
            continue
        for value in task[field]:
            if field == "depends_on":
                rendered = task_link(by_id[value])
            elif field == "contracts":
                rendered = f"[{value}](CONTRACTS.md) (section {value})"
            elif field in {"read_paths", "write_paths", "new_paths"}:
                rendered = f"`{value}`" + (" (proposed)" if field == "new_paths" else "")
            elif field == "lock_keys":
                rendered = f"`{value}`"
            else:
                rendered = value
            lines.append("- " + rendered)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def rendered_files(backlog, progress):
    """Pure deterministic rendering; paths are relative to docs/plan."""
    by_id = {task["id"]: task for task in backlog["tasks"]}
    tasks = sorted_tasks(backlog)
    index = ["# Implementation tasks", "",
             "Generated from [backlog.json](backlog.json) and [progress.json](progress.json). "
             "Edit those files and run `python scripts/implementation_plan.py render`; do not edit generated views.", "",
             "A suggestion is not a started task. Completion requires recorded evidence for every required gate.", "",
             "## Phase views", ""]
    result = {}
    for phase in backlog["phases"]:
        phase_tasks = [task for task in tasks if task["phase"] == phase["id"]]
        filename = f"tasks-{phase['id']}.md"
        index.append(f"- [{phase['id']} — {phase['title']}]({filename}) ({len(phase_tasks)} tasks)")
        content = [f"# {phase['id']} — {phase['title']}", "",
                   "Generated from [backlog.json](backlog.json). See the [task index](TASKS.md) and [handoff](HANDOFF.md).", ""]
        content.extend(card_markdown(task, by_id) for task in phase_tasks)
        if not phase_tasks:
            content.append("No tasks in this phase.\n")
        result[filename] = "\n".join(content).rstrip() + "\n"
    index.extend(["", "## Task index", "", "| Task | Title | Phase | Priority | Status | Dependencies |",
                  "| --- | --- | --- | --- | --- | --- |"])
    for task in tasks:
        deps = ", ".join(task_link(by_id[key]) for key in task["depends_on"]) or "None"
        index.append(f"| {task_link(task)} | {cell(task['title'])} | {task['phase']} | {task['priority']} | "
                     f"{task_state(progress, task['id'])} | {deps} |")
    result["TASKS.md"] = "\n".join(index).rstrip() + "\n"
    return result


def prompt_for(task, backlog, progress):
    by_id = {item["id"]: item for item in backlog["tasks"]}
    lines = [f"# Implement {task['id']}: {task['title']}", "",
             "Read `AGENTS.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/plan/HANDOFF.md`, "
             "and `docs/plan/CONTRACTS.md` sections " + ", ".join(task["contracts"]) + " before editing.", "",
             "Native-first invariants: Agentic Company owns its agents, execution loop, coordination and outputs. "
             "Do not require another agent platform. Reuse current services. Server policy owns permissions; "
             "model output and skills cannot grant authority. Preserve workspace/project/private scope, versions, "
             "budget reservations, explicit effect-specific approval, and unknown-outcome reconciliation. "
             "Keep model response, work completion, QA, review and external effects distinct.", "",
             f"Recorded status: {task_state(progress, task['id'])}. This prompt does not start work or change progress.", "",
             "## Dependency checkpoint", ""]
    if task["depends_on"]:
        lines.extend(f"- {key}: {task_state(progress, key)}" for key in task["depends_on"])
    else:
        lines.append("None.")
    lines.extend(["", "Confirm dependencies are done and listed locks are available before implementation. "
                  "Inspect the exact execution-branch baseline; do not assume proposed files already exist.", "",
                  card_markdown(task, by_id),
                  "## Completion packet", "",
                  "Return changed paths, exact commit and PR (or documented local-only reason), validation commands "
                  "and executed/failed/skipped counts for every required gate, evidence references, migration/rollback "
                  "notes when relevant, and remaining limitations. Expected evidence strings above are requirements, "
                  "not proof that checks ran. Never mark all-skipped or unavailable checks PASS. "
                  "Do not claim an unperformed push, deployment, release, model call or human visual review.", ""])
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None, *, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-index", type=Path,
                        help="JSON array of baseline repository paths for a partially hydrated checkout")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "render", "status", "next", "show"):
        command = commands.add_parser(name)
        command.add_argument("--source-index", type=Path, default=argparse.SUPPRESS)
        if name == "next":
            command.add_argument("--limit", type=int, default=5)
        if name == "show":
            command.add_argument("task_id")
            command.add_argument("--format", choices=("prompt", "json"), default="prompt")
    args = parser.parse_args(argv)
    if args.command == "next" and args.limit < 1:
        parser.error("--limit must be positive")
    directory = root / "docs" / "plan"
    try:
        backlog = read_json(directory / "backlog.json")
        progress = read_json(directory / "progress.json")
        source_index = None
        if args.source_index is not None:
            source_path = args.source_index if args.source_index.is_absolute() else root / args.source_index
            values = read_json(source_path)
            if not isinstance(values, list) or not all(safe_path(value) for value in values):
                raise ValueError("source index must be an array of literal relative repository paths")
            source_index = {value.rstrip("/") for value in values}
        errors = validate(backlog, progress, root, source_index)
        if errors:
            for error in errors:
                print("ERROR: " + error, file=sys.stderr)
            return 2
        if args.command == "validate":
            print(f"Plan valid: {len(backlog['tasks'])} tasks; {len(backlog['phases'])} phases. "
                  "Plan consistency only; no implementation or runtime checks executed.")
        elif args.command == "render":
            files = rendered_files(backlog, progress)
            for filename, content in sorted(files.items()):
                (directory / filename).write_text(content, encoding="utf-8")
            print(f"Rendered {len(files)} Markdown views. Backlog and progress unchanged.")
        elif args.command == "status":
            counts = Counter(task_state(progress, task["id"]) for task in backlog["tasks"])
            print(f"Tasks: {len(backlog['tasks'])}")
            for status in STATUSES:
                print(f"{status}: {counts[status]}")
            unrecorded = len({task['id'] for task in backlog['tasks']} - progress['tasks'].keys())
            print(f"Unrecorded tasks counted as not_started: {unrecorded}")
            print("This reports recorded plan state, not independent implementation verification.")
        elif args.command == "next":
            tasks = ready_tasks(backlog, progress, args.limit)
            if not tasks:
                print("No dependency-ready, lock-compatible not_started tasks.")
            else:
                for task in tasks:
                    print(f"{task['id']} | {task['phase']} | {task['priority']} | {task['executor']} | {task['title']}")
                    print("  locks: " + (", ".join(task['lock_keys']) or "none"))
            print("Suggestions only; progress and locks were not changed.")
        else:
            task = next((task for task in backlog["tasks"] if task["id"] == args.task_id), None)
            if task is None:
                raise ValueError(f"Unknown task: {args.task_id}")
            print(json.dumps(task, indent=2, ensure_ascii=False) if args.format == "json"
                  else prompt_for(task, backlog, progress), end="\n" if args.format == "json" else "")
        return 0
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
