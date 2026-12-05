"""Versioned core service-to-heartbeat contract; no runtime dependencies."""

WORKER_INVENTORY_VERSION = 1

WORKER_SERVICES = {
    "task-dispatcher": "dispatcher",
    "worker": "git",
    "planner-worker": "planner",
    "patch-snapshot-worker": "snapshot",
    "patch-model-worker": "patch_model",
    "chat-model-worker": "chat_model",
    "execution-worker": "executor",
    "qa-worker": "static_qa",
    "advisory-worker": "advisor",
    "task-coordinator": "task_coordinator",
    "task-delivery-worker": "task_delivery",
    "task-interaction-worker": "interactions",
}
KINDS = tuple(WORKER_SERVICES.values())
