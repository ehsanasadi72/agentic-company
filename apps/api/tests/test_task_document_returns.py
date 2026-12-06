"""Verify explicit native Task attachment and current reviewed delegation returns."""

from contextlib import contextmanager
from hashlib import sha256
import os
from uuid import uuid4

import pytest
from sqlalchemy import select

from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.db import MissionRow, MissionTaskEventRow, make_session_factory
from agentic_company.mission_graph import PlanDraft
from agentic_company.oidc import SecuritySettings
from agentic_company.task_interaction_worker import process_one
from test_chat_execution_path import start_body
from test_chat_tool_dispatch import answer
from test_mission_tasks import agent, approve, close, new, setup, start
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_model_runs import setup as configure_model
from test_task_interactions import create_interaction, relate, reply
from test_security import grant, signing_key, workspace  # noqa: F401
from test_workspace_invitations import browser_member, oidc_workspace, parallel  # noqa: F401


@contextmanager
def worker_sessions(url, api_url):
    interaction_engine, interactions = make_session_factory(
        os.environ["AGENTIC_COMPANY_TEST_DB_INTERACTIONS_URL"] if api_url else url,
        expected_role="agentic_company_interactions" if api_url else None,
    )
    model_engine, models = make_session_factory(
        os.environ["AGENTIC_COMPANY_TEST_DB_MODEL_URL"] if api_url else url,
        expected_role="agentic_company_model_worker" if api_url else None,
    )
    try:
        yield interactions, models
    finally:
        interaction_engine.dispose()
        model_engine.dispose()


