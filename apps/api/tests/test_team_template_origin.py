"""Team provenance is opt-in on migrated teams and durable on newly applied Teams."""
from uuid import uuid4

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import text

from migration_test_helpers import (
    assert_legacy_and_current_downgrade_guards, schema_signature, verify_team_template_boundary_schema,
)
from agentic_company.main import create_app
from agentic_company.migration_check import verify_schema
from test_organization import prepare_team_upgrade
from test_task_parent_scope_fk import database, seed as seed_parents  # noqa: F401

PARENT = "model_plan_scope_fk"
HEAD = "team_template_origin"


def test_team_origin_preserves_legacy_team_and_memberships(database, monkeypatch):
    command.upgrade(database.config, PARENT)
    parents = seed_parents(database.engine)
    wid, aid, tid = parents["workspace_a"], parents["agent_a"], str(uuid4())
    with database.engine.begin() as connection:
        connection.execute(text("INSERT INTO organization_teams (id,workspace_id,name,created_at) "
                                "VALUES (:tid,:wid,'Legacy team',CURRENT_TIMESTAMP)"), {"tid": tid, "wid": wid})
        connection.execute(text("INSERT INTO organization_memberships (id,workspace_id,team_id,agent_id) "
                                "VALUES (:id,:wid,:tid,:aid)"),
                           {"id": str(uuid4()), "wid": wid, "tid": tid, "aid": aid})
    old_schema = schema_signature(database.engine)
    command.upgrade(database.config, HEAD)
    table_count = verify_team_template_boundary_schema(database.engine, has_origin_column=True)
    command.downgrade(database.config, PARENT)
    assert schema_signature(database.engine) == old_schema
    assert verify_team_template_boundary_schema(database.engine) == table_count
    command.upgrade(database.config, "head")
    verify_schema(database.engine)

    monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
    url = database.engine.url.render_as_string(hide_password=False)
    with TestClient(create_app(url)) as client:
        legacy = client.get(f"/api/workspaces/{wid}/organization/teams").json()
        assert legacy == [{"id": tid, "name": "Legacy team", "workspace_id": wid, "member_ids": [aid]}]
        _, _, _, team, _ = prepare_team_upgrade(client)
        assert team["agent_ids"]
    guard = "team template provenance exists"
    assert_legacy_and_current_downgrade_guards(database.config, HEAD, PARENT, guard,
        current_reason="Cannot discard recorded immutable Agent profile history")
