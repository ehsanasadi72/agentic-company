"""Versioned chunk provenance and scoped indexed phrase retrieval."""
import hashlib
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from agentic_company.db import KnowledgeChunkRow, KnowledgeSourceRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.migration_check import verify_schema
from test_knowledge_sources import source


def test_phrase_across_chunk_boundary_and_literal_wildcards(tmp_path):
    url = f"sqlite:///{tmp_path / 'chunks.db'}"
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        content = "x" * 4080 + "S" * 120 + " literal %_ marker"
        created = client.post(f"/api/workspaces/{wid}/knowledge/sources", json=source(content=content)).json()
        search = f"/api/workspaces/{wid}/knowledge/search"
        hits = client.get(search, params={"q": "S" * 120}).json()["items"]
        assert len(hits) == 1 and (hits[0]["start"], hits[0]["end"]) == (4080, 4200)
        assert hits[0]["quote"] == "S" * 120
        assert client.get(search, params={"q": "%_"}).json()["items"][0]["quote"] == "%_"
        assert client.get(search, params={"q": "%unrelated"}).json()["items"] == []
        engine, factory = make_session_factory(url)
        with factory() as session:
            chunks = session.query(KnowledgeChunkRow).filter_by(source_id=created["id"]).order_by(KnowledgeChunkRow.ordinal).all()
            assert len(chunks) == 2
            assert [item.parser_version for item in chunks] == ["plain-v1", "plain-v1"]
        engine.dispose()


def test_revision_replaces_chunks_revoke_removes_them_and_stale_fails(tmp_path):
    url = f"sqlite:///{tmp_path / 'replace.db'}"
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        search = f"/api/workspaces/{wid}/knowledge/search"
        created = client.post(base, json=source(content="old-SKU-42")).json()
        sid = created["id"]
        updated = client.post(f"{base}/{sid}/revisions", json={"request_id": str(uuid4()),
            "expected_version": 1, "content": "new-SKU-99"})
        assert updated.status_code == 201
        assert client.get(search, params={"q": "SKU-42"}).json()["items"] == []
        assert client.get(search, params={"q": "SKU-99"}).json()["items"][0]["revision"] == 2
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            assert [c.revision for c in session.query(KnowledgeChunkRow).filter_by(source_id=sid)] == [2]
            session.query(KnowledgeSourceRow).filter_by(id=sid).one().indexed_revision = 1
        assert client.get(search, params={"q": "SKU-99"}).status_code == 503
        with factory.begin() as session:
            session.query(KnowledgeSourceRow).filter_by(id=sid).one().indexed_revision = 2
        assert client.delete(f"{base}/{sid}", params={"expected_version": 2}).status_code == 204
        with factory() as session:
            assert session.query(KnowledgeChunkRow).filter_by(source_id=sid).count() == 0
        engine.dispose()


def test_candidate_limit_fails_without_partial_hits(tmp_path, monkeypatch):
    import agentic_company.knowledge_search as search_module
    monkeypatch.setattr(search_module, "MAX_CANDIDATE_CHUNKS", 1)
    with TestClient(create_app(f"sqlite:///{tmp_path / 'limit.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        for _ in range(2):
            assert client.post(base, json=source(content="common phrase")).status_code == 201
        assert client.get(f"/api/workspaces/{wid}/knowledge/search", params={"q": "common", "limit": 1}).status_code == 503


def test_migration_backfills_existing_source_and_keeps_original_revision(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'backfill.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "managed_text_artifacts")
    wid, sid, rid = str(uuid4()), str(uuid4()), str(uuid4())
    content = "Prior version Ｃafe SKU-42"
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO workspaces (id,name,description,blueprint_id,created_at) VALUES (:wid,'Fixture','','blank',CURRENT_TIMESTAMP)"), {"wid": wid})
        connection.execute(text("""INSERT INTO knowledge_sources
            (id,workspace_id,owner_principal_id,request_key,title,format,visibility,status,current_revision,version,created_at)
            VALUES (:sid,:wid,'local-operator',:key,'Legacy','text','workspace','active',1,1,CURRENT_TIMESTAMP)"""),
            {"sid": sid, "wid": wid, "key": str(uuid4())})
        connection.execute(text("""INSERT INTO knowledge_revisions
            (id,workspace_id,source_id,request_key,revision,content_sha256,content,artifact_id,created_at)
            VALUES (:rid,:wid,:sid,:key,1,:sha,:content,NULL,CURRENT_TIMESTAMP)"""),
            {"rid": rid, "wid": wid, "sid": sid, "key": str(uuid4()),
             "sha": hashlib.sha256(content.encode()).hexdigest(), "content": content})
    command.upgrade(config, "head")
    verify_schema(engine)
    with TestClient(create_app(url)) as client:
        hit = client.get(f"/api/workspaces/{wid}/knowledge/search", params={"q": "Cafe"}).json()["items"][0]
        assert hit["source_id"] == sid and hit["quote"] == "Ｃafe"
        assert client.get(f"/api/workspaces/{wid}/knowledge/sources/{sid}").json()["content"] == content
    engine.dispose()


def test_chunk_scope_fk_rejects_cross_workspace_locator(tmp_path):
    url = f"sqlite:///{tmp_path / 'scope.db'}"
    with TestClient(create_app(url)) as client:
        first = client.post("/api/workspaces", json={"name": "First", "blueprint_id": "blank"}).json()["id"]
        second = client.post("/api/workspaces", json={"name": "Second", "blueprint_id": "blank"}).json()["id"]
        sid = client.post(f"/api/workspaces/{first}/knowledge/sources", json=source(content="fixture")).json()["id"]
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        with pytest.raises(IntegrityError):
            connection.execute(text("""INSERT INTO knowledge_chunks
                (id,workspace_id,source_id,revision,ordinal,start_char,end_char,normalized_content,content_sha256,parser_version)
                VALUES (:id,:wid,:sid,1,3,0,7,'fixture',:sha,'plain-v1')"""),
                {"id": str(uuid4()), "wid": second, "sid": sid,
                 "sha": hashlib.sha256(b"fixture").hexdigest()})
    engine.dispose()
