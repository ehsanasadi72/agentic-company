"""Read a repair reference attached by the Assistant to a private message."""
import json
from uuid import UUID

CONTEXT_START = "\n\n--- Agentic Company Assistant routing context ---\n"
SCOPE_MARKER = "Repair reference: "
RESOLVED_MARKER = "Selected mission: "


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
