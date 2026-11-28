"""The default selection is Workspace-scoped and only administrators can change it."""
from agentic_company.db import AgentProfileRow
from test_security import grant, secured, signing_key, workspace


def test_workspace_assistant_default_permissions_scope_and_revision(secured):
    client, app, token, _ = secured
    headers = lambda subject="admin": {"Authorization": "Bearer " + token(subject)}
    primary = workspace(client, token)
    secondary = workspace(client, token, "Separate workspace")
    route = f"/api/workspaces/{primary}/assistant/settings"
    grant(client, token, primary, "reader", "viewer")
    grant(client, token, primary, "editor", "editor")
    with app.state.security.factory.begin() as session:
        rows = [
            AgentProfileRow(workspace_id=primary, name="Assistant", role="Coordinator"),
            AgentProfileRow(workspace_id=primary, name="Paused", role="Coordinator", enabled=False),
            AgentProfileRow(workspace_id=secondary, name="Other", role="Coordinator"),
        ]
        session.add_all(rows)
        session.flush()
        own, disabled, foreign = (row.id for row in rows)
    assert client.get(route, headers=headers("reader")).json() == {"agent_id": None, "version": 0}
    assert client.get(route, headers=headers("outside")).status_code == 403
    for subject in ("reader", "editor"):
        response = client.put(route, headers=headers(subject), json={"agent_id": own, "expected_version": 0})
        assert response.status_code == 403, response.text
    for agent_id in (foreign, disabled):
        response = client.put(route, headers=headers(), json={"agent_id": agent_id, "expected_version": 0})
        assert response.status_code == 422, response.text
    payload = {"agent_id": own, "expected_version": 0}
    assert client.put(route, headers=headers(), json=payload).json() == {"agent_id": own, "version": 1}
    assert client.get(route, headers=headers("reader")).json() == {"agent_id": own, "version": 1}
    assert client.put(route, headers=headers(), json=payload).status_code == 409
    assert client.put(route, headers=headers(), json={"agent_id": None, "expected_version": 1}).json() == {
        "agent_id": None, "version": 2
    }
    assert client.put(route, headers=headers(), json={"agent_id": own, "expected_version": 1}).status_code == 409
    assert client.get(f"/api/workspaces/{secondary}/assistant/settings", headers=headers()).json() == {
        "agent_id": None, "version": 0
    }
