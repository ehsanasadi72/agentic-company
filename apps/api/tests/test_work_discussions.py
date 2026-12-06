"""Work discussion authorization, versioning and transactional retries."""
from uuid import uuid4
import os

from fastapi import HTTPException
import pytest
from sqlalchemy import create_engine, select, text

from agentic_company.work_discussion import _reference
from agentic_company.work_discussion_models import WorkDiscussionRevisionRow as Revision
from test_managed_artifacts import upload
from test_security import grant, workspace
from test_workspace_invitations import browser_member, oidc_workspace, parallel, signing_key  # noqa: F401


def task(context, workspace_url=None):
    result = context.admin.post((workspace_url or context.url) + "/manual-tasks", headers=context.bearer, json={
        "request_id": str(uuid4()), "title": "Check sample inventory", "expected_result": "Verified sample count"})
    assert result.status_code == 201, result.text
    return result.json()["id"]


def test_discussion_replays_versions_and_tombstones_without_revealing_old_content(oidc_workspace):
    c = oidc_workspace
    tid = task(c)
    base = c.url + f"/tasks/{tid}/discussion"
    grant(c.admin, c.token, c.wid, "author", "editor")
    grant(c.admin, c.token, c.wid, "collaborator", "editor")
    grant(c.admin, c.token, c.wid, "observer", "viewer")
    new = {"request_id": str(uuid4()), "body": "Original sample note"}
    with browser_member(c, "author") as author, browser_member(c, "collaborator") as coworker:
        created = author.post(base, json=new)
        assert created.status_code == 201 and created.headers["cache-control"] == "no-store"
        first = created.json()
        assert first["author_is_current_user"] and first["version"] == 1
        assert author.post(base, json=new).json()["id"] == first["id"]
        assert author.post(base, json={**new, "body": "Different request"}).status_code == 409
        individual = base + "/" + first["id"]
        edited = {"request_id": str(uuid4()), "body": "Edited sample note", "expected_version": 1}
        assert coworker.put(individual, json=edited).status_code == 404
        assert coworker.get(base).json()["items"][0]["author_is_current_user"] is False
        assert author.put(individual, json=edited).json()["version"] == 2
        assert author.put(individual, json=edited).json()["version"] == 2
        assert author.put(individual, json={**edited, "request_id": str(uuid4())}).status_code == 409
        removed = {"request_id": str(uuid4()), "expected_version": 2, "tombstone": True}
        assert author.put(individual, json=removed).json()["tombstone"]
        assert author.put(individual, json=removed).json()["version"] == 3
        assert author.post(base, json=new).json()["body"] is None
        listing = coworker.get(base)
        assert listing.headers["cache-control"] == "no-store"
        assert listing.json()["items"][0]["body"] is None and "Original sample note" not in listing.text
    with browser_member(c, "observer") as observer:
        assert observer.get(base).status_code == 200
        assert observer.post(base, json={"request_id": str(uuid4()), "body": "Read-only member"}).status_code == 403
    assert c.admin.post(base, json=new, headers=c.bearer).status_code == 403
    with c.factory() as session:
        assert list(session.scalars(select(Revision.version).where(Revision.task_id == tid)
                                    .order_by(Revision.version))) == [1, 2, 3]


def test_discussion_rechecks_shared_artifact_visibility_and_task_scope(oidc_workspace):
    c = oidc_workspace
    base = c.url + f"/tasks/{task(c)}/discussion"
    other_wid = workspace(c.admin, c.token, "Second workspace")
    foreign_task = task(c, f"/api/workspaces/{other_wid}")
    grant(c.admin, c.token, c.wid, "author", "editor")
    shared = upload(c.admin, c.wid, b"Shared fixture", visibility="workspace", headers=c.bearer)
    private = upload(c.admin, c.wid, b"Private fixture", headers=c.bearer)
    alien = upload(c.admin, other_wid, b"Foreign fixture", visibility="workspace", headers=c.bearer)
    assert shared.status_code == private.status_code == alien.status_code == 201
    good, hidden, foreign = [response.json()["id"] for response in (shared, private, alien)]
    with browser_member(c, "author") as author:
        assert author.get(c.url + f"/tasks/{foreign_task}/discussion").status_code == 404
        for aid in (hidden, foreign, str(uuid4())):
            response = author.post(base, json={
                "request_id": str(uuid4()), "body": "Check this sample", "artifact_id": aid})
            assert response.status_code == 404, response.text
        assert author.get(base).json()["items"] == []
        for invalid in ("x" * 4001, "null\x00byte"):
            assert author.post(base, json={"request_id": str(uuid4()), "body": invalid}).status_code == 422
        body = {"request_id": str(uuid4()), "body": "Shared work evidence", "artifact_id": good}
        created = author.post(base, json=body)
        assert created.status_code == 201 and created.json()["artifact"]["id"] == good
        assert author.get(c.url + f"/artifacts/{good}/content").content == b"Shared fixture"
        with c.factory() as session, pytest.raises(HTTPException) as unavailable:
            _reference(session, c.wid, "fixture-unused-actor", good, expected_hash="")
        assert unavailable.value.status_code == 404
        assert c.admin.delete(c.url + f"/artifacts/{good}", headers=c.bearer).status_code == 204
        for response in (author.get(base), author.post(base, json=body)):
            assert response.is_success and good not in response.text
        read = author.get(base).json()["items"][0]
        assert read["artifact"] is None and read["reference_unavailable"]
        grant(c.admin, c.token, c.wid, "author", "viewer")
        assert author.post(base, json=body).status_code == 403
        assert author.get(base).status_code == 200


