"""Report the unified program without duplicating core task state.

This is a coordinator tool, not an executor or proof that evidence is authentic.
"""
import argparse
import json
from pathlib import Path

from implementation_plan import STATUSES, validate_evidence

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def extension_cards(text, gates):
    cards = []
    for line in text.splitlines():
        if not line.startswith("| E-"):
            continue
        cells = [part.strip() for part in line.split("|")]
        if len(cells) != 6 or not all(cells[1:5]):
            raise ValueError(f"malformed ecosystem row: {line}")
        card_id, title, depends_on, acceptance = cells[1:5]
        if card_id not in gates:
            raise ValueError(f"missing minimum gates for {card_id}")
        cards.append({
            "id": card_id, "title": title,
            "depends_on": [part.strip() for part in depends_on.split(",")],
            "acceptance": acceptance, "gates": gates[card_id],
        })
    return cards


def assemble(core, program, ecosystem, core_progress, additional_progress):
    if any(item.get("schema_version") != 1 for item in
           (core, program, core_progress, additional_progress)):
        raise ValueError("unsupported schema version")
    extension = extension_cards(ecosystem, program["ecosystem_gates"])
    if set(program["ecosystem_gates"]) != {card["id"] for card in extension}:
        raise ValueError("ecosystem gate catalog does not match extension cards")
    entries = [(card, origin) for origin, cards in (
        ("core", core["tasks"]), ("ecosystem", extension),
        ("assurance", program["assurance"])
    ) for card in cards]
    tasks = {}
    for card, origin in entries:
        card_id = card["id"]
        if card_id in tasks:
            raise ValueError(f"duplicate card {card_id}")
        if not card.get("title") or not card.get("gates"):
            raise ValueError(f"missing title or gates for {card_id}")
        if any(gate not in core["gate_catalog"] for gate in card["gates"]):
            raise ValueError(f"unknown gate for {card_id}")
        deps = card.get("depends_on")
        if not isinstance(deps, list) or len(deps) != len(set(deps)):
            raise ValueError(f"invalid or duplicate dependencies for {card_id}")
        tasks[card_id] = dict(card, origin=origin)
    assigned = {}
    phase_ids = set()
    for phase in program["milestones"]:
        phase_id = phase["id"]
        if phase_id in phase_ids:
            raise ValueError(f"duplicate milestone {phase_id}")
        phase_ids.add(phase_id)
        for card_id in phase["tasks"]:
            if card_id not in tasks or card_id in assigned:
                raise ValueError(f"unknown or multiply assigned card {card_id}")
            assigned[card_id] = phase_id
    if set(assigned) != set(tasks):
        raise ValueError(f"unassigned cards: {sorted(set(tasks) - set(assigned))}")
    for card_id, card in tasks.items():
        card["milestone"] = assigned[card_id]
        if card["origin"] == "assurance" and card["phase"] != assigned[card_id]:
            raise ValueError(f"assurance milestone mismatch: {card_id}")
    visiting, visited = set(), set()

    def visit(card_id):
        if card_id in visiting:
            raise ValueError(f"dependency cycle at {card_id}")
        if card_id in visited:
            return
        if card_id not in tasks:
            raise ValueError(f"unknown dependency {card_id}")
        visiting.add(card_id)
        for dep in tasks[card_id]["depends_on"]:
            visit(dep)
        visiting.remove(card_id)
        visited.add(card_id)

    for card_id in tasks:
        visit(card_id)
    states = {}
    for origin, progress in (("core", core_progress), ("additional", additional_progress)):
        for card_id, state in progress["tasks"].items():
            if card_id not in tasks or (tasks[card_id]["origin"] == "core") != (origin == "core"):
                raise ValueError(f"incorrect ledger for {card_id}")
            if state.get("status") not in STATUSES:
                raise ValueError(f"invalid status for {card_id}")
            states[card_id] = state
            if origin == "additional":
                errors = []
                if state["status"] == "done":
                    commit = state.get("commit", "")
                    if not isinstance(commit, str) or len(commit) != 40 or any(
                        c not in "0123456789abcdef" for c in commit.lower()
                    ):
                        errors.append("done requires an exact commit")
                    if not state.get("branch") or not (state.get("pr") or state.get("local_reason")):
                        errors.append("done requires branch and PR or local reason")
                validate_evidence(card_id, tasks[card_id], state, core["gate_catalog"], errors)
                if errors:
                    raise ValueError("; ".join(errors))
    for card_id, state in states.items():
        if state["status"] == "done" and any(
            states.get(dep, {}).get("status") != "done" for dep in tasks[card_id]["depends_on"]
        ):
            raise ValueError(f"completed card has unresolved dependency: {card_id}")
    return tasks, states


def load(root=ROOT):
    plan = root / "docs" / "plan"
    core = read_json(plan / "backlog.json")
    program = read_json(plan / "program.json")
    tasks, states = assemble(core, program, (plan / "ECOSYSTEM_EXTENSION.md").read_text(
        encoding="utf-8"), read_json(plan / "progress.json"),
        read_json(plan / "program-progress.json"))
    return program, tasks, states


def summary(program, tasks, states):
    rows = []
    for phase in program["milestones"]:
        ids = phase["tasks"]
        done = sum(states.get(card_id, {}).get("status") == "done" for card_id in ids)
        rows.append({"id": phase["id"], "title": phase["title"], "done": done,
                     "total": len(ids), "percent": round(100 * done / len(ids), 1) if ids else 0})
    return rows


def ready(program, tasks, states, limit):
    rows = []
    for phase in program["milestones"]:
        for card_id in phase["tasks"]:
            card = tasks[card_id]
            if states.get(card_id, {}).get("status", "not_started") != "not_started":
                continue
            if all(states.get(dep, {}).get("status") == "done" for dep in card["depends_on"]):
                rows.append({"id": card_id, "milestone": phase["id"], "origin": card["origin"],
                             "title": card["title"], "requires_coordinator_brief": card["origin"] != "core"})
    return rows[:limit]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "status", "next"))
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error("--limit must be positive")
    try:
        program, tasks, states = load()
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Program validation failed: {error}\n")
    if args.command == "validate":
        print(f"Program mapping valid: {len(tasks)} cards; core ledger has its own validator.")
    elif args.command == "status":
        rows = summary(program, tasks, states)
        done = sum(row["done"] for row in rows)
        result = {"milestones": rows, "done": done, "total": len(tasks),
                  "percent": round(100 * done / len(tasks), 1) if tasks else 0}
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            for row in rows:
                print(f"{row['id']} {row['title']}: {row['done']}/{row['total']} ({row['percent']}%)")
            print(f"Program: {done}/{len(tasks)} ({result['percent']}%)")
    else:
        rows = ready(program, tasks, states, args.limit)
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            for row in rows:
                note = " [requires scoped implementation brief]" if row["requires_coordinator_brief"] else ""
                print(f"{row['id']} ({row['milestone']}): {row['title']}{note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
