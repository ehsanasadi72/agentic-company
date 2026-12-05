"""C5 snapshots through the real API, including scope, purity and stale starts."""

from datetime import datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from agentic_company import action_readiness as readiness_module
from agentic_company.db import (Base, ConversationRow, ConversationTurnRow, MissionPlanModelRunRow,
    AgentProfileRow, MissionRow, MissionTaskConsultationRow, MissionTaskDependencyRow,
    MissionTaskRow, ModelBudgetRow, ModelCapacityRevisionRow,
    ModelPriceRevisionRow, ModelRunRow, ProjectMissionLinkRow, SkillRevisionRow)
from agentic_company.main import create_app
from agentic_company.model_runs import ModelRunError
from test_chat_execution_path import start_body
from test_chat_transcript import add_message_turn
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_model_runs import setup
from test_mission_tasks import (agent as task_agent, approve, close, new, setup as task_setup,
                               start as start_task)
from test_project_execution import enroll, thread
from test_runtime_prompt_skills import configure_skills
from test_security import grant, secured, signing_key, workspace  # noqa: F401
from test_skills import activate, evaluate, propose
from test_tool_grants import grant_body


@pytest.fixture
def local(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'action-readiness.db'}")
    with TestClient(app) as client:
        yield client, app.state.security.factory


def blank(client):
    return client.post("/api/workspaces", json={"name": "Readiness fixture", "blueprint_id": "blank"}).json()["id"]


