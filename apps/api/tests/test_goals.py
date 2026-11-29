"""Goals record targets and reported values without inventing verified progress."""
from pathlib import Path
import sqlite3
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text

from agentic_company.main import create_app
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def goal_payload(**changes):
    return {"request_id": str(uuid4()), "title": "Reduce return rate",
            "description": "Measure returns after delivery", "metric_name": "Return rate",
            "metric_unit": "percent", "baseline_value": "12.5000", "target_value": "9.25",
            "direction": "decrease", "horizon_on": "2027-03-31", **changes}


def test_goal_target_and_observations_are_scoped_idempotent_and_unverified(tmp_path):
    path = tmp_path / "goals.db"
    with TestClient(create_app(f"sqlite:///{path}")) as client:
        first = client.post("/api/workspaces", json={"name": "Research company", "blueprint_id": "blank"}).json()["id"]
        other = client.post("/api/workspaces", json={"name": "Other company", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{first}/goals"
        payload = goal_payload()
        created = client.post(base, json=payload)
        assert created.status_code == 201, created.text
        goal = created.json()
        assert goal["owner_is_current_user"] and goal["baseline_value"] == "12.5"
        assert goal["target_value"] == "9.25" and goal["status"] == "active"
        assert "progress" not in goal and "request_digest" not in goal
        assert client.post(base, json={**payload, "baseline_value": "12.5"}).json()["id"] == goal["id"]
        assert client.post(base, json={**payload, "target_value": "8"}).status_code == 409
        assert client.post(base, json=goal_payload(target_value="15")).status_code == 422
        assert client.post(base, json=goal_payload(baseline_value=12.5)).status_code == 422
        assert client.post(base, json=goal_payload(title="  ")).status_code == 422
        detail = base + "/" + goal["id"]
        assert client.get(f"/api/workspaces/{other}/goals/{goal['id']}").status_code == 404
        assert client.get(f"/api/workspaces/{other}/goals/{goal['id']}/observations").status_code == 404
        note = {"request_id": str(uuid4()), "measured_value": "11.75",
                "evidence_note": "Human report from a monthly returns extract"}
        observation = client.post(detail + "/observations", json=note)
        assert observation.status_code == 201, observation.text
        row = observation.json()
        assert row["verification"] == "unverified" and row["measured_value"] == "11.75"
        assert client.post(detail + "/observations", json=note).json()["id"] == row["id"]
        assert client.post(detail + "/observations", json={**note, "measured_value": "10"}).status_code == 409
        assert client.post(detail + "/observations", json={**note, "request_id": str(uuid4()),
            "measured_value": 11.75}).status_code == 422
        assert client.get(detail + "/observations").json()["items"][0]["id"] == row["id"]
        archived = client.put(detail + "/status", json={"expected_version": 1, "status": "archived"})
        assert archived.status_code == 200 and archived.json()["version"] == 2
        assert client.get(base).json()["items"] == []
        assert client.get(base, params={"include_archived": True}).json()["items"][0]["id"] == goal["id"]
        assert client.post(detail + "/observations", json=note).json()["id"] == row["id"]
        assert client.post(detail + "/observations", json={**note, "request_id": str(uuid4())}).status_code == 409
        assert client.put(detail + "/status", json={"expected_version": 1, "status": "active"}).status_code == 409
        assert client.put(detail + "/status", json={"expected_version": 2, "status": "active"}).status_code == 200
        assert client.get(detail + "/observations").json()["items"][0]["verification"] == "unverified"

    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO goal_observations (id, workspace_id, goal_id, request_key, "
                "request_digest, measured_value, evidence_note, recorded_by, created_at) VALUES "
                "(?, ?, ?, ?, ?, 11, ?, ?, CURRENT_TIMESTAMP)",
                (str(uuid4()), other, goal["id"], str(uuid4()), "a" * 64, "Cross scope", "local-operator"))
        connection.rollback()
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO workspace_goals (id, workspace_id, request_key, request_digest, "
                "owner_principal_id, title, description, metric_name, metric_unit, baseline_value, "
                "target_value, direction, horizon_on, status, version, created_at, updated_at) VALUES "
                "(?, ?, ?, ?, 'local-operator', 'Wrong target', '', 'Returns', 'percent', 12, 14, "
                "'decrease', '2027-03-31', 'active', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                (str(uuid4()), first, str(uuid4()), "a" * 64))


def test_goal_roles_and_owner_boundary(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, "reader", "viewer")
    grant(client, token, wid, "writer", "editor")
    admin = {"Authorization": "Bearer " + token("admin")}
    reader = {"Authorization": "Bearer " + token("reader")}
    writer = {"Authorization": "Bearer " + token("writer")}
    base = f"/api/workspaces/{wid}/goals"
    payload = goal_payload()
    assert client.post(base, headers=reader, json=payload).status_code == 403
    goal = client.post(base, headers=admin, json=payload).json()
    detail = base + "/" + goal["id"]
    assert client.get(detail, headers=reader).status_code == 200
    assert client.get(detail, headers=reader).json()["owner_is_current_user"] is False
    assert client.post(detail + "/observations", headers=reader, json={
        "request_id": str(uuid4()), "measured_value": "10", "evidence_note": "Observed returns"}).status_code == 403
    assert client.post(detail + "/observations", headers=writer, json={
        "request_id": str(uuid4()), "measured_value": "10", "evidence_note": "Observed returns"}).status_code == 201
    assert client.put(detail + "/status", headers=writer, json={
        "expected_version": 1, "status": "archived"}).status_code == 403
    assert client.put(detail + "/status", headers=admin, json={
        "expected_version": 1, "status": "archived"}).status_code == 200


def test_goal_and_observation_cursors_are_bounded(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'goal-pages.db'}")) as client:
        wid = client.post("/api/workspaces", json={
            "name": "Research company", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/goals"
        first = client.post(base, json=goal_payload()).json()
        second = client.post(base, json=goal_payload(title="Reduce delivery delay")).json()
        page = client.get(base, params={"limit": 1}).json()
        assert len(page["items"]) == 1 and page["next_cursor"]
        following = client.get(base, params={"limit": 1, "after": page["next_cursor"]}).json()
        assert len(following["items"]) == 1 and {page["items"][0]["id"], following["items"][0]["id"]} == {
            first["id"], second["id"]}
        detail = base + "/" + first["id"] + "/observations"
        for value in ("11.25", "10.75"):
            response = client.post(detail, json={"request_id": str(uuid4()),
                "measured_value": value, "evidence_note": "Human monthly report value"})
            assert response.status_code == 201
        observed = client.get(detail, params={"limit": 1}).json()
        assert len(observed["items"]) == 1 and observed["next_cursor"]
        assert observed["items"][0]["measured_value"] == "10.75"
        next_observed = client.get(detail, params={"limit": 1,
            "after": observed["next_cursor"]}).json()
        assert len(next_observed["items"]) == 1
        assert next_observed["items"][0]["measured_value"] == "11.25"
        assert next_observed["next_cursor"] is None
        assert client.get(detail, params={"limit": 101}).status_code == 422
        assert client.get(detail, params={"after": "not-a-cursor"}).status_code == 422
        assert client.get(detail + "?after=").status_code == 422
        assert client.get(base, params={"after": "not-a-uuid"}).status_code == 422


def test_goal_migration_refuses_data_bearing_downgrade(tmp_path, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    url = f"sqlite:///{tmp_path / 'goals-migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head")
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO workspaces "
                "(id, name, description, blueprint_id, created_at) VALUES "
                "('workspace-one', 'Company', '', 'blank', CURRENT_TIMESTAMP)"))
            connection.execute(text("INSERT INTO workspace_goals "
                "(id, workspace_id, request_key, request_digest, owner_principal_id, title, description, "
                "metric_name, metric_unit, baseline_value, target_value, direction, horizon_on, status, "
                "version, created_at, updated_at) VALUES ('goal-one', 'workspace-one', 'request-one', :digest, "
                "'owner-one', 'Reduce returns', '', 'Return rate', 'percent', 12, 9, 'decrease', "
                "'2027-03-31', 'active', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"), {'digest': 'a' * 64})
        assert_legacy_and_current_downgrade_guards(config, 'workspace_goals',
                                                  'project_work_links', 'Goals or observations exist')
        from alembic.script import ScriptDirectory
        with engine.connect() as connection:
            head = ScriptDirectory.from_config(config).get_current_head()
            assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == head
            assert connection.execute(text("SELECT COUNT(*) FROM workspace_goals")).scalar_one() == 1
    finally:
        engine.dispose()
