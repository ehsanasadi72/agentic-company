"""Read server-recorded context attached to a private Assistant request."""
import json
from uuid import UUID

CONTEXT_START = "\n\n--- Agentic Company Assistant routing context ---\n"
SCOPE_MARKER = "Repair reference: "
RESOLVED_MARKER = "Selected mission: "
REQUEST_PROJECT_MARKER = "Request project: "


def message_project_context(message):
    line = message.content.partition(CONTEXT_START)[2].partition("\n")[0]
    if not line.startswith(REQUEST_PROJECT_MARKER):
        return None
    try:
        project = json.loads(line.removeprefix(REQUEST_PROJECT_MARKER))
        if (isinstance(project, dict) and isinstance(project.get("name"), str)
                and isinstance(project.get("id"), str)):
            return {"id": str(UUID(project["id"])), "name": project["name"]}
    except ValueError:
        pass
    return None


def message_repair_ref(message):
    context = message.content.partition(CONTEXT_START)[2]
    for line in context.split("\n", 2)[:2]:
        try:
            if line.startswith(RESOLVED_MARKER):
                return str(UUID(line.removeprefix(RESOLVED_MARKER)))
            if line.startswith(SCOPE_MARKER):
                scope = json.loads(line.removeprefix(SCOPE_MARKER))
                target = scope.get("repair_mission_id") if isinstance(scope, dict) else None
                if isinstance(target, str):
                    return str(UUID(target))
        except ValueError:
            return None
    return None