def configured(client, *, wid=None, agent=None, output=1024):
    wid, aid, connections, provider, model = setup(client, wid=wid, agent=agent)
    model_path = f"{connections}/{provider['id']}/models/{model['id']}"
    expected = {"expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1}
    assert client.put(model_path + "/pricing", json={**expected,
        "input_microusd_per_million": 1000, "output_microusd_per_million": 1000}).status_code == 200
    assert client.put(model_path + "/capacity", json={**expected, "context_tokens": 12000,
        "output_tokens": output, "source_kind": "operator_contract"}).status_code == 200
    return wid, aid, model_path


def read(client, wid, action, **scope):
    result = client.get(f"/api/workspaces/{wid}/action-readiness", params={"action": action, **scope})
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    return result.json()


def reason(view, code, status="blocked"):
    assert any(item["code"] == code and item["status"] == status for item in view["checks"]), view


def test_manual_task_is_ready_without_model_and_archiving_blocks_actual_save(local, monkeypatch):
    client, _ = local
    wid = blank(client)
    monkeypatch.setattr(readiness_module, "admission_for_agent", lambda *a, **k: pytest.fail("No model needed"))
    view = read(client, wid, "save_task")
    assert view["readiness"] == "ready" and view["authorization"] == "allowed"
    assert view["scope"] == {"workspace_id": wid} and view["preflight_kind"] is None
    assert view["schema_version"] == 1 and view["supported"] is True
    assert (datetime.fromisoformat(view["stale_after"]) - datetime.fromisoformat(view["observed_at"])).total_seconds() == 30
    body = {"request_id": str(uuid4()), "title": "Review fixture", "expected_result": "A saved review summary"}
    assert client.post(f"/api/workspaces/{wid}/manual-tasks", json=body).status_code == 201
    assert client.patch(f"/api/workspaces/{wid}/lifecycle", json={
        "expected_version": 1, "status": "archived"}).status_code == 200
    reason(read(client, wid, "save_task"), "WORKSPACE_INACTIVE")
    assert client.post(f"/api/workspaces/{wid}/manual-tasks", json={**body, "request_id": str(uuid4())}).status_code == 409


@pytest.mark.parametrize("query", [
    {"action": "unknown"}, {"action": "save_task", "project_id": str(uuid4())},
    {"action": "save_task", "agent_id": str(uuid4())},
    {"action": "assistant_reply", "agent_id": "not-a-uuid"},
    {"action": "assistant_reply", "turn_id": str(uuid4())},
    {"action": "assistant_reply", "conversation_id": str(uuid4()), "agent_id": str(uuid4())},
    {"action": "plan_mission"}, {"action": "consult_specialist", "mission_id": str(uuid4())},
    {"action": "execute_task", "mission_id": str(uuid4()), "task_id": str(uuid4())},
    {"action": "execute_task", "mission_id": str(uuid4()), "task_id": str(uuid4()), "execution_kind": "remote"},
    {"action": "review_delivery", "delivery_id": str(uuid4())},
    {"action": "review_delivery", "delivery_id": str(uuid4()), "revision": 0},
    [("action", "save_task"), ("action", "assistant_reply")],
])
def test_scope_is_finite_and_does_not_reflect_invalid_inputs(local, query):
    client, _ = local
    wid = blank(client)
    response = client.get(f"/api/workspaces/{wid}/action-readiness", params=query)
    assert response.status_code == 422, response.text
    assert response.json() == {"detail": {"code": "INVALID_READINESS_SCOPE"}}
    assert response.headers["cache-control"] == "no-store"


def test_role_denial_is_not_a_configuration_disclosure(secured, monkeypatch):
    client, _, token, _ = secured
    wid = workspace(client, token)
    admin = {"Authorization": "Bearer " + token()}
    agent = client.post(f"/api/workspaces/{wid}/organization/agents", headers=admin,
                        json={"name": "Assistant", "role": "Assistant"}).json()["id"]
    monkeypatch.setattr(readiness_module, "admission_for_agent", lambda *a, **k: pytest.fail("Denied action inspected model"))
    for role in ("viewer", "reviewer"):
        grant(client, token, wid, role, role)
        response = client.get(f"/api/workspaces/{wid}/action-readiness",
            headers={"Authorization": "Bearer " + token(role)},
            params={"action": "assistant_reply", "agent_id": agent})
        assert response.status_code == 200, response.text
        view = response.json()
        assert view["authorization"] == "denied" and view["readiness"] == "blocked"
        assert view["checks"] == [{"code": "ACTION_NOT_ALLOWED", "status": "blocked",
            "label_key": "readiness.action_not_allowed", "remediation": {"kind": "ask_admin"}}]


def test_private_conversation_and_workspace_boundaries(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, "Other fixture")
    admin = {"Authorization": "Bearer " + token()}
    grant(client, token, wid, "editor", "editor")
    editor = {"Authorization": "Bearer " + token("editor")}
    conv = client.post(f"/api/workspaces/{wid}/conversations", headers=admin,
        json={"request_id": str(uuid4()), "title": "Private fixture"}).json()["id"]
    route = f"/api/workspaces/{wid}/action-readiness"
    assert client.get(route, headers=editor, params={"action": "assistant_reply", "conversation_id": conv}).status_code == 404
    assert client.get(f"/api/workspaces/{other}/action-readiness", headers=editor,
                      params={"action": "save_task"}).status_code == 403
    own = client.post(f"/api/workspaces/{wid}/conversations", headers=editor,
        json={"request_id": str(uuid4()), "title": "Own fixture"}).json()["id"]
    response = client.get(route, headers=editor, params={"action": "assistant_reply", "conversation_id": own})
    assert response.status_code == 200
    reason(response.json(), "AGENT_REQUIRED")


def test_editor_can_read_own_ready_action_without_administrator_details(secured, master_key):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, "editor", "editor")
    client.headers["Authorization"] = "Bearer " + token()
    _, aid, _ = configured(client, wid=wid)
    client.headers["Authorization"] = "Bearer " + token("editor")
    conv, _, turn, _ = prepared_turn(client, wid, aid)
    view = read(client, wid, "assistant_reply", conversation_id=conv["id"], turn_id=turn["id"])
    assert view["readiness"] == "ready" and view["authorization"] == "allowed"
    for private in ("microusd", "microcredits", "max_reservation", "models.example", "test-secret-123", "model_id"):
        assert private not in str(view)


def test_foreign_agent_mission_turn_and_grant_are_not_readiness_targets(local, master_key):
    client, _ = local
    wid, aid, _ = configured(client)
    other = blank(client)
    foreign_agent = client.post(f"/api/workspaces/{other}/organization/agents",
        json={"name": "Foreign", "role": "Assistant"}).json()["id"]
    mission = client.post(f"/api/workspaces/{other}/missions", json={"objective": "Review other fixture"}).json()["id"]
    conv, _, _, _ = prepared_turn(client, wid, aid)
    _, _, other_turn, _ = prepared_turn(client, wid, aid)
    foreign_grant = client.post(f"/api/workspaces/{other}/organization/agents/{foreign_agent}/tool-grants",
                                json=grant_body()).json()["id"]
    for params in (
        {"action": "assistant_reply", "agent_id": foreign_agent},
        {"action": "plan_mission", "mission_id": mission, "agent_id": aid},
        {"action": "assistant_reply", "conversation_id": conv["id"], "turn_id": other_turn["id"]},
        {"action": "assistant_reply", "conversation_id": conv["id"], "tool_grant_id": foreign_grant},
    ):
        response = client.get(f"/api/workspaces/{wid}/action-readiness", params=params)
        assert response.status_code == 404, response.text
        assert response.headers["cache-control"] == "no-store"


