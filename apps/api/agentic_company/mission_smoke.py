"""Real Postgres graph-checkpoint smoke, deterministic planner; never a user-visible fake agent."""
import os
from agentic_company.secrets import database_url as resolve_database_url
from uuid import uuid4
from langgraph.checkpoint.postgres import PostgresSaver
from agentic_company.mission_graph import PlanDraft, build_planning_graph

url = resolve_database_url().replace("postgresql+psycopg://", "postgresql://", 1)
thread_id = str(uuid4())
config = {"configurable": {"thread_id": thread_id}}
proposal = PlanDraft(
    summary="Inspect the repository and propose a bounded change before editing code.",
    steps=["Read the source", "Identify acceptance criteria"],
    acceptance_criteria=["Evidence identifies which files were inspected"],
)
with PostgresSaver.from_conn_string(url) as checkpointer:
    checkpointer.setup()
    graph = build_planning_graph(lambda *_: proposal, checkpointer)
    result = graph.invoke({"objective": "Review service configuration", "workspace_name": "Lab"}, config)
    assert result["proposal"]["steps"] == proposal.steps

# New process / new connection reads the canonical checkpoint without invoking the LLM.
with PostgresSaver.from_conn_string(url) as checkpointer:
    graph = build_planning_graph(lambda *_: (_ for _ in ()).throw(AssertionError("Do not rerun model")), checkpointer)
    saved = graph.get_state(config)
    assert saved.values["proposal"]["summary"] == proposal.summary
print("LangGraph PostgreSQL checkpoint persisted across connections: PASS")
