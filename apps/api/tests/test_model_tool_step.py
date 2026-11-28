"""A provider fixture can propose a read; the real grant/ledger decides it."""
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from agentic_company.db import make_session_factory
from agentic_company.main import create_app
from agentic_company.model_runs import claim_model_dispatch, prepare_model_run
from agentic_company.model_tool_step import execute_read_tool_step
from agentic_company.provider_results import parse_read_tool_proposal
from agentic_company.tool_invocation import ToolInvocationError
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow
from test_knowledge_sources import source
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup
from test_provider_results import tool_response
from test_tool_grants import grant_body


def test_provider_proposal_executes_one_real_scoped_read_with_replay_guard(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'tool-step.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, _, model = setup(client)
        other, _, _, _, _ = setup(client)
        private = client.post(f"/api/workspaces/{wid}/knowledge/sources", json=source(
            "Private", "A private catalog contains hidden data.", "private")).json()["id"]
        shared = client.post(f"/api/workspaces/{wid}/knowledge/sources", json=source(
            "Shared", "The private catalog may be read by the workspace.", "workspace")).json()["id"]
        grant_base = f"/api/workspaces/{wid}/organization/agents/{agent}/tool-grants"
        grant_id = client.post(grant_base, json=grant_body(calls=1)).json()["id"]
        engine, factory = make_session_factory(url)
        try:
            with factory.begin() as session:
                run = prepare_model_run(session, wid, str(uuid4()), agent, 100)
                run.tool_grant_id = grant_id
                run_id = run.id
            with factory.begin() as session:
                assert claim_model_dispatch(session, wid, run_id)
            payload = tool_response()
            payload["model"] = model["model_id"]
            proposal = parse_read_tool_proposal(payload, model["model_id"])
            with factory.begin() as session:
                with pytest.raises(ToolInvocationError, match="TOOL_SCOPE_DENIED"):
                    execute_read_tool_step(session, other, run_id, grant_id, proposal)
            with factory.begin() as session:
                message = execute_read_tool_step(session, wid, run_id, grant_id, proposal)
            assert message["role"] == "tool" and message["tool_call_id"] == "call_123"
            assert shared in message["content"] and private not in message["content"]
            with factory.begin() as session:
                assert execute_read_tool_step(session, wid, run_id, grant_id, proposal) == message
                assert session.get(ToolGrantRow, grant_id).used_calls == 1
                assert session.query(ToolInvocationRow).count() == 1
            changed = tool_response()
            changed["model"] = model["model_id"]
            changed["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = (
                '{"query":"different catalog"}')
            changed_proposal = parse_read_tool_proposal(changed, model["model_id"])
            with factory.begin() as session:
                with pytest.raises(ToolInvocationError, match="TOOL_REQUEST_CONFLICT"):
                    execute_read_tool_step(session, wid, run_id, grant_id, changed_proposal)
            wrong_model = parse_read_tool_proposal(tool_response(), "cx/example")
            with factory.begin() as session:
                with pytest.raises(ToolInvocationError, match="TOOL_PROPOSAL_INVALID"):
                    execute_read_tool_step(session, wid, run_id, grant_id, wrong_model)
            assert client.post(f"{grant_base}/{grant_id}/revoke", json={
                "expected_version": 1}).status_code == 200
            with factory.begin() as session:
                with pytest.raises(ToolInvocationError, match="TOOL_GRANT_DENIED"):
                    execute_read_tool_step(session, wid, run_id, grant_id, proposal)
        finally:
            engine.dispose()