def test_assistant_setup_does_not_create_a_request_and_uses_saved_agent(local, master_key):
    client, factory = local
    wid = blank(client)
    reason(read(client, wid, "assistant_reply"), "AGENT_REQUIRED")
    aid = client.post(f"/api/workspaces/{wid}/organization/agents", json={
        "name": "Assistant", "role": "Assistant"}).json()["id"]
    reason(read(client, wid, "assistant_reply", agent_id=aid), "MODEL_SETUP_REQUIRED")
    configured(client, wid=wid, agent=aid)
    for scope in ({}, {"agent_id": aid}):
        view = read(client, wid, "assistant_reply", **scope)
        assert view["readiness"] == "unknown" and view["authorization"] == "unknown"
        assert view["scope"]["agent_id"] == aid
        reason(view, "REQUEST_SCOPE_REQUIRED", "unknown")
    with factory() as session:
        assert session.scalar(select(ConversationRow).where(ConversationRow.workspace_id == wid)) is None
    conv, _, turn, _ = prepared_turn(client, wid, aid)
    assert read(client, wid, "assistant_reply", conversation_id=conv["id"])["readiness"] == "unknown"
    exact = read(client, wid, "assistant_reply", conversation_id=conv["id"], turn_id=turn["id"])
    assert exact["readiness"] == "ready" and exact["scope"]["agent_id"] == aid


@pytest.mark.parametrize("missing, expected", [
    ("capacity", "CAPACITY_NOT_CONFIGURED"), ("price", "PRICE_NOT_CONFIGURED"),
    ("budget", "BUDGET_NOT_CONFIGURED"), ("exhausted", "BUDGET_EXCEEDED"),
])
def test_model_setup_reasons_are_safe_and_distinct(local, master_key, missing, expected):
    client, factory = local
    wid, aid, _ = configured(client)
    with factory.begin() as session:
        if missing in {"capacity", "price"}:
            kind = ModelCapacityRevisionRow if missing == "capacity" else ModelPriceRevisionRow
            session.delete(session.scalar(select(kind).where(kind.workspace_id == wid)))
        elif missing == "budget":
            session.delete(session.get(ModelBudgetRow, wid))
        else:
            session.get(ModelBudgetRow, wid).limit_microusd = 1
    view = read(client, wid, "assistant_reply", agent_id=aid)
    reason(view, expected)
    assert view["readiness"] == "blocked"
    assert "test-secret-123" not in str(view) and "models.example" not in str(view)
    assert "microusd" not in str(view) and "reservation" not in str(view)


def test_saved_turn_unknown_and_unresolved_history_never_looks_ready(local, master_key):
    client, factory = local
    wid, aid, _ = configured(client)
    conv, _, turn, _ = prepared_turn(client, wid, aid)
    with factory.begin() as session:
        session.get(ConversationTurnRow, turn["id"]).state = "unknown"
    reason(read(client, wid, "assistant_reply", conversation_id=conv["id"], turn_id=turn["id"]), "OUTCOME_UNKNOWN")
    _, second, _ = add_message_turn(client, wid, conv["id"], "Continue the fixture")
    view = read(client, wid, "assistant_reply", conversation_id=conv["id"], turn_id=second["id"])
    reason(view, "EXACT_PREFLIGHT_REQUIRED")
    assert view["readiness"] == "blocked"


