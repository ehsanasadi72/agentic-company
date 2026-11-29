from hashlib import sha256
from uuid import uuid4

from agentic_company.assistant_intake import repair_status_lines
from agentic_company.db import ManagedArtifactRow
from agentic_company.mission_coordination import repair_summary
from test_mission_tasks import approve, close, new, setup


def upload(client, wid, visibility="workspace"):
    content = b"Reproduced on a local fixture with synthetic records."
    response = client.post(f"/api/workspaces/{wid}/artifacts", params={
        "request_id": str(uuid4()), "filename": "evidence.txt", "visibility": visibility,
        "confirm_workspace_visibility": "true",
    }, content=content, headers={"Content-Type": "text/plain"})
    assert response.status_code == 201, response.text
    artifact = response.json()
    assert artifact["sha256"] == sha256(content).hexdigest()
    return artifact


def work_report(task, artifact):
    return {"request_id": str(uuid4()), "expected_plan_sha256": task["plan_sha256"],
            "expected_version": task["version"], "kind": "local_validation",
            "summary": "Local browser verification used a synthetic fixture.", "source_revision": "a" * 40,
            "artifact_id": artifact["id"], "artifact_sha256": artifact["sha256"]}


def test_work_report_is_visible_without_completing_task_or_releasing_dependencies(tmp_path):
    client, engine, factory, wid, mid, url, _ = setup(tmp_path)
    try:
        approve(client, url)
        original = new(client, url, "patch")
        dependent = new(client, url, "independent-qa", deps=[original["id"]])
        path = f"{url}/{original['id']}"
        original = client.get(path).json()
        endpoint = path + "/work-reports"
        artifact = upload(client, wid)
        payload = work_report(original, artifact)
        report = client.post(endpoint, json=payload)
        assert report.status_code == 201, report.text
        assert client.post(endpoint, json=payload).json() == report.json()
        assert client.post(endpoint, json={**payload, "kind": "patch_candidate"}).status_code == 409
        tasks = {task["id"]: task for task in client.get(url).json()}
        recorded = tasks[original["id"]]
        assert recorded == {**original, "work_reports": [report.json()]}
        assert client.get(path).json() == recorded
        assert tasks[dependent["id"]]["waiting_for_ids"] == [original["id"]]
        with factory() as session:
            status = repair_summary(session, wid, mid, actor="local-operator")
        assert status["state"] == "approved"
        assert "local tests recorded, independent QA pending" in repair_status_lines(status["tasks"])[0]

        assert client.delete(f"/api/workspaces/{wid}/artifacts/{artifact['id']}").status_code == 204
        revoked = client.get(path).json()["work_reports"][0]
        assert revoked == {**report.json(), "artifact": None}
        assert client.post(endpoint, json=payload).json() == revoked
    finally:
        close(client, engine)


def test_work_report_requires_current_scope_and_verified_shared_content(tmp_path):
    client, engine, factory, wid, mid, url, _ = setup(tmp_path)
    try:
        approve(client, url)
        task = new(client, url, "reproduce")
        endpoint = f"{url}/{task['id']}/work-reports"
        private = work_report(task, upload(client, wid, visibility="private"))
        assert client.post(endpoint, json=private).status_code == 409
        artifact = upload(client, wid)
        public = work_report(task, artifact)
        for mismatch in ({"expected_version": task["version"] + 1}, {"artifact_sha256": "0" * 64},
                         {"expected_plan_sha256": "0" * 64}):
            assert client.post(endpoint, json={**public, **mismatch}).status_code == 409
        assert client.post(endpoint, json={**public, "artifact_id": str(uuid4())}).status_code == 404
        assert client.post(endpoint.replace(mid, str(uuid4())), json=public).status_code == 404
        with factory.begin() as session:
            session.get(ManagedArtifactRow, artifact["id"]).content = b"invalid bytes"
        assert client.post(endpoint, json=public).status_code == 503
        assert client.get(url).json()[0]["work_reports"] == []
    finally:
        close(client, engine)
