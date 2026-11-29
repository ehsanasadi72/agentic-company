"""Keep development schema creation in the API, not racing worker processes."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKERS = (
    "worker.py",
    "mission_worker.py",
    "mission_executor.py",
    "qa_worker.py",
    "task_dispatcher.py",
    "task_delivery_worker.py",
    "task_interaction_worker.py",
    "mission_task_worker.py",
    "collaboration_worker.py",
    "patch_snapshot_worker.py",
    "patch_model_worker.py",
)

def creates_schema(path: Path) -> bool:
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        owner = node.func.value
        if (node.func.attr == "create_all" and isinstance(owner, ast.Attribute)
                and owner.attr == "metadata" and isinstance(owner.value, ast.Name)
                and owner.value.id == "Base"):
            return True
    return False

def test_only_api_bootstraps_development_schema() -> None:
    api = ROOT / "apps/api/agentic_company/main.py"
    assert creates_schema(api)
    offenders = [name for name in WORKERS
                 if creates_schema(ROOT / "apps/api/agentic_company" / name)]
    assert offenders == []