def test_project_membership_is_rechecked_for_query_scope_and_real_start(local, master_key):
    client, _ = local
    wid, aid, _ = configured(client)
    root = f"/api/workspaces/{wid}"
    project, project_api = enroll(client, root, "Execution fixture")
    path, turn, conv = thread(client, root, aid, project)
    view = read(client, wid, "assistant_reply", conversation_id=conv, turn_id=turn)
    assert view["readiness"] == "ready" and view["scope"]["project_id"] == project
    confirmation = start_body(client.get(path + "/readiness").json())
    assert client.put(project_api + "/executors/local-operator", json={
        "expected_version": 1, "enabled": False}).status_code == 200
    assert client.get(root + "/action-readiness", params={
        "action": "assistant_reply", "conversation_id": conv, "turn_id": turn}).status_code == 404
    assert client.post(f"{path}/turns/{turn}/start", json=confirmation).status_code == 404


def test_assistant_background_project_does_not_become_execution_scope(local, master_key):
    client, _ = local
    wid, aid, _ = configured(client)
    root = f"/api/workspaces/{wid}"
    project = client.post(root + "/projects", json={"request_id": str(uuid4()), "name": "Background fixture"}).json()["id"]
    request = client.post(root + "/assistant/requests", json={"request_id": str(uuid4()),
        "content": "Summarize the fixture work", "context_project_id": project})
    assert request.status_code == 201, request.text
    body = request.json()
    view = read(client, wid, "assistant_reply", conversation_id=body["conversation"]["id"], turn_id=body["turn"]["id"])
    assert view["readiness"] == "ready" and view["scope"]["agent_id"] == aid
    assert "project_id" not in view["scope"]


@pytest.mark.parametrize("changed", ["model", "price", "grant"])
def test_readiness_never_authorizes_a_stale_start(local, master_key, changed):
    client, _ = local
    wid, aid, model_path = configured(client)
    conv, turns, turn, _ = prepared_turn(client, wid, aid)
    grant_id = None
    grant_path = f"/api/workspaces/{wid}/organization/agents/{aid}/tool-grants"
    if changed == "grant":
        grant_id = client.post(grant_path, json=grant_body()).json()["id"]
    scope = {"conversation_id": conv["id"], "turn_id": turn["id"]}
    if grant_id:
        scope["tool_grant_id"] = grant_id
    assert read(client, wid, "assistant_reply", **scope)["readiness"] == "ready"
    params = {"tool_grant_id": grant_id} if grant_id else {}
    quote = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness", params=params).json()
    confirmation = start_body(quote)
    if changed == "model":
        response = client.post(model_path + "/disable", json={"expected_version": 1, "expected_connection_version": 1})
    elif changed == "price":
        response = client.put(model_path + "/pricing", json={"expected_revision": 1,
            "expected_connection_version": 1, "expected_model_version": 1,
            "input_microusd_per_million": 2000, "output_microusd_per_million": 2000})
    else:
        response = client.post(f"{grant_path}/{grant_id}/revoke", json={"expected_version": 1})
        confirmation.update(tool_grant_id=grant_id, confirm_workspace_read=True)
    assert response.status_code == 200, response.text
    started = client.post(f"{turns}/{turn['id']}/start", json=confirmation)
    assert started.status_code == 409, started.text


def test_reads_never_write_rows_reserve_or_invoke_execution(local, master_key, monkeypatch):
    client, factory = local
    wid, aid, _ = configured(client)
    conv, _, turn, _ = prepared_turn(client, wid, aid)
    mission = client.post(f"/api/workspaces/{wid}/missions", json={"objective": "Inspect the fixture inventory"}).json()["id"]
    def forbidden(*args, **kwargs):
        pytest.fail("Readiness performed an execution effect")
    monkeypatch.setattr("agentic_company.provider_egress.post_provider_json", forbidden)
    monkeypatch.setattr("agentic_company.provider_egress.get_provider_models_json", forbidden)
    monkeypatch.setattr("agentic_company.chat_run_preparation.prepare_priced_model_run", forbidden)
    monkeypatch.setattr("agentic_company.mission_plan_model.queue_model_turn", forbidden)
    monkeypatch.setattr("agentic_company.task_qa_bridge.queue_task_qa", forbidden)
    with factory() as session:
        engine = session.get_bind()
        before = {table.name: session.execute(select(table)).all() for table in Base.metadata.sorted_tables}
    writes = []
    def record(_conn, _cursor, statement, _parameters, _context, _executemany):
        if statement.lstrip().split(None, 1)[0].upper() in {"INSERT", "UPDATE", "DELETE"}:
            writes.append(statement)
    event.listen(engine, "before_cursor_execute", record)
    try:
        for _ in range(2):
            assert read(client, wid, "save_task")["readiness"] == "ready"
            assert read(client, wid, "assistant_reply", conversation_id=conv["id"], turn_id=turn["id"])["readiness"] == "ready"
            assert read(client, wid, "plan_mission", mission_id=mission, agent_id=aid)["readiness"] == "ready"
            assert read(client, wid, "review_delivery")["supported"] is False
    finally:
        event.remove(engine, "before_cursor_execute", record)
    assert writes == []
    with factory() as session:
        after = {table.name: session.execute(select(table)).all() for table in Base.metadata.sorted_tables}
    assert after == before


