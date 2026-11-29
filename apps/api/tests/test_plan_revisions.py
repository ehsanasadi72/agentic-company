"""A saved answer must reach a fresh plan; old plans stay readable and unapproved."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Barrier
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event

from agentic_company.db import MissionApprovalRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.migration_check import verify_schema
from agentic_company.mission_worker import claim_job, finalize_job, process_one, recover_expired
from test_missions import proposal, workspace_and_mission
from test_security import grant, secured, signing_key, workspace  # noqa: F401
from test_task_parent_scope_fk import database  # noqa: F401


def prepared(tmp_path):
    url = f"sqlite:///{tmp_path / 'revisions.db'}"
    app = create_app(url)
    return url, app


def initial_plan(client, factory):
    wid, base, mid = workspace_and_mission(client)
    assert client.post(f"{base}/{mid}/plan").status_code == 202
    assert process_one(factory, "unused", runner=lambda *_: proposal().model_dump())
    source = client.get(f"{base}/{mid}").json()["proposal"]
    sha = client.get(f"{base}/{mid}/questions").json()["plan_sha256"]
    return wid, base, mid, source, sha


def test_answer_is_pinned_into_fresh_plan_and_old_snapshot_survives(tmp_path):
    url, app = prepared(tmp_path)
    engine, factory = make_session_factory(url)
    with TestClient(app) as client:
        wid, base, mid, source, sha = initial_plan(client, factory)
        question_url = f"{base}/{mid}/questions"
        assert client.put(question_url, json={"plan_sha256": sha, "question_index": 0,
            "expected_version": 0, "answer": "Use disposable staging only"}).status_code == 200
        body = {"request_id": str(uuid4()), "source_plan_sha256": sha}
        revisions = f"{base}/{mid}/plan/revisions"
        queued = client.post(revisions, json=body)
        assert queued.status_code == 202 and queued.json()["state"] == "queued"
        assert client.post(revisions, json=body).json()["state"] == "queued"
        assert client.post(f"{base}/{mid}/approve").status_code == 409
        calls = []
        changed = proposal().model_copy(update={"summary": "Investigate checkout only on disposable staging, then review the evidence."})
        assert process_one(factory, url, runner=lambda mission_id, objective, name: (
            calls.append((mission_id, json.loads(objective), name)) or changed.model_dump()))
        assert calls[0][0] == mid and calls[0][1]["objective"] == "Investigate a broken WooCommerce checkout"
        assert calls[0][1]["human_clarifications"][0]["answer"] == "Use disposable staging only"
        assert calls[0][1]["prior_plan"] == source
        current = client.get(f"{base}/{mid}").json()
        assert current["state"] == "proposed" and current["proposal"]["summary"] == changed.summary
        history = client.get(revisions).json()["items"]
        assert len(history) == 1 and history[0]["state"] == "completed"
        assert history[0]["source"] == source and history[0]["result"] == current["proposal"]
        assert history[0]["source_plan_sha256"] == sha
        assert history[0]["result_plan_sha256"] == hashlib.sha256(changed.model_dump_json().encode()).hexdigest()
        assert current["plan_sha256"] == history[0]["result_plan_sha256"]
        assert client.get(question_url).json()["questions"][0]["revisions"] == []
        assert client.post(revisions, json={**body, "request_id": str(uuid4())}).status_code == 409
        assert client.post(f"{base}/{mid}/approve", json={"expected_plan_sha256": sha}).status_code == 409
        assert client.get(f"{base}/{mid}").json()["state"] == "proposed"
        with factory() as session:
            assert session.get(MissionApprovalRow, mid) is None
        expected = {"expected_plan_sha256": current["plan_sha256"]}
        approved = client.post(f"{base}/{mid}/approve", json=expected)
        assert approved.status_code == 200 and approved.json()["plan_sha256"] == current["plan_sha256"]
        assert client.post(f"{base}/{mid}/approve", json=expected).json() == approved.json()
        assert client.post(f"{base}/{mid}/approve", json={"expected_plan_sha256": sha}).status_code == 409
        assert client.post(revisions, json={"request_id": str(uuid4()),
            "source_plan_sha256": history[0]["result_plan_sha256"]}).status_code == 409
        other = client.post("/api/workspaces", json={"name": "Other Workspace", "blueprint_id": "blank"}).json()["id"]
        assert client.get(f"/api/workspaces/{other}/missions/{mid}/plan/revisions").status_code == 404
        assert client.post(f"/api/workspaces/{other}/missions/{mid}/plan/revisions", json=body).status_code == 404
    engine.dispose()


def test_approval_and_revision_cannot_both_commit(database, monkeypatch):
    command.upgrade(database.config, "head")
    monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
    url = database.engine.url.render_as_string(hide_password=False)
    app = create_app(url)
    engine, factory = make_session_factory(url)
    try:
        with TestClient(app) as client:
            _wid, base, mid, _, sha = initial_plan(client, factory)
            path = f"{base}/{mid}"
            assert client.put(path + "/questions", json={"plan_sha256": sha, "question_index": 0,
                "expected_version": 0, "answer": "Use staging"}).status_code == 200
            before_transition = Barrier(2, timeout=12)

            def meet_before_writing(_conn, _cursor, statement, _parameters, _context, _many):
                if statement.startswith("UPDATE missions SET"):
                    before_transition.wait()

            route_engine = app.state.security.factory.kw["bind"]
            event.listen(route_engine, "before_cursor_execute", meet_before_writing)
            try:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    approval = pool.submit(client.post, path + "/approve", json={"expected_plan_sha256": sha})
                    revision = pool.submit(client.post, path + "/plan/revisions",
                                           json={"request_id": str(uuid4()), "source_plan_sha256": sha})
                    result = approval.result().status_code, revision.result().status_code
            finally:
                event.remove(route_engine, "before_cursor_execute", meet_before_writing)

            assert result in {(200, 409), (409, 202)}
            current = client.get(path).json()
            history = client.get(path + "/plan/revisions").json()["items"]
            with factory() as session:
                receipt = session.get(MissionApprovalRow, mid)
                if result == (200, 409):
                    assert current["state"] == "approved" and not history and receipt.plan_sha256 == sha
                else:
                    assert current["state"] == "queued" and len(history) == 1 and receipt is None
    finally:
        engine.dispose()


def test_revision_failure_keeps_old_plan_and_never_approves_it(tmp_path):
    url, app = prepared(tmp_path)
    engine, factory = make_session_factory(url)
    with TestClient(app) as client:
        _wid, base, mid, source, sha = initial_plan(client, factory)
        revisions = f"{base}/{mid}/plan/revisions"
        assert client.post(revisions, json={"request_id": str(uuid4()), "source_plan_sha256": sha}).status_code == 409
        assert client.put(f"{base}/{mid}/questions", json={"plan_sha256": sha,
            "question_index": 0, "expected_version": 0, "answer": "Only staging"}).status_code == 200
        body = {"request_id": str(uuid4()), "source_plan_sha256": sha}
        assert client.post(revisions, json=body).status_code == 202
        assert process_one(factory, url, runner=lambda *_: {"summary": "invalid", "steps": [], "acceptance_criteria": []})
        current = client.get(f"{base}/{mid}").json()
        assert current["state"] == "revision_failed" and current["proposal"] == source
        assert client.post(f"{base}/{mid}/approve").status_code == 409
        assert client.get(revisions).json()["items"][0]["state"] == "failed"
        assert client.put(f"{base}/{mid}/questions", json={"plan_sha256": sha,
            "question_index": 0, "expected_version": 1, "answer": "Use a fresh disposable staging site"}).status_code == 200
        assert client.post(revisions, json={**body, "request_id": str(uuid4())}).status_code == 202
    engine.dispose()


def test_interrupted_revision_does_not_accept_stale_planner_result(tmp_path):
    url, app = prepared(tmp_path)
    engine, factory = make_session_factory(url)
    with TestClient(app) as client:
        _wid, base, mid, source, sha = initial_plan(client, factory)
        assert client.put(f"{base}/{mid}/questions", json={"plan_sha256": sha,
            "question_index": 0, "expected_version": 0, "answer": "Use staging"}).status_code == 200
        revisions = f"{base}/{mid}/plan/revisions"
        assert client.post(revisions, json={"request_id": str(uuid4()),
            "source_plan_sha256": sha}).status_code == 202
        now = datetime.now(timezone.utc)
        claim = claim_job(factory, now=now)
        assert claim and claim[0] == mid and claim[5].endswith(":revision:2")
        assert recover_expired(factory, now=now + timedelta(seconds=121)) == 1
        assert not finalize_job(factory, mid, claim[1], proposal=proposal())
        current = client.get(f"{base}/{mid}").json()
        assert current["state"] == "interrupted" and current["proposal"] == source
        assert client.get(revisions).json()["items"][0]["state"] == "interrupted"
        assert client.post(f"{base}/{mid}/plan").status_code == 409
        assert client.post(revisions, json={"request_id": str(uuid4()),
            "source_plan_sha256": sha}).status_code == 202
    engine.dispose()


def test_revision_route_requires_editor(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, "viewer", "viewer")
    path = f"/api/workspaces/{wid}/missions/{uuid4()}/plan/revisions"
    headers = {"Authorization": "Bearer " + token("viewer")}
    assert client.post(path, headers=headers,
        json={"request_id": str(uuid4()), "source_plan_sha256": "0" * 64}).status_code == 403


def test_plan_revision_migration_round_trip_on_empty_db(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "scoped_read_tools")
    command.upgrade(config, "head")
    engine = create_engine(url)
    verify_schema(engine)
    command.downgrade(config, "scoped_read_tools")
    command.upgrade(config, "head")
    verify_schema(engine)
    engine.dispose()