def prepare_delegation(client, author, factory, wid, tasks, org, interactions, models, settings):
    approve(client, tasks)
    lead = agent(client, org, "Lead")
    specialist = agent(client, org, "Specialist")
    relate(client, org, lead, specialist, "delegates_to")
    started = start(client, tasks, new(client, tasks, "parent-review", owner=lead))
    assert started.status_code == 200, started.text
    parent = started.json()
    created = create_interaction(client, tasks, parent, "delegate", specialist, "native-document-delegation")
    assert created.status_code == 202, created.text
    collaboration = created.json()["collaboration_id"]
    reply(client, org, collaboration, specialist)
    assert process_one(interactions)
    parent_url = f"{tasks}/{parent['id']}"
    link = client.get(parent_url + "/interactions").json()[0]
    child_url = f"{tasks}/{link['child_task_id']}"
    pending = client.get(child_url).json()
    started = start(client, tasks, pending)
    assert started.status_code == 200, started.text
    child = started.json()
    _, _, connections, provider, model = configure_model(client, wid=wid, agent=specialist)
    model_url = f"{connections}/{provider['id']}/models/{model['id']}"
    pins = {"expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1}
    assert client.put(model_url + "/pricing", json={**pins,
        "input_microusd_per_million": 1000, "output_microusd_per_million": 1000}).status_code == 200
    assert client.put(model_url + "/capacity", json={**pins, "context_tokens": 8192,
        "output_tokens": 128, "source_kind": "operator_contract"}).status_code == 200
    conv, turns, turn, _ = prepared_turn(author, wid, specialist)
    ready = author.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
    queued = author.post(f"{turns}/{turn['id']}/start", json=start_body(ready))
    assert queued.status_code == 202, queued.text
    run_id = queued.json()["run_id"]
    result = answer(model["model_id"])
    content = result["choices"][0]["message"]["content"]
    outcome = dispatch_reserved_chat_run(models, settings, wid, run_id, send=lambda *_args, **_kwargs: result)
    assert outcome.state == "completed", outcome
    return {
        "client": author, "factory": factory, "wid": wid, "child": child, "child_url": child_url,
        "parent_url": parent_url, "collaboration": collaboration, "run_id": run_id, "content": content,
        "documents": tasks.removesuffix("/tasks") + "/documents", "turn_id": turn["id"],
    }


@pytest.fixture
def delegation(tmp_path, master_key, monkeypatch):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    url = api_url or f"sqlite:///{tmp_path / 'execution.db'}"
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    client, engine, factory, wid, _, tasks, org = setup(tmp_path, database_url=url)
    try:
        with worker_sessions(url, api_url) as (interactions, models):
            yield prepare_delegation(client, client, factory, wid, tasks, org, interactions, models, SecuritySettings())
    finally:
        close(client, engine)


def attachment(fixture):
    return {
        "request_id": str(uuid4()), "task_id": fixture["child"]["id"],
        "expected_task_version": fixture["child"]["version"], "confirm_task_delivery": True,
        "turn_id": fixture["turn_id"], "expected_response_sha256": sha256(fixture["content"].encode()).hexdigest(),
        "title": "Recorded research answer", "filename": "research.md",
        "visibility": "workspace", "confirm_workspace_visibility": True,
    }


def review(client, url, document, decision="accepted"):
    return client.post(f"{url}/{document['id']}/reviews", json={
        "request_id": str(uuid4()), "expected_revision": document["revision"],
        "expected_sha256": document["content_sha256"], "expected_review_version": document["review_version"],
        "decision": decision,
    })


def test_current_settled_response_attaches_and_returns_exact_reviewed_bytes(delegation):
    client, documents, child = delegation["client"], delegation["documents"], delegation["child"]
    parent, content = delegation["parent_url"], delegation["content"]
    body = attachment(delegation)
    preview = client.get(f"{documents}/sources/{delegation['turn_id']}", params={
        "sha256": body["expected_response_sha256"], "task_id": child["id"], "expected_task_version": child["version"],
    })
    assert preview.status_code == 200 and preview.json()["content"] == content, preview.text

    def attach():
        return client.post(documents, json=body)

    first, replay = parallel(attach, attach)
    assert first.status_code == replay.status_code == 201, (first.text, replay.text)
    document = first.json()
    assert replay.json()["id"] == document["id"] and document["revision"] == 1
    assert client.get(document["content_url"]).content == content.encode()
    pin = document["source_refs"]["task_delivery"]
    assert pin["kind"] == "operator_attached_native_response"
    assert (pin["task_id"], pin["task_version"], pin["run_id"]) == (
        child["id"], child["version"], delegation["run_id"],
    )
    assert pin["attempt_start_event_id"] and pin["task_attempt"] == child["attempts"]
    assert client.get(parent).json()["waiting_for_delegated_child_ids"] == [child["id"]]
    parent_at_review = client.get(parent).json()
    path = f"{parent}/interactions/{delegation['collaboration']}/document-return"
    request = {
        "request_id": str(uuid4()), "output_id": document["id"], "expected_revision": document["revision"],
        "expected_sha256": document["content_sha256"], "expected_review_version": 1, "confirm": True,
        "parent_version": parent_at_review["version"], "child_version": child["version"],
    }

    assert client.post(path, json=request).status_code == 409
    reviewed = review(client, documents, document)
    assert reviewed.status_code == 201, reviewed.text
    for changes in ({"expected_sha256": "0" * 64}, {"parent_version": parent_at_review["version"] + 1},
                    {"child_version": child["version"] + 1}, {"output_id": str(uuid4())}):
        rejected = client.post(path, json={**request, **changes})
        assert rejected.status_code == 409, rejected.text

    def return_document():
        return client.post(path, json=request)

    first, replay = parallel(return_document, return_document)
    assert {first.status_code, replay.status_code} <= {201, 409}, (first.text, replay.text)
    receipts = [result.json() for result in (first, replay) if result.status_code == 201]
    assert receipts and all(receipt == receipts[0] for receipt in receipts)
    receipt = receipts[0]
    assert return_document().json() == receipt
    assert receipt["evidence_kind"] == "reviewed_document" and receipt["evidence_ref_id"] == document["id"]
    assert receipt["generation"] == 1
    assert client.post(path, json={**request, "request_id": str(uuid4())}).status_code == 409
    parent_after = client.get(parent).json()
    assert parent_after["waiting_for_delegated_child_ids"] == []
    assert parent_after["state"] == parent_at_review["state"] == "active"
    with delegation["factory"]() as session:
        events = session.scalars(select(MissionTaskEventRow).filter_by(
            task_id=parent_after["id"], event_kind="delegated_document_returned")).all()
        assert len(events) == 1 and events[0].evidence_sha256 == receipt["receipt_sha256"]


@pytest.mark.parametrize(("changes", "code"), [
    ({"confirm_task_delivery": False}, 422),
    ({"expected_task_version": 999}, 409),
    ({"expected_response_sha256": "0" * 64}, 409),
    ({"confirm_workspace_visibility": False}, 422),
])
def test_attachment_rejects_missing_consent_and_mismatched_response(delegation, changes, code):
    client, documents = delegation["client"], delegation["documents"]
    response = client.post(documents, json={**attachment(delegation), **changes})
    assert response.status_code == code, response.text
    assert client.get(documents, params={"task_id": delegation["child"]["id"]}).json()["items"] == []


def test_signed_browser_review_and_return_recheck_independent_membership(oidc_workspace, master_key):
    context = oidc_workspace
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    url = api_url or str(context.factory.kw["bind"].url)
    author_id = grant(context.admin, context.token, context.wid, "document-author", "editor")
    reviewer_id = grant(context.admin, context.token, context.wid, "document-reviewer", "reviewer")
    replacement_id = grant(context.admin, context.token, context.wid, "new-reviewer", "reviewer")
    other_wid = workspace(context.admin, context.token, "Outside Workspace")
    grant(context.admin, context.token, other_wid, "outside-reviewer", "reviewer")

    with (browser_member(context, "admin") as admin, browser_member(context, "document-author") as author,
          browser_member(context, "document-reviewer") as reviewer,
          browser_member(context, "new-reviewer") as replacement, browser_member(context, "outside-reviewer") as outside,
          worker_sessions(url, api_url) as (interactions, models)):
        mission = admin.post(context.url + "/missions", json={
            "objective": "Prepare a reviewed document for a delegated Task",
        })
        assert mission.status_code == 201, mission.text
        mid = mission.json()["id"]
        # Seed the planner's proposal, then use real UI endpoints for approval and delegation.
        with context.factory.begin() as session:
            row = session.get(MissionRow, mid)
            row.state = "proposed"
            row.proposal_json = PlanDraft(summary="Prepare and independently review exact evidence.",
                steps=["Produce reviewable evidence"], acceptance_criteria=["Review the pinned bytes"]).model_dump_json()
        flow = prepare_delegation(admin, author, context.factory, context.wid, f"{context.url}/missions/{mid}/tasks",
            context.url + "/organization", interactions, models, context.app.state.security.settings)

        documents = flow["documents"]
        result = author.post(documents, json=attachment(flow))
        assert result.status_code == 201, result.text
        document = result.json()
        assert document["source_refs"]["task_delivery"]["actor"] == author_id
        assert reviewer.get(document["content_url"]).content == flow["content"].encode()
        assert outside.get(document["content_url"]).status_code in {403, 404}
        assert review(outside, documents, document).status_code in {403, 404}
        assert grant(context.admin, context.token, context.wid, "document-author", "admin") == author_id
        self_review = review(author, documents, document)
        assert self_review.status_code == 403 and "own output" in self_review.text, self_review.text

        independent_review = review(reviewer, documents, document)
        assert independent_review.status_code == 201, independent_review.text
        review_path = f"{documents}/{document['id']}/reviews"
        history = author.get(review_path).json()["items"]
        assert [row["reviewer"] for row in history] == [reviewer_id]
        parent = flow["parent_url"]
        path = f"{parent}/interactions/{flow['collaboration']}/document-return"
        child = flow["child"]
        before = author.get(parent).json()
        body = {
            "request_id": str(uuid4()), "output_id": document["id"], "expected_revision": document["revision"],
            "expected_sha256": document["content_sha256"], "expected_review_version": 1, "confirm": True,
            "parent_version": before["version"], "child_version": child["version"],
        }
        assert author.post(path, json=body).status_code == 409
        assert outside.post(path, json=body).status_code in {403, 404}
        created = reviewer.post(path, json=body)
        assert created.status_code == 201, created.text
        assert created.json()["generation"] == 1
        assert reviewer.post(path, json=body).json() == created.json()
        assert author.get(parent).json()["waiting_for_delegated_child_ids"] == []

        assert grant(context.admin, context.token, context.wid, "document-reviewer", "viewer") == reviewer_id
        assert reviewer.post(path, json=body).status_code == 403
        assert author.get(parent).json()["waiting_for_delegated_child_ids"] == [child["id"]]
        stale = {**body, "request_id": str(uuid4()), "parent_version": author.get(parent).json()["version"]}
        assert replacement.post(path, json=stale).status_code == 409
        current = {**document, "review_version": 1}
        new_review = review(replacement, documents, current)
        assert new_review.status_code == 201, new_review.text
        assert author.get(review_path).json()["items"][-1]["reviewer"] == replacement_id
        returned = replacement.post(path, json={**stale, "expected_review_version": 2})
        assert returned.status_code == 201, returned.text
        assert returned.json()["generation"] == 2
        assert author.get(parent).json()["waiting_for_delegated_child_ids"] == []
        assert author.get(parent).json()["state"] == before["state"] == "active"
        with flow["factory"]() as session:
            events = session.scalars(select(MissionTaskEventRow).filter_by(
                task_id=before["id"], event_kind="delegated_document_returned")).all()
            assert {event.evidence_sha256 for event in events} == {
                created.json()["receipt_sha256"], returned.json()["receipt_sha256"],
            }
            assert len(events) == 2