def test_mission_selection_eligibility_and_existing_quote_stay_authoritative(local, master_key):
    client, factory = local
    wid, aid, _ = configured(client)
    path = f"/api/workspaces/{wid}/missions"
    mission = client.post(path, json={"objective": "Plan a fixture document review"}).json()["id"]
    reason(read(client, wid, "plan_mission", mission_id=mission), "AGENT_REQUIRED")
    assert read(client, wid, "plan_mission", mission_id=mission, agent_id=aid)["readiness"] == "ready"
    assert client.get(f"{path}/{mission}/plan/readiness", params={"agent_id": aid}).status_code == 200
    with factory.begin() as session:
        session.get(MissionRow, mission).attempts = 3
    reason(read(client, wid, "plan_mission", mission_id=mission, agent_id=aid), "ATTEMPTS_EXHAUSTED")
    assert client.get(f"{path}/{mission}/plan/readiness", params={"agent_id": aid}).status_code == 409
    with factory.begin() as session:
        row = session.get(MissionRow, mission)
        row.attempts, row.proposal_json = 0, "{}"
    reason(read(client, wid, "plan_mission", mission_id=mission, agent_id=aid), "PLAN_REVIEW_REQUIRED")


def test_mission_project_access_and_unknown_model_outcome_are_not_replanned(local, master_key):
    client, factory = local
    wid, aid, _ = configured(client)
    root = f"/api/workspaces/{wid}"
    mid = client.post(root + "/missions", json={"objective": "Plan the fixture review"}).json()["id"]
    project, project_api = enroll(client, root, "Planning fixture")
    with factory.begin() as session:
        session.add(ProjectMissionLinkRow(workspace_id=wid, mission_id=mid, project_id=project))
    view = read(client, wid, "plan_mission", mission_id=mid, agent_id=aid)
    assert view["readiness"] == "ready" and view["scope"]["project_id"] == project
    assert client.put(project_api + "/executors/local-operator", json={
        "expected_version": 1, "enabled": False}).status_code == 200
    reason(read(client, wid, "plan_mission", mission_id=mid, agent_id=aid), "PROJECT_EXECUTION_UNAVAILABLE")
    assert client.put(project_api + "/executors/local-operator", json={
        "expected_version": 2, "enabled": True}).status_code == 200
    path = f"{root}/missions/{mid}/plan"
    quote = client.get(path + "/readiness", params={"agent_id": aid}).json()
    assert client.post(path, json={**quote, "request_key": str(uuid4())}).status_code == 202
    with factory.begin() as session:
        link = session.scalar(select(MissionPlanModelRunRow).where(MissionPlanModelRunRow.mission_id == mid))
        session.get(ModelRunRow, link.run_id).state = "unknown"
        session.get(ConversationTurnRow, link.turn_id).state = "unknown"
        session.get(MissionRow, mid).state = "blocked"
    reason(read(client, wid, "plan_mission", mission_id=mid, agent_id=aid), "OUTCOME_UNKNOWN")
    assert client.get(path + "/readiness", params={"agent_id": aid}).status_code == 409


