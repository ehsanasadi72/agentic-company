"""Durable imports publish only a result from the current authorized claim."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import os
import subprocess
import sys
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest
import pypdf
from sqlalchemy import select

from agentic_company import knowledge_sources, pdf_text_child
from agentic_company.artifact_parsers import extract_artifact
from agentic_company.db import KnowledgeImportRow, KnowledgeRevisionRow
from agentic_company.knowledge_import_jobs import _claim, _finish, process_one_import
from agentic_company.main import create_app
from test_artifact_file_parsers import pdf_with_text
from test_managed_artifacts import upload
from test_security import grant, signing_key  # noqa: F401
from test_workspace_invitations import browser_member, oidc_workspace, parallel  # noqa: F401


def test_import_queue_publishes_once_and_drops_a_cancelled_claim(tmp_path, monkeypatch):
    async def manual_processing(_factory, _settings, stop):
        await stop.wait()

    monkeypatch.setattr("agentic_company.main.run_knowledge_imports", manual_processing)
    app = create_app(f"sqlite:///{tmp_path / 'imports.db'}")
    security = app.state.security
    with TestClient(app) as client:
        wid = client.post('/api/workspaces', json={'name': 'Catalog', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{wid}/knowledge'
        jobs = base + '/import-jobs'
        doc = upload(client, wid, data=b'SKU-27 is ready.').json()
        body = {'request_id': str(uuid4()), 'artifact_id': doc['id'], 'title': 'Catalog import'}
        queued = client.post(jobs, json=body)
        assert queued.status_code == 202, queued.text
        request = queued.json()
        assert request['state'] == 'queued' and request['source_id'] is None
        assert client.post(jobs, json=body).json()['id'] == request['id']
        assert client.post(jobs, json={**body, 'title': 'Changed title'}).status_code == 409
        assert process_one_import(security.factory, security.settings)
        result = client.get(jobs).json()['items'][0]
        assert result['state'] == 'completed' and result['attempts'] == 1
        hits = client.get(base + '/search', params={'q': 'SKU-27'}).json()['items']
        assert [hit['source_id'] for hit in hits] == [result['source_id']]
        assert not process_one_import(security.factory, security.settings)

        cancelled_artifact = upload(client, wid, data=b'SKU-77 should never be published.').json()
        other = client.post(jobs, json={**body, 'request_id': str(uuid4()),
                                      'artifact_id': cancelled_artifact['id']}).json()
        job_id, token, content, media_type = _claim(security.factory, security.settings)
        assert job_id == other['id']
        assert client.post(jobs + '/' + job_id + '/cancel').json()['state'] == 'cancelled'
        _finish(security.factory, security.settings, job_id, token, extract_artifact(content, media_type), None)
        assert client.get(base + '/search', params={'q': 'SKU-77'}).json()['items'] == []
        saved = next(row for row in client.get(jobs).json()['items'] if row['id'] == job_id)
        assert saved['state'] == 'cancelled' and saved['source_id'] is None


@pytest.fixture
def import_workspace(monkeypatch, request):
    async def manual_processing(_factory, _settings, stop):
        await stop.wait()

    monkeypatch.setattr("agentic_company.main.run_knowledge_imports", manual_processing)
    return request.getfixturevalue("oidc_workspace")


def queue_payload(client, wid, text, **fields):
    artifact = upload(client, wid, data=text.encode(), visibility="workspace")
    assert artifact.status_code == 201, artifact.text
    return {"request_id": str(uuid4()), "title": "Inventory fixture", "artifact_id": artifact.json()["id"], **fields}


def saved_job(client, jobs, job_id):
    response = client.get(jobs)
    assert response.status_code == 200, response.text
    return next(row for row in response.json()["items"] if row["id"] == job_id)


def test_replacement_restart_preserves_revision_and_fences_old_claim(import_workspace, monkeypatch):
    context = import_workspace
    settings = context.app.state.security.settings
    factory = context.factory
    base = context.url + "/knowledge"
    jobs = base + "/import-jobs"

    with browser_member(context, "admin") as client:
        original = queue_payload(client, context.wid, "Initial SKU-313 record")
        first, replay = parallel(lambda: client.post(jobs, json=original), lambda: client.post(jobs, json=original))
        assert first.status_code == replay.status_code == 202, (first.text, replay.text)
        queued = first.json()
        assert queued["id"] == replay.json()["id"] and queued["state"] == "queued"
        assert process_one_import(factory, settings)
        saved = saved_job(client, jobs, queued["id"])
        assert saved["state"] == "completed" and saved["result_revision"] == 1
        source_id = saved["source_id"]
        source_url = base + "/sources/" + source_id
        initial = client.get(source_url).json()
        assert initial["current_revision"] == 1 and initial["content"] == "Initial SKU-313 record"
        replacement_ref = {"target_source_id": source_id, "expected_source_version": initial["version"]}

        blank = client.post(jobs, json=queue_payload(client, context.wid, "  ", **replacement_ref))
        assert blank.status_code == 202, blank.text
        assert process_one_import(factory, settings)
        rejected = saved_job(client, jobs, blank.json()["id"])
        assert (rejected["state"], rejected["error_code"], rejected["source_id"]) == (
            "failed", "IMPORT_PARSE_FAILED", None,
        )
        assert client.get(source_url).json() == initial

        original_index = knowledge_sources.replace_current_chunks

        def reject_after_index(session, source, revision):
            original_index(session, source, revision)
            raise HTTPException(409, "Synthetic rollback after index write")

        failed = client.post(jobs, json=queue_payload(client, context.wid, "Rollback SKU-414 record", **replacement_ref))
        assert failed.status_code == 202, failed.text
        with monkeypatch.context() as fault:
            fault.setattr(knowledge_sources, "replace_current_chunks", reject_after_index)
            assert process_one_import(factory, settings)
        assert saved_job(client, jobs, failed.json()["id"])["error_code"] == "IMPORT_SOURCE_CONFLICT"
        assert client.get(source_url).json() == initial
        search = base + "/search"
        assert client.get(search, params={"q": "SKU-414"}).json()["items"] == []
        assert client.get(search, params={"q": "SKU-313"}).json()["items"][0]["source_id"] == source_id

        replacement = queue_payload(client, context.wid, "Replacement SKU-515 record", **replacement_ref)
        admitted = client.post(jobs, json=replacement)
        assert admitted.status_code == 202, admitted.text
        job_id, lease, content, media = _claim(factory, settings)
        assert job_id == admitted.json()["id"]
        assert saved_job(client, jobs, job_id)["state"] == "processing"
        assert _claim(factory, settings) is None
        with factory.begin() as session:
            session.get(KnowledgeImportRow, job_id).lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
        reclaimed_id, new_lease, restarted_bytes, restarted_media = _claim(factory, settings)
        assert (reclaimed_id, restarted_bytes, restarted_media) == (job_id, content, media)
        assert lease != new_lease
        parsed = extract_artifact(content, media)
        _finish(factory, settings, job_id, lease, parsed, None)
        assert client.get(source_url).json() == initial
        _finish(factory, settings, job_id, new_lease, parsed, None)
        _finish(factory, settings, job_id, new_lease, parsed, None)
        assert not process_one_import(factory, settings)
        assert client.post(jobs, json=replacement).json() == saved_job(client, jobs, job_id)
        finished = saved_job(client, jobs, job_id)
        assert (finished["state"], finished["attempts"], finished["result_revision"]) == ("completed", 2, 2)
        assert client.get(search, params={"q": "SKU-313"}).json()["items"] == []
        hits = client.get(search, params={"q": "SKU-515"}).json()["items"]
        assert [(hit["source_id"], hit["revision"]) for hit in hits] == [(source_id, 2)]
        with factory() as session:
            revisions = session.scalars(select(KnowledgeRevisionRow.revision)
                                        .filter_by(workspace_id=context.wid, source_id=source_id)
                                        .order_by(KnowledgeRevisionRow.revision)).all()
            assert revisions == [1, 2]

        current = client.get(source_url).json()
        overtaken = client.post(jobs, json=queue_payload(client, context.wid, "Stale SKU-616 record",
            target_source_id=source_id, expected_source_version=current["version"]))
        assert overtaken.status_code == 202, overtaken.text
        older_job, older_lease, older_bytes, older_media = _claim(factory, settings)
        changed = client.post(source_url + "/revisions", json={"request_id": str(uuid4()),
            "expected_version": current["version"], "content": "Current SKU-717 record"})
        assert changed.status_code == 201, changed.text
        _finish(factory, settings, older_job, older_lease, extract_artifact(older_bytes, older_media), None)
        assert saved_job(client, jobs, older_job)["error_code"] == "IMPORT_SOURCE_CONFLICT"
        assert client.get(search, params={"q": "SKU-616"}).json()["items"] == []
        assert client.get(search, params={"q": "SKU-717"}).json()["items"][0]["revision"] == 3
        assert client.delete(source_url, params={"expected_version": changed.json()["version"]}).status_code == 204
        assert client.get(search, params={"q": "SKU-717"}).json()["items"] == []
        assert client.get(source_url).status_code == 404


def test_import_rechecks_current_signed_editor_when_finishing(import_workspace):
    context = import_workspace
    settings = context.app.state.security.settings
    factory = context.factory
    grant(context.admin, context.token, context.wid, "importer", "editor")
    grant(context.admin, context.token, context.wid, "unrelated-editor", "editor")
    base = context.url + "/knowledge"
    jobs = base + "/import-jobs"
    with (browser_member(context, "importer") as client,
          browser_member(context, "unrelated-editor") as other):
        queued = client.post(jobs, json=queue_payload(client, context.wid, "Cancelled SKU-808 record"))
        assert queued.status_code == 202, queued.text
        cancelled, old_lease, old_content, old_media = _claim(factory, settings)
        assert cancelled == queued.json()["id"]
        assert client.post(f"{jobs}/{cancelled}/cancel").json()["state"] == "cancelled"
        _finish(factory, settings, cancelled, old_lease, extract_artifact(old_content, old_media), None)
        assert saved_job(client, jobs, cancelled)["source_id"] is None
        assert client.get(base + "/search", params={"q": "SKU-808"}).json()["items"] == []
        body = queue_payload(client, context.wid, "Revoked SKU-818 record")
        assert other.post(jobs, json=body).status_code == 404
        response = client.post(jobs, json=body)
        assert response.status_code == 202, response.text
        assert other.get(jobs).json()["items"] == []
        assert other.post(f"{jobs}/{response.json()['id']}/cancel").status_code == 404
        job_id, lease, content, media = _claim(factory, settings)
        assert job_id == response.json()["id"]
        grant(context.admin, context.token, context.wid, "importer", "viewer")
        assert client.post(jobs, json=body).status_code == 403
        _finish(factory, settings, job_id, lease, extract_artifact(content, media), None)
        saved = saved_job(client, jobs, job_id)
        assert (saved["state"], saved["error_code"], saved["source_id"]) == (
            "failed", "IMPORT_ACCESS_CHANGED", None,
        )
        assert client.get(base + "/search", params={"q": "SKU-818"}).json()["items"] == []
        assert other.get(base + "/search", params={"q": "SKU-818"}).json()["items"] == []


def test_worker_exit_before_and_after_import_commit(import_workspace):
    context = import_workspace
    settings = context.app.state.security.settings
    factory = context.factory
    jobs = context.url + "/knowledge/import-jobs"
    source_list = context.url + "/knowledge/sources"
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    url = api_url or str(factory.kw["bind"].url)

    def interrupted_worker(stage):
        # The child uses the ordinary worker function with a real independent connection.
        child = subprocess.run([sys.executable, "-c", """
