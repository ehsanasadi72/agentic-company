"""Seed two equivalent UX2 cases and serve a disposable SQLite copy on loopback."""
import argparse
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4


def seed(database: Path, demo: Path | None):
    from fastapi.testclient import TestClient
    from agentic_company.main import create_app
    from test_repair_progress import seed_repairs

    if demo and not demo.is_file():
        raise ValueError("The synthetic demo database is missing.")
    database.parent.mkdir(parents=True, exist_ok=True)
    database.touch(mode=0o600, exist_ok=False)
    if demo:
        with sqlite3.connect(f"{demo.as_uri()}?mode=ro", uri=True) as source, sqlite3.connect(database) as target:
            source.backup(target)

    cases = {}
    with TestClient(create_app(f"sqlite:///{database}")) as client:
        for label, project in (("A", "Aftab"), ("B", "Baran")):
            workspace, conversation, _, mission = seed_repairs(
                client, workspace_name=f"Operator study {label}", project_name=project,
            )
            prefix = f"/workspaces/{workspace}"
            knowledge = f"/api{prefix}/knowledge/sources"
            reply = client.post(knowledge, json={
                "title": "Order review checklist", "format": "text", "visibility": "workspace",
                "content": "Check order details on a narrow screen.", "request_id": str(uuid4()),
            })
            reply.raise_for_status()
            source_id = reply.json()["id"]
            client.post(f"{knowledge}/{source_id}/revisions", json={
                "expected_version": 1, "content": "Check order details and payment on a narrow screen.",
                "request_id": str(uuid4()),
            }).raise_for_status()
            cases[label] = {
                "assistant": f"{prefix}/assistant/{conversation}",
                "activity": f"/api{prefix}/assistant/conversations/{conversation}/activity",
                "mission": f"{prefix}/missions/{mission}",
                "work": f"{prefix}/tasks",
                "knowledge_revision": f"{prefix}/knowledge/{source_id}/1",
                "project": project,
            }
    print(json.dumps(cases, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seed", "serve"))
    parser.add_argument("database", type=Path)
    parser.add_argument("--port", type=int, default=8196)
    parser.add_argument("--copy-synthetic-demo", type=Path)
    args = parser.parse_args()
    database = args.database.resolve()
    if args.action == "serve" and not database.is_file():
        parser.error("Seed the disposable database before serving it.")
    # Import the API only after choosing the isolated SQLite connection.
    os.environ.update(DATABASE_URL=f"sqlite:///{database}", AGENTIC_COMPANY_SECURITY_MODE="local",
                      AGENTIC_COMPANY_DB_BOOTSTRAP="true")
    if args.action == "seed":
        seed(database, args.copy_synthetic_demo.resolve() if args.copy_synthetic_demo else None)
    else:
        import uvicorn
        from agentic_company.main import app

        uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