def test_task_families_dependencies_and_consultation_unknown_are_truthful(tmp_path, master_key, monkeypatch):
    client, engine, factory, wid, mid, tasks, org = task_setup(tmp_path)
    try:
        approve(client, tasks)
        owner, specialist = task_agent(client, org, "Owner"), task_agent(client, org, "Specialist")
        configured(client, wid=wid, agent=specialist)
        task = new(client, tasks, "inspect-fixture", owner)
        assert task["readiness"] == "ready_to_start"
        scope = {"mission_id": mid, "task_id": task["id"]}
        view = read(client, wid, "execute_task", **scope, execution_kind="advisory")
        assert view["supported"] is True and view["readiness"] == "unknown"
        assert view["preflight_kind"] == "task_dispatch"
        other_mission = client.post(f"/api/workspaces/{wid}/missions", json={"objective": "Another fixture"}).json()["id"]
        assert client.get(f"/api/workspaces/{wid}/action-readiness", params={"action": "execute_task",
            "mission_id": other_mission, "task_id": task["id"], "execution_kind": "advisory"}).status_code == 404
        dependent = new(client, tasks, "wait-for-fixture", owner, [task["id"]])
        reason(read(client, wid, "execute_task", mission_id=mid, task_id=dependent["id"],
                    execution_kind="advisory"), "TASK_DEPENDENCIES_PENDING")
        started = start_task(client, tasks, task)
        assert started.status_code == 200, started.text
        task = started.json()
        reason(read(client, wid, "consult_specialist", **scope), "AGENT_REQUIRED")
        reason(read(client, wid, "consult_specialist", **scope, agent_id=owner), "AGENT_UNAVAILABLE")
        assert read(client, wid, "consult_specialist", **scope, agent_id=specialist)["readiness"] == "ready"
        assert read(client, wid, "execute_task", **scope, execution_kind="code")["readiness"] == "unknown"
        monkeypatch.delenv("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA", raising=False)
        reason(read(client, wid, "execute_task", **scope, execution_kind="functional_qa"), "EXACT_PREFLIGHT_REQUIRED")
        monkeypatch.setenv("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA", "true")
        reason(read(client, wid, "execute_task", **scope, execution_kind="functional_qa"), "EXACT_PREFLIGHT_REQUIRED")
        requested = client.post(f"{tasks}/{task['id']}/consult", json={
            "expected_version": task["version"], "request_key": str(uuid4()), "to_agent_id": specialist,
            "purpose": "Inspect the fixture sources", "expected_result": "A bounded fixture summary"})
        assert requested.status_code == 202, requested.text
        with factory.begin() as session:
            row = session.scalar(select(MissionTaskConsultationRow).where(MissionTaskConsultationRow.task_id == task["id"]))
            row.state, row.error_code = "failed", "CONSULTATION_OUTCOME_UNKNOWN"
        reason(read(client, wid, "consult_specialist", **scope, agent_id=specialist), "OUTCOME_UNKNOWN")
    finally:
        close(client, engine)


def test_task_families_do_not_inherit_other_families_admission_rules(tmp_path, master_key):
    client, engine, factory, wid, mid, tasks, org = task_setup(tmp_path)
    try:
        approve(client, tasks)
        owner, specialist = task_agent(client, org, "Owner"), task_agent(client, org, "Specialist")
        configured(client, wid=wid, agent=specialist)
        unassigned = new(client, tasks, "unassigned-fixture")
        view = read(client, wid, "execute_task", mission_id=mid, task_id=unassigned["id"], execution_kind="advisory")
        assert view["readiness"] == "unknown"
        assert all(item["code"] != "AGENT_REQUIRED" for item in view["checks"])
        task = new(client, tasks, "active-fixture", owner)
        with factory.begin() as session:
            session.get(AgentProfileRow, owner).capabilities_json = '["research"]'
            session.get(MissionTaskRow, task["id"]).required_capabilities_json = '["research"]'
        started = start_task(client, tasks, task)
        assert started.status_code == 200, started.text
        task = started.json()
        # Snapshot changes after start do not add new consultation/development policy.
        with factory.begin() as session:
            session.get(AgentProfileRow, owner).capabilities_json = '[]'
            session.add(MissionTaskDependencyRow(workspace_id=wid, mission_id=mid,
                task_id=task["id"], prerequisite_id=unassigned["id"]))
        scope = {"mission_id": mid, "task_id": task["id"]}
        assert read(client, wid, "consult_specialist", **scope, agent_id=specialist)["readiness"] == "ready"
        assert read(client, wid, "execute_task", **scope, execution_kind="code")["readiness"] == "unknown"
        requested = client.post(f"{tasks}/{task['id']}/consult", json={
            "expected_version": task["version"], "request_key": str(uuid4()), "to_agent_id": specialist,
            "purpose": "Inspect the active fixture", "expected_result": "A bounded advisory result"})
        assert requested.status_code == 202, requested.text
    finally:
        close(client, engine)


