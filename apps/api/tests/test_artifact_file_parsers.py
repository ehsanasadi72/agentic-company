"""File extraction keeps bounded source text, provenance and Workspace scope."""
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text

from agentic_company.main import create_app
from agentic_company.migration_check import verify_schema


def pdf_with_text(value: str) -> bytes:
    stream = f"BT /F1 12 Tf 20 150 Td ({value}) Tj ET".encode("ascii")
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"]
    data = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, item in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(str(number).encode() + b" 0 obj\n" + item + b"\nendobj\n")
    start = len(data)
    data.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets:
        data.extend(f"{offset:010d} 00000 n \n".encode())
    data.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n" +
                str(start).encode() + b"\n%%EOF\n")
    return bytes(data)


def upload(client, wid, name, media, data):
    return client.post(f"/api/workspaces/{wid}/artifacts", params={
        "request_id": str(uuid4()), "filename": name},
        headers={"Content-Type": media}, content=data)


def import_file(client, wid, artifact_id, title):
    return client.post(f"/api/workspaces/{wid}/knowledge/sources/from-artifact", json={
        "request_id": str(uuid4()), "artifact_id": artifact_id, "title": title})


def test_pdf_csv_html_imports_have_parser_provenance_and_searchable_text(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'files.db'}")) as client:
        first = client.post("/api/workspaces", json={"name": "First", "blueprint_id": "blank"}).json()["id"]
        second = client.post("/api/workspaces", json={"name": "Second", "blueprint_id": "blank"}).json()["id"]
        files = [
            ("catalog.pdf", "application/pdf", pdf_with_text("SKU-42 PDF"), "pypdf-7.1.0-plain-v1", "SKU-42"),
            ("catalog.csv", "text/csv", b"sku,name\nSKU-43,Widget", "csv-rows-v1", "SKU-43"),
            ("catalog.html", "text/html", b"<p>SKU-44 &amp; Widget</p><script>SECRET-XYZ</script>",
             "html-visible-v1", "SKU-44"),
        ]
        for filename, media, data, parser_version, term in files:
            saved = upload(client, first, filename, media, data)
            assert saved.status_code == 201, saved.text
            artifact = saved.json()
            assert client.get(f"/api/workspaces/{first}/artifacts/{artifact['id']}/content").content == data
            assert import_file(client, second, artifact["id"], filename).status_code == 404
            imported = import_file(client, first, artifact["id"], filename)
            assert imported.status_code == 201, imported.text
            source = client.get(f"/api/workspaces/{first}/knowledge/sources/{imported.json()['id']}").json()
            assert source["parser_version"] == parser_version and source["artifact_id"] == artifact["id"]
            assert term in source["content"]
            assert client.get(f"/api/workspaces/{first}/knowledge/search", params={"q": term}).json()["items"]
            assert client.get(f"/api/workspaces/{second}/knowledge/search", params={"q": term}).json()["items"] == []
        assert client.get(f"/api/workspaces/{first}/knowledge/search", params={"q": "SECRET-XYZ"}).json()["items"] == []


def test_invalid_or_unextractable_files_do_not_create_sources(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'invalid-files.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        assert upload(client, wid, "wrong.pdf", "application/pdf", b"not a pdf").status_code == 422
        cases = [("bad.pdf", "application/pdf", b"%PDF-not-a-document"),
                 ("too-much.pdf", "application/pdf", pdf_with_text("X" * 60_001)),
                 ("empty.csv", "text/csv", b"\n"),
                 ("script.html", "text/html", b"<script>only hidden text</script>"),
                 ("bad.csv", "text/csv", b'"unterminated')]
        for name, media, data in cases:
            artifact = upload(client, wid, name, media, data)
            assert artifact.status_code == 201, artifact.text
            assert import_file(client, wid, artifact.json()["id"], name).status_code == 422
        assert client.get(f"/api/workspaces/{wid}/knowledge/sources").json()["items"] == []


def test_parser_version_downgrade_guard(tmp_path, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    url = f"sqlite:///{tmp_path / 'parser-migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "mission_plan_task_dag")
    command.upgrade(config, "head")
    engine = create_engine(url)
    verify_schema(engine)
    command.downgrade(config, "mission_plan_task_dag")
    command.upgrade(config, "head")
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        artifact = upload(client, wid, "one.csv", "text/csv", b"sku\nSKU-45").json()
        assert import_file(client, wid, artifact["id"], "One").status_code == 201
    assert_legacy_and_current_downgrade_guards(
        config, 'knowledge_file_parsers', 'mission_plan_task_dag', 'parsed artifact revisions')
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT parser_version FROM knowledge_revisions LIMIT 1")) == "csv-rows-v1"
    engine.dispose()