def test_discussion_concurrent_duplicate_and_conflicting_revisions(oidc_workspace):
    c = oidc_workspace
    tid = task(c)
    base = c.url + f"/tasks/{tid}/discussion"
    grant(c.admin, c.token, c.wid, "contributor", "editor")
    with browser_member(c, "contributor") as first, browser_member(c, "contributor") as second:
        new = {"request_id": str(uuid4()), "body": "One shared sample note"}
        left, right = parallel(lambda: first.post(base, json=new), lambda: second.post(base, json=new))
        assert left.status_code == right.status_code == 201, (left.text, right.text)
        assert left.json()["id"] == right.json()["id"]
        edit = base + "/" + left.json()["id"]
        one = {"request_id": str(uuid4()), "expected_version": 1, "body": "Revision from first browser"}
        two = {"request_id": str(uuid4()), "expected_version": 1, "body": "Revision from second browser"}
        left, right = parallel(lambda: first.put(edit, json=one), lambda: second.put(edit, json=two))
        assert sorted((left.status_code, right.status_code)) == [200, 409], (left.text, right.text)
    with c.factory() as session:
        assert list(session.scalars(select(Revision.version).where(Revision.task_id == tid)
                                    .order_by(Revision.version))) == [1, 2]



def test_project_discussion_scope_and_concurrent_project_link(oidc_workspace):
    c = oidc_workspace
    tid = task(c)
    base = c.url + f"/tasks/{tid}/discussion"
    pid = grant(c.admin, c.token, c.wid, "project-editor", "editor")
    created = c.admin.post(c.url + "/projects", headers=c.bearer, json={
        "request_id": str(uuid4()), "name": "Scoped workspace project"})
    assert created.status_code == 201, created.text
    project = c.url + "/projects/" + created.json()["id"]
    executor = project + f"/execution/executors/{pid}"
    linked = project + f"/tasks/{tid}"
    with browser_member(c, "project-editor") as author:
        assert c.admin.put(linked, headers=c.bearer).is_success
        assert author.get(base).status_code == 404
        comment = {"request_id": str(uuid4()), "body": "<b>Literal sample comment</b>"}
        assert author.post(base, json=comment).status_code == 404
        enabled = c.admin.put(executor, json={"enabled": True, "expected_version": 0}, headers=c.bearer)
        assert enabled.status_code == 200, enabled.text
        added, linked_again = parallel(lambda: author.post(base, json=comment),
                                       lambda: c.admin.put(linked, headers=c.bearer))
        assert added.status_code == 201 and linked_again.is_success, (added.text, linked_again.text)
        assert author.get(base).json()["items"][0]["body"] == comment["body"]
        disabled = c.admin.put(executor, json={"enabled": False, "expected_version": enabled.json()["version"]},
                               headers=c.bearer)
        assert disabled.status_code == 200, disabled.text
        assert author.get(base).status_code == 404
        assert author.post(base, json=comment).status_code == 404


@pytest.mark.skipif(not os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL"), reason="Restricted PostgreSQL roles required")
def test_discussion_history_append_only_and_identity_tables_denied_to_worker(oidc_workspace):
    with oidc_workspace.factory() as session:
        granted = session.execute(text("""
            SELECT has_table_privilege('public.work_discussion_revisions', 'SELECT'),
                   has_table_privilege('public.work_discussion_revisions', 'INSERT'),
                   has_table_privilege('public.work_discussion_revisions', 'UPDATE'),
                   has_table_privilege('public.work_discussion_revisions', 'DELETE')
        """)).one()
        assert tuple(granted) == (True, True, False, False)
    engine = create_engine(os.environ["AGENTIC_COMPANY_TEST_DB_MODEL_URL"])
    try:
        with engine.connect() as connection:
            role = connection.scalar(text("SELECT current_user"))
            assert role == "agentic_company_model_worker"
            for table in ("work_discussion_revisions", "security_workspace_invitations"):
                for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                    assert connection.scalar(text(
                        "SELECT has_table_privilege(:table, :privilege)"),
                        {"table": "public." + table, "privilege": privilege}) is False
    finally:
        engine.dispose()
