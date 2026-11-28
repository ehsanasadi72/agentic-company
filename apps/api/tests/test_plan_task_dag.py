"""Approved structured plans materialize a bounded DAG with enforced capabilities."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect

from agentic_company.db import MissionRow, MissionTaskRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.migration_check import verify_schema
from agentic_company.mission_graph import PlanDraft, PlanTask
from test_mission_tasks import approve, close, setup


def structured_plan():
    return PlanDraft(summary="Investigate and improve a bounded checkout flow with review.",
        steps=["Investigate two independent inputs", "Review combined evidence"],
        acceptance_criteria=["Both sources are checked before the final review"],
        tasks=[
            PlanTask(key="research-api", title="Research API behavior",
                deliverable="Record the observed API contract and evidence.",
                required_capabilities=["research"], depends_on=[]),
            PlanTask(key="review-theme", title="Review theme behavior",
                deliverable="Record the theme behavior and relevant evidence.",
                required_capabilities=["coding"], depends_on=[]),
            PlanTask(key="combine-review", title="Combine independent findings",
                deliverable="Review both findings and write one bounded conclusion.",
                required_capabilities=["research", "coding"],
                depends_on=["research-api", "review-theme"]),
        ])


def test_structured_plan_materializes_parallel_roots_and_join_without_reordering(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        with factory.begin() as session:
            session.get(MissionRow, mid).proposal_json = structured_plan().model_dump_json()
        approve(client, url)
        result = client.post(url + "/from-plan", json={"confirm": True})
        assert result.status_code == 201, result.text
        rows = result.json()
        assert [row["task_key"] for row in rows] == [
            "research-api", "review-theme", "combine-review"]
        assert rows[0]["prerequisite_ids"] == rows[1]["prerequisite_ids"] == []
        assert set(rows[2]["prerequisite_ids"]) == {rows[0]["id"], rows[1]["id"]}
        assert rows[2]["required_capabilities"] == ["research", "coding"]
        replay = client.post(url + "/from-plan", json={"confirm": True})
        assert [row["id"] for row in replay.json()] == [row["id"] for row in rows]
        research = client.post(org + "/agents", json={"name": "Researcher", "role": "Researcher",
            "capabilities": ["research"]}).json()["id"]
        both = client.post(org + "/agents", json={"name": "Generalist", "role": "Generalist",
            "capabilities": ["research", "coding"]}).json()["id"]
        join = rows[2]
        assert client.post(f"{url}/{join['id']}/assign", json={
            "expected_version": 1, "agent_id": research}).status_code == 409
        assert client.post(f"{url}/{join['id']}/auto-assign", json={
            "expected_version": 1, "required_capabilities": ["research"]}).status_code == 409
        assigned = client.post(f"{url}/{join['id']}/auto-assign", json={
            "expected_version": 1, "required_capabilities": ["research", "coding"]})
        assert assigned.status_code == 200 and assigned.json()["owner_agent_id"] == both
        assert client.post(f"{url}/{join['id']}/start", json={"expected_version": 2}).status_code == 409
        assert client.post(f"{url}/{rows[0]['id']}/assign", json={
            "expected_version": 1, "agent_id": research}).status_code == 200
        profile = next(item for item in client.get(org + "/agents").json() if item["id"] == research)
        assert client.put(org + "/agents/" + research, json={"expected_version": profile["version"],
            "role": profile["role"], "capabilities": []}).status_code == 200
        assert client.post(f"{url}/{rows[0]['id']}/start", json={"expected_version": 2}).status_code == 409
    finally:
        close(client, engine)


@pytest.mark.parametrize("tasks", [
    [{"key": "one", "depends_on": ["missing"]}],
    [{"key": "one", "depends_on": ["two"]}, {"key": "two", "depends_on": ["one"]}],
    [{"key": "one", "depends_on": []}, {"key": "one", "depends_on": []}],
])
def test_plan_task_graph_rejects_unknown_cycle_and_duplicate_keys(tasks):
    base = {"summary": "A bounded and reviewable structured plan.",
            "steps": ["Review an independent result"],
            "acceptance_criteria": ["A reviewer checks the bounded result"],
            "tasks": [{"key": item["key"], "title": "Review a bounded source",
                       "deliverable": "Record an independently reviewable result.",
                       "depends_on": item["depends_on"]} for item in tasks]}
    with pytest.raises(ValidationError):
        PlanDraft.model_validate(base)


def test_task_capabilities_survive_schema_upgrade_and_block_lossy_downgrade(tmp_path, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    url = f"sqlite:///{tmp_path / 'dag.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "mission_plan_revisions")
    command.upgrade(config, "head")
    engine = create_engine(url)
    verify_schema(engine)
    command.downgrade(config, "mission_plan_revisions")
    command.upgrade(config, "head")
    verify_schema(engine)
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "DAG migration", "blueprint_id": "blank"}).json()["id"]
        mid = client.post(f"/api/workspaces/{wid}/missions", json={
            "objective": "Review a bounded capability migration"}).json()["id"]
        scoped_engine, factory = make_session_factory(url)
        with factory.begin() as session:
            session.add(MissionTaskRow(workspace_id=wid, mission_id=mid, task_key="review-task",
                title="Review source", expected_result="Write a reviewable result.",
                required_capabilities_json='["research"]'))
        assert_legacy_and_current_downgrade_guards(
            config, 'mission_plan_task_dag', 'mission_plan_revisions', 'capability requirements')
        scoped_engine.dispose()
    assert 'required_capabilities_json' in {column['name'] for column in inspect(engine).get_columns('mission_tasks')}
    with engine.connect() as connection:
        assert connection.exec_driver_sql(
            "SELECT required_capabilities_json FROM mission_tasks WHERE task_key = 'review-task'"
        ).scalar() == '["research"]'
    engine.dispose()
