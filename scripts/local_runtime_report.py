#!/usr/bin/env python3
"""Read-only local source, image and schema observations; never print configuration."""
import json
from pathlib import Path
import re
import subprocess
import urllib.request

from deploy import Deployment, local_git_checkout


ROOT = Path(__file__).resolve().parents[1]

def command(args):
    return subprocess.check_output(args, cwd=ROOT, text=True, stderr=subprocess.DEVNULL, timeout=10).strip()


def service_names():
    deployment = Deployment("local", ROOT / ".local/local.env", root=ROOT)
    return deployment.project, deployment.runtime_services()


def service_report():
    project, names = service_names()
    template = ('{{json .Name}} {{json .Image}} '
                '{{json (index .Config.Labels "org.opencontainers.image.revision")}} '
                '{{json .State.Status}} {{json (index .Config.Labels "com.docker.compose.service")}}')
    lines = command(["docker", "inspect", "--format", template,
                     *(f"{project}-{name}-1" for name in sorted(names))]).splitlines()
    services = {}
    for line in lines:
        container, image, revision, status, service = map(json.loads, line.split(" ", 4))
        if service in services or container != f"/{project}-{service}-1":
            raise ValueError("Unexpected Local container")
        services[service] = {"image_id": image, "revision": revision, "status": status}
    if set(services) != set(names):
        raise ValueError("Incomplete Local service inventory")
    return project, services


def report():
    result = {"source_revision": None, "source_dirty": None, "api_image_id": None,
              "api_image_revision": None, "database_schema": "unknown", "database_revision": None, "task_title_limit": None,
              "agent_enabled_field": "unknown", "runtime_matches_source": "unknown",
              "services": {}, "database_matches_api": "unknown"}
    try:
        if local_git_checkout(ROOT):
            result["source_revision"] = command(["git", "rev-parse", "HEAD"])
            result["source_dirty"] = bool(command(["git", "status", "--porcelain"]))
    except (OSError, subprocess.SubprocessError):
        pass
    project = "agentic-company-local"
    try:
        project, services = service_report()
        result["services"] = services
        result["api_image_id"] = services["api"]["image_id"]
        result["api_image_revision"] = services["api"]["revision"]
        revisions = [item["revision"] for service, item in services.items() if service != "db"]
        if result["source_revision"] and all(re.fullmatch(r"[0-9a-f]{40}", str(value)) for value in revisions):
            result["runtime_matches_source"] = (not result["source_dirty"]
                and all(value == result["source_revision"] for value in revisions)
                and all(item["status"] == "running" for item in services.values()))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        pass
    try:
        query = "SELECT COALESCE(to_regclass('public.alembic_version')::text,'unversioned'), (SELECT character_maximum_length FROM information_schema.columns WHERE table_name='mission_tasks' AND column_name='title')"
        db_command = ["docker", "exec", f"{project}-db-1", "psql", "-U", "agentic_company", "-d", "agentic_company", "-Atc"]
        schema, limit = command([*db_command, query]).split("|", 1)
        result["database_schema"] = "version_table_present" if schema == "alembic_version" else "unversioned" if schema == "unversioned" else "unknown"
        result["task_title_limit"] = int(limit) if limit.isdigit() else None
        if result["database_schema"] == "version_table_present":
            revision = command([*db_command, "SELECT version_num FROM alembic_version ORDER BY version_num"])
            result["database_revision"] = revision.splitlines()
            if result["services"].get("api", {}).get("status") == "running":
                heads = command(["docker", "exec", f"{project}-api-1", "alembic", "heads"])
                expected = re.findall(r"^([A-Za-z0-9_]+) \(head\)$", heads, flags=re.MULTILINE)
                if expected and len(expected) == len(heads.splitlines()):
                    result["database_matches_api"] = sorted(expected) == sorted(result["database_revision"])
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/openapi.json", timeout=5) as response:
            schema = json.load(response)
        result["agent_enabled_field"] = "enabled" in schema["components"]["schemas"]["AgentCreate"]["properties"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return result


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