@pytest.mark.parametrize("blocker", ["integrity", "capacity"])
def test_active_prompt_skill_failures_are_detected_before_chat_and_plan(local, master_key, blocker):
    client, factory = local
    wid, aid, model_path = configured(client)
    root = f"/api/workspaces/{wid}"
    revisions = configure_skills(client, root, aid)
    conv, turns, turn, _ = prepared_turn(client, wid, aid)
    mid = client.post(root + "/missions", json={"objective": "Plan the fixture review"}).json()["id"]
    if blocker == "integrity":
        with factory.begin() as session:
            for scope in ("conversation", "planning"):
                session.get(SkillRevisionRow, revisions[scope]["id"]).content_sha256 = "0" * 64
    else:
        # Valid, evaluated, activated guidance can still exceed this model's capacity.
        for scope in ("conversation", "planning"):
            definition = {**revisions[scope]["manifest"], "instructions": "Use only the fixture evidence. " + "x" * 3900}
            created = propose(client, root + "/skills", definition, version=1)
            assert created.status_code == 201, created.text
            revision = created.json()
            assert evaluate(client, root + "/skills", revision).is_success
            assert activate(client, root + "/skills", revision, generation=1).is_success
        assert client.put(model_path + "/capacity", json={"expected_revision": 1,
            "expected_connection_version": 1, "expected_model_version": 1,
            "context_tokens": 4000, "output_tokens": 1024, "source_kind": "operator_contract"}).status_code == 200
    chat = read(client, wid, "assistant_reply", conversation_id=conv["id"], turn_id=turn["id"])
    plan = read(client, wid, "plan_mission", mission_id=mid, agent_id=aid)
    reason(chat, "EXACT_PREFLIGHT_REQUIRED")
    reason(plan, "EXACT_PREFLIGHT_REQUIRED")
    for view, route in ((chat, "conversation"), (plan, "mission_plan")):
        blocked = next(item for item in view["checks"] if item["code"] == "EXACT_PREFLIGHT_REQUIRED")
        assert blocked["remediation"] == {"kind": "open_route", "route_key": route, "scope": view["scope"]}
    quote = client.get(f"{root}/conversations/{conv['id']}/readiness").json()
    assert client.post(f"{turns}/{turn['id']}/start", json=start_body(quote)).status_code in {409, 413}
    plan_path = f"{root}/missions/{mid}/plan"
    quote = client.get(plan_path + "/readiness", params={"agent_id": aid})
    if blocker == "capacity":
        assert quote.status_code == 413, quote.text
        assert quote.json()["detail"] == "Plan inputs exceed model context capacity"
        return
    assert quote.status_code == 200, quote.text
    assert client.post(plan_path, json={**quote.json(), "request_key": str(uuid4())}).status_code in {409, 413}


def test_document_review_remains_explicitly_unsupported(local):
    client, _ = local
    wid = blank(client)
    for scope in ({}, {"delivery_id": str(uuid4()), "revision": 1}):
        view = read(client, wid, "review_delivery", **scope)
        assert view["supported"] is False and view["readiness"] == "unknown"
        assert view["authorization"] == "unknown" and view["scope"] == {"workspace_id": wid}
        reason(view, "CAPABILITY_NOT_IMPLEMENTED", "unknown")


def test_unrecognized_internal_failure_never_becomes_ready_or_raw_text(local, master_key, monkeypatch):
    client, _ = local
    wid, aid, _ = configured(client)
    def fail(*args, **kwargs):
        raise ModelRunError("INTERNAL_PRIVATE_DETAIL")
    monkeypatch.setattr(readiness_module, "admission_for_agent", fail)
    view = read(client, wid, "assistant_reply", agent_id=aid)
    assert view["readiness"] == "unknown"
    reason(view, "EXACT_PREFLIGHT_REQUIRED", "unknown")
    assert "INTERNAL_PRIVATE_DETAIL" not in str(view)
    unknown = next(item for item in view["checks"] if item["code"] == "EXACT_PREFLIGHT_REQUIRED")
    assert unknown["remediation"] == {"kind": "open_route", "route_key": "conversation", "scope": view["scope"]}