import os
import sys

from agentic_company import knowledge_import_jobs, knowledge_sources
from agentic_company.db import make_session_factory
from agentic_company.oidc import SecuritySettings

stage = sys.argv[1]
_, factory = make_session_factory(os.environ["AGENTIC_IMPORT_TEST_URL"])
settings = SecuritySettings(mode="oidc", issuer="https://identity.example/realms/agentic_company",
                            admin_subjects=frozenset({"admin"}))
if stage == "before":
    write_index = knowledge_sources.replace_current_chunks

    def exit_after_index_write(session, source, revision):
        write_index(session, source, revision)
        session.flush()
        os._exit(47)

    knowledge_sources.replace_current_chunks = exit_after_index_write
processed = knowledge_import_jobs.process_one_import(factory, settings)
os._exit(48 if stage == "after" and processed else 49)
""", stage], env={**os.environ, "AGENTIC_IMPORT_TEST_URL": url},
            capture_output=True, timeout=20)
        assert child.returncode == (47 if stage == "before" else 48), "Unexpected fixture worker exit"

    with browser_member(context, "admin") as client:
        body = queue_payload(client, context.wid, "Restart SKU-919 record")
        response = client.post(jobs, json=body)
        assert response.status_code == 202, response.text
        job_id = response.json()["id"]
        interrupted_worker("before")
        pending = saved_job(client, jobs, job_id)
        assert (pending["state"], pending["attempts"], pending["source_id"]) == ("processing", 1, None)
        assert client.get(source_list).json()["items"] == []
        with factory.begin() as session:
            session.get(KnowledgeImportRow, job_id).lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
        interrupted_worker("after")
        saved = saved_job(client, jobs, job_id)
        assert (saved["state"], saved["attempts"], saved["result_revision"]) == ("completed", 2, 1)
        assert not process_one_import(factory, settings)
        assert client.post(jobs, json=body).json()["id"] == job_id
        sources = client.get(source_list).json()["items"]
        assert [(source["id"], source["current_revision"]) for source in sources] == [(saved["source_id"], 1)]


@pytest.mark.parametrize("failure", ["invalid-pdf", "output-limit", "parser-timeout", "worker-exit"])
def test_failed_pdf_job_keeps_an_empty_source_list(import_workspace, monkeypatch, failure):
    context = import_workspace
    settings = context.app.state.security.settings
    jobs = context.url + "/knowledge/import-jobs"
    filename = "sample.pdf"
    content = pdf_with_text("Ordinary sample with one page")
    if failure == "invalid-pdf":
        content = b"%PDF-1.4\n%%EOF\n"
    if failure == "output-limit":
        content = pdf_with_text("X" * 60_001)
    if failure == "parser-timeout":
        def timed_out(command, *, timeout, **_kwargs):
            assert timeout == 8
            raise subprocess.TimeoutExpired(command, timeout)

        monkeypatch.setattr("agentic_company.artifact_parsers.subprocess.run", timed_out)
    if failure == "worker-exit":
        def exited(command, **_kwargs):
            return subprocess.CompletedProcess(command, -9, stdout=b"")

        monkeypatch.setattr("agentic_company.artifact_parsers.subprocess.run", exited)

    with browser_member(context, "admin") as client:
        artifact = client.post(context.url + "/artifacts", params={
            "request_id": str(uuid4()), "filename": filename, "visibility": "private",
        }, headers={"Content-Type": "application/pdf"}, content=content)
        assert artifact.status_code == 201, artifact.text
        response = client.post(jobs, json={"request_id": str(uuid4()), "title": "PDF sample",
                                           "artifact_id": artifact.json()["id"]})
        assert response.status_code == 202, response.text
        assert process_one_import(context.factory, settings)
        result = saved_job(client, jobs, response.json()["id"])
        assert (result["state"], result["error_code"], result["source_id"]) == (
            "failed", "IMPORT_PARSE_FAILED", None,
        )
        assert client.get(context.url + "/knowledge/sources").json()["items"] == []


def test_import_applies_text_limit_before_processing_and_bounds_owner_queue(import_workspace):
    context = import_workspace
    jobs = context.url + "/knowledge/import-jobs"
    with browser_member(context, "admin") as client:
        oversized = client.post(jobs, json=queue_payload(client, context.wid, "X" * 60_001))
        assert oversized.status_code == 413, oversized.text
        assert client.get(jobs).json()["items"] == []
        artifact = queue_payload(client, context.wid, "Synthetic bounded queue input")
        admitted = []
        try:
            for _ in range(8):
                response = client.post(jobs, json={**artifact, "request_id": str(uuid4())})
                assert response.status_code == 202, response.text
                admitted.append(response.json()["id"])
            more = {**artifact, "request_id": str(uuid4())}
            overflow = client.post(jobs, json=more)
            assert overflow.status_code == 429, overflow.text
            assert client.post(f"{jobs}/{admitted[0]}/cancel").json()["state"] == "cancelled"
            response = client.post(jobs, json=more)
            assert response.status_code == 202, response.text
            admitted.append(response.json()["id"])
        finally:
            for job_id in admitted:
                assert client.post(f"{jobs}/{job_id}/cancel").status_code == 200


@pytest.mark.parametrize("limit", ["active-jobs", "active-bytes"])
def test_workspace_queue_limit_is_independent_of_owner_limit(import_workspace, limit):
    context = import_workspace
    jobs = context.url + "/knowledge/import-jobs"
    if limit == "active-bytes":
        content = pdf_with_text("Ordinary one-page catalog").ljust(256 * 1024, b" ")
        filename, media, count = "bounded.pdf", "application/pdf", 16
    else:
        content = b"Ordinary catalog text"
        filename, media, count = "bounded.txt", "text/plain", 32
    with browser_member(context, "admin") as client:
        artifact = client.post(context.url + "/artifacts", params={
            "request_id": str(uuid4()), "filename": filename, "visibility": "private",
        }, headers={"Content-Type": media}, content=content)
        assert artifact.status_code == 201, artifact.text
        # Seed the already occupied Workspace queue without starting many workers.
        with context.factory.begin() as session:
            waiting = [KnowledgeImportRow(workspace_id=context.wid, request_key=str(uuid4()),
                owner_principal_id=f"fixture-owner-{i // 8}", artifact_id=artifact.json()["id"],
                artifact_sha256=sha256(content).hexdigest(), title="Occupied queue slot", state="queued")
                for i in range(count)]
            session.add_all(waiting)
            session.flush()
            ids = [row.id for row in waiting]
        try:
            assert client.get(jobs).json()["items"] == []
            body = queue_payload(client, context.wid, "Ordinary next catalog")
            overflow = client.post(jobs, json=body)
            assert overflow.status_code == 429, overflow.text
            with context.factory.begin() as session:
                session.get(KnowledgeImportRow, ids[0]).state = "cancelled"
            admitted = client.post(jobs, json=body)
            assert admitted.status_code == 202, admitted.text
            assert client.post(f"{jobs}/{admitted.json()['id']}/cancel").status_code == 200
        finally:
            with context.factory.begin() as session:
                for job_id in ids:
                    session.get(KnowledgeImportRow, job_id).state = "cancelled"


def test_pdf_child_bounds_resources_before_parser_failure(monkeypatch):
    limits = []
    stdout = BytesIO()
    streams = SimpleNamespace(stdin=SimpleNamespace(buffer=BytesIO(pdf_with_text("Ordinary PDF"))),
                              stdout=SimpleNamespace(buffer=stdout))
    monkeypatch.setattr(pdf_text_child, "sys", streams)
    monkeypatch.setattr(pdf_text_child.resource, "setrlimit", lambda key, value: limits.append((key, value)))

    observed = []

    def fail_within_budget(*_args, **_kwargs):
        observed.extend(limits)
        raise MemoryError("Synthetic resource exhaustion")

    monkeypatch.setattr(pypdf, "PdfReader", fail_within_budget)
    assert pdf_text_child.main() == 2
    assert observed == [
        (pdf_text_child.resource.RLIMIT_AS, (384 * 1024 * 1024, 384 * 1024 * 1024)),
        (pdf_text_child.resource.RLIMIT_CPU, (5, 5)),
    ]
    assert stdout.getvalue() == b""
