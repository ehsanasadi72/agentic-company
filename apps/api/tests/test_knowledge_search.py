"""Search only visible current revisions and return verifiable text offsets."""
from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company.db import KnowledgeRevisionRow, make_session_factory
from agentic_company.main import create_app
from test_knowledge_sources import source
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_synthetic_search_fixture_citations_follow_current_revision(tmp_path):
    """Synthetic data only; this is not an M2 live acceptance demonstration."""
    with TestClient(create_app(f"sqlite:///{tmp_path / 'fixture.db'}")) as client:
        wid = client.post('/api/workspaces', json={'name': 'Synthetic', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{wid}/knowledge/sources'
        search = f'/api/workspaces/{wid}/knowledge/search'
        original = 'Ｃafe sample SKU-42 with next‌step'
        doc = client.post(base, json=source('Synthetic catalog', original, 'workspace')).json()
        for query, expected in [('Cafe', 'Ｃafe'), ('sku-42', 'SKU-42'), ('next step', 'next‌step')]:
            hits = client.get(search, params={'q': query}).json()['items']
            assert len(hits) == 1
            hit = hits[0]
            assert hit['quote'] == expected == original[hit['start']:hit['end']]
            revision = client.get(f"{base}/{hit['source_id']}/revisions/{hit['revision']}").json()
            assert revision['content_sha256'] == hit['content_sha256']
        changed = client.post(f"{base}/{doc['id']}/revisions", json={'request_id': str(uuid4()),
            'expected_version': 1, 'content': 'Updated edition SKU-99'})
        assert changed.status_code == 201
        assert client.get(search, params={'q': 'SKU-42'}).json()['items'] == []
        assert client.get(search, params={'q': 'SKU-99'}).json()['items'][0]['revision'] == 2
        assert client.delete(f"{base}/{doc['id']}", params={'expected_version': 2}).status_code == 204
        assert client.get(search, params={'q': 'SKU-99'}).json()['items'] == []


def test_exact_search_normalizes_unicode_and_tracks_revision_and_revoke(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'search.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        search = f"/api/workspaces/{wid}/knowledge/search"
        created = client.post(base, json=source("Catalog", "Model Ｃafe SKU-12 with next‌step", "workspace")).json()
        assert client.get(search, params={"q": "Cafe"}).json()["items"][0]["quote"] == "Ｃafe"
        hits = client.get(search, params={"q": "next step"}).json()["items"]
        assert len(hits) == 1
        hit = hits[0]
        assert hit["quote"] == "next‌step"
        assert hit["snippet"][hit["start"]:hit["end"]] == hit["quote"]
        assert hit["source_id"] == created["id"] and hit["revision"] == 1
        assert client.get(search, params={"q": "sku-12"}).json()["items"][0]["quote"] == "SKU-12"
        updated = client.post(f"{base}/{created['id']}/revisions", json={"request_id": str(uuid4()),
            "expected_version": 1, "content": "Updated product"})
        assert updated.status_code == 201
        assert client.get(search, params={"q": "sku-12"}).json()["items"] == []
        assert client.get(search, params={"q": "updated"}).json()["items"][0]["revision"] == 2
        assert client.delete(f"{base}/{created['id']}", params={"expected_version": 2}).status_code == 204
        assert client.get(search, params={"q": "updated"}).json()["items"] == []
        assert client.get(search, params={"q": " "}).status_code == 422


def test_exact_identifier_query_does_not_cite_longer_sku_or_version(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'identifiers.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Catalog", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        search = f"/api/workspaces/{wid}/knowledge/search"
        client.post(base, json=source("Nearby identifiers",
            "XSKU-99 SKU-990 SKU-99-A SKU-99.2 RESTORE_EMPTY_EXTRA", "workspace"))
        assert client.get(search, params={"q": "SKU-99"}).json()["items"] == []
        assert client.get(search, params={"q": "RESTORE_EMPTY"}).json()["items"] == []
        exact = client.post(base, json=source("Exact identifiers",
            "SKU-99, RESTORE_EMPTY. Approved identifiers.", "workspace")).json()
        for query in ("SKU-99", "RESTORE_EMPTY"):
            hits = client.get(search, params={"q": query}).json()["items"]
            assert len(hits) == 1 and hits[0]["source_id"] == exact["id"]
            assert hits[0]["quote"] == query


def test_exact_phrase_with_identifier_does_not_cite_embedded_identifier(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'phrase-ids.db'}")) as client:
        wid = client.post("/api/workspaces", json={
            "name": "Catalog", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        search = f"/api/workspaces/{wid}/knowledge/search"
        client.post(base, json=source(
            "Embedded", "XSKU-42 price approved.",
            "workspace"))
        assert client.get(search, params={"q": "SKU-42 price"}).json()["items"] == []
        exact = client.post(base, json=source(
            "Exact", "SKU-42 price approved.",
            "workspace")).json()
        hits = client.get(search, params={"q": "SKU-42 price"}).json()["items"]
        assert [hit["source_id"] for hit in hits] == [exact["id"]]


def test_search_scope_applies_before_reading_private_content(secured):
    client, _, token, _ = secured
    first = workspace(client, token)
    second = workspace(client, token, "Other")
    grant(client, token, first, "editor", "editor")
    grant(client, token, first, "viewer", "viewer")
    admin = {"Authorization": "Bearer " + token()}
    editor = {"Authorization": "Bearer " + token("editor")}
    viewer = {"Authorization": "Bearer " + token("viewer")}
    base = f"/api/workspaces/{first}/knowledge/sources"
    search = f"/api/workspaces/{first}/knowledge/search"
    private = client.post(base, headers=admin, json=source("Private", "shared-word", "private")).json()["id"]
    shared = client.post(base, headers=admin, json=source("Public", "shared-word", "workspace")).json()["id"]
    assert {hit["source_id"] for hit in client.get(search, headers=admin,
        params={"q": "shared-word"}).json()["items"]} == {private, shared}
    assert {hit["source_id"] for hit in client.get(search, headers=editor,
        params={"q": "shared-word"}).json()["items"]} == {shared}
    assert {hit["source_id"] for hit in client.get(search, headers=viewer,
        params={"q": "shared-word"}).json()["items"]} == {shared}
    assert client.get(f"/api/workspaces/{second}/knowledge/search", headers=editor,
        params={"q": "shared-word"}).status_code == 403
    assert client.get(f"/api/workspaces/{second}/knowledge/search", headers=admin,
        params={"q": "shared-word"}).json()["items"] == []


def test_synonym_fallback_uses_visible_original_text_for_citations(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, "catalog-reader", "viewer")
    manager = {"Authorization": "Bearer " + token()}
    reader = {"Authorization": "Bearer " + token("catalog-reader")}
    base = f"/api/workspaces/{wid}/knowledge"
    original = "Record a clear objective for each work space."
    shared = client.post(base + "/sources", headers=manager,
        json=source("Team handbook", original, "workspace")).json()
    client.post(base + "/sources", headers=manager,
        json=source("Private handbook", "An internal objective was set for the work space.", "private"))
    hits = client.get(base + "/search", headers=reader, params={"q": "workspace goals"}).json()["items"]
    assert [item["source_id"] for item in hits] == [shared["id"]]
    hit = hits[0]
    assert hit["quote"] == original[hit["start"]:hit["end"]]
    assert "objective" in hit["quote"] and "work space" in hit["quote"]
    assert client.get(base + "/search", headers=reader,
        params={"q": "workspace goals SKU-27"}).json()["items"] == []


def test_search_refuses_revision_with_broken_content_digest(tmp_path):
    url = f"sqlite:///{tmp_path / 'corrupt.db'}"
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        sid = client.post(base, json=source(content="original marker")).json()["id"]
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            session.query(KnowledgeRevisionRow).filter_by(source_id=sid).one().content = "changed marker"
        assert client.get(f"/api/workspaces/{wid}/knowledge/search", params={"q": "original"}).status_code == 503
        engine.dispose()


def test_multi_term_fallback_is_scoped_and_cites_current_text(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'fallback.db'}")) as client:
        first = client.post("/api/workspaces", json={
            "name": "Store operations", "blueprint_id": "blank"}).json()["id"]
        second = client.post("/api/workspaces", json={
            "name": "Other workspace", "blueprint_id": "blank"}).json()["id"]
        original = "WooCommerce products use a Read key. Verify access before publishing a catalogue."
        base = f"/api/workspaces/{first}/knowledge/sources"
        saved = client.post(base, json=source("WooCommerce access", original, "workspace")).json()
        client.post(f"/api/workspaces/{second}/knowledge/sources", json=source(
            "Other", "WooCommerce read access should remain private to another workspace.", "workspace"))
        query = "verify WooCommerce read access"
        hits = client.get(f"/api/workspaces/{first}/knowledge/search", params={"q": query}).json()["items"]
        assert len(hits) == 1 and hits[0]["source_id"] == saved["id"]
        assert hits[0]["quote"] == original[hits[0]["start"]:hits[0]["end"]]
        assert hits[0]["revision"] == 1
        revised = client.post(f"{base}/{saved['id']}/revisions", json={
            "request_id": str(uuid4()), "expected_version": 1,
            "content": "The catalogue has no current access instruction."})
        assert revised.status_code == 201
        assert client.get(f"/api/workspaces/{first}/knowledge/search",
                          params={"q": query}).json()["items"] == []


def test_fallback_prefers_named_topic_over_generic_body_terms(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'topic-rank.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        relevant = client.post(base, json=source("Payment",
            "Archive the version record before changing any charge.", "workspace")).json()
        client.post(base, json=source("Receipt",
            "Archive and restore each version of the receipt.", "workspace"))
        hits = client.get(f"/api/workspaces/{wid}/knowledge/search",
                          params={"q": "Payment archive restore version"}).json()["items"]
        assert len(hits) == 1 and hits[0]["source_id"] == relevant["id"]
        assert hits[0]["quote"] == "Archive the version record before changing any charge."[
            hits[0]["start"]:hits[0]["end"]]


def test_fallback_ignores_question_words_without_guessing(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'question-words.db'}")) as client:
        wid = client.post("/api/workspaces", json={
            "name": "Operations", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        search = f"/api/workspaces/{wid}/knowledge/search"
        content = "The panel records manager approval for a product change and retains the result."
        relevant = client.post(base, json=source("Product", content, "workspace")).json()
        client.post(base, json=source("Manager", "The panel records manager approval for staff leave.", "workspace"))
        hits = client.get(search, params={
            "q": "How does manager approval for a product change"}).json()["items"]
        assert [hit["source_id"] for hit in hits] == [relevant["id"]]
        assert hits[0]["quote"] == content[hits[0]["start"]:hits[0]["end"]]
        assert client.get(search, params={"q": "How does this"}).json()["items"] == []


def test_fallback_does_not_guess_changed_sku_or_version(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'identifier.db'}")) as client:
        wid = client.post("/api/workspaces", json={
            "name": "Catalog", "blueprint_id": "blank"}).json()["id"]
        client.post(f"/api/workspaces/{wid}/knowledge/sources", json=source(
            "Catalog", "SKU-99 has a reviewed price and stock status.", "workspace"))
        search = f"/api/workspaces/{wid}/knowledge/search"
        assert client.get(search, params={"q": "SKU-42 price"}).json()["items"] == []
        assert client.get(search, params={"q": "SKU-99"}).json()["items"][0]["quote"] == "SKU-99"


def test_mixed_numeric_identifier_keeps_hyphenated_topic_as_context(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'mixed-topic.db'}")) as client:
        wid = client.post("/api/workspaces", json={
            "name": "Docs", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        search = f"/api/workspaces/{wid}/knowledge/search"
        relevant = client.post(base, json=source(
            "Context preview", "CTX-01-B describes the context-preview endpoint.",
            "workspace")).json()
        client.post(base, json=source(
            "Other version", "CTX-01-BB describes the context-preview endpoint.",
            "workspace"))
        hits = client.get(search, params={"q": "CTX-01-B context-preview"}).json()["items"]
        assert [hit["source_id"] for hit in hits] == [relevant["id"]]
        assert "CTX-01-B" in hits[0]["quote"]
        assert client.get(search, params={"q": "CTX-01-C context-preview"}).json()["items"] == []


def test_fallback_requires_exact_identifier_and_cites_its_local_context(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'identifier-context.db'}")) as client:
        wid = client.post("/api/workspaces", json={
            "name": "Evaluation", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        search = f"/api/workspaces/{wid}/knowledge/search"
        evaluation = "KN-06 reports corpus precision and recall for this baseline."
        selected = client.post(base, json=source("Evaluation", evaluation, "workspace")).json()
        client.post(base, json=source("Nearby evaluation",
            "KN-060 reports corpus precision and recall for another baseline.", "workspace"))
        hits = client.get(search, params={"q": "KN-06 corpus precision recall"}).json()["items"]
        assert [hit["source_id"] for hit in hits] == [selected["id"]]
        assert "KN-06" in hits[0]["quote"] and "precision" in hits[0]["quote"]
        assert hits[0]["quote"] == evaluation[hits[0]["start"]:hits[0]["end"]]

        item = client.post(base, json=source("Price", "SKU-42 has a reviewed price.", "workspace")).json()
        client.post(base, json=source("Nearby price", "SKU-420 has a reviewed price.", "workspace"))
        priced = client.get(search, params={"q": "SKU-42 price"}).json()["items"]
        assert [hit["source_id"] for hit in priced] == [item["id"]]
        assert "SKU-42" in priced[0]["quote"] and "price" in priced[0]["quote"]
        assert client.get(search, params={"q": "SKU-43 price"}).json()["items"] == []
        assert client.get(search, params={"q": "KN-06 SKU-42 price"}).json()["items"] == []


def test_fallback_keeps_schema_field_queries_unanchored(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'schema-fields.db'}")) as client:
        wid = client.post("/api/workspaces", json={
            "name": "Goals", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        content = "Goal baseline_value and target_value are set before horizon_on is recorded."
        goal = client.post(base, json=source("Goal fields", content, "workspace")).json()
        hits = client.get(f"/api/workspaces/{wid}/knowledge/search", params={
            "q": "Goal baseline_value target_value horizon_on"}).json()["items"]
        assert [hit["source_id"] for hit in hits] == [goal["id"]]
        assert hits[0]["quote"] == content[hits[0]["start"]:hits[0]["end"]]


def test_fallback_cites_two_terms_across_adjacent_lines(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'multiline.db'}")) as client:
        wid = client.post("/api/workspaces", json={
            "name": "Catalog", "blueprint_id": "blank"}).json()["id"]
        text = "Prices of the existing products are preserved.\nNew products use a nine-variation matrix."
        saved = client.post(f"/api/workspaces/{wid}/knowledge/sources", json=source(
            "Reviewed perfume catalog", text, "workspace")).json()
        hits = client.get(f"/api/workspaces/{wid}/knowledge/search", params={
            "q": "perfume variation prices"}).json()["items"]
        assert len(hits) == 1 and hits[0]["source_id"] == saved["id"]
        assert "Prices" in hits[0]["quote"] and "variation" in hits[0]["quote"]
        assert hits[0]["quote"] == text[hits[0]["start"]:hits[0]["end"]]


def test_synonym_queries_match_plural_forms(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'synonym-plurals.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Project handbook", "blueprint_id": "blank"}).json()["id"]
        body = "Groups define a separate spending limit for new initiatives and review it."
        search = f"/api/workspaces/{wid}/knowledge/search"
        item = client.post(f"/api/workspaces/{wid}/knowledge/sources",
                           json=source("Team handbook", body, "workspace")).json()
        hits = client.get(search, params={"q": "project team budget"}).json()["items"]
        assert [hit["source_id"] for hit in hits] == [item["id"]]
        assert hits[0]["quote"] == body[hits[0]["start"]:hits[0]["end"]]


def test_fallback_cites_bounded_distant_terms_without_joining_unrelated_sections(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'wide-fallback.db'}")) as client:
        wid = client.post("/api/workspaces", json={
            "name": "Operations", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        search = f"/api/workspaces/{wid}/knowledge/search"
        nearby = "Release notes: plugin " + ("routine " * 55) + "packages are reviewed."
        distant = "Release notes: plugin " + ("routine " * 110) + "packages are reviewed."
        accepted = client.post(base, json=source("Operations", nearby, "workspace")).json()
        client.post(base, json=source("Other operations", distant, "workspace"))
        hits = client.get(search, params={"q": "release packages"}).json()["items"]
        assert [hit["source_id"] for hit in hits] == [accepted["id"]]
        assert "Release" in hits[0]["quote"] and "packages" in hits[0]["quote"]
        assert hits[0]["quote"] == nearby[hits[0]["start"]:hits[0]["end"]]
        assert len(hits[0]["quote"]) <= 700


def test_fallback_keeps_private_and_workspace_scopes(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, "Other")
    grant(client, token, wid, "viewer", "viewer")
    admin = {"Authorization": "Bearer " + token()}
    viewer = {"Authorization": "Bearer " + token("viewer")}
    base = f"/api/workspaces/{wid}/knowledge/sources"
    secret = client.post(base, headers=admin, json=source(
        "Private operations", "Server credentials need a private rotation plan.", "private")).json()["id"]
    shared = client.post(base, headers=admin, json=source(
        "Shared operations", "Server deployment needs a public review plan.", "workspace")).json()["id"]
    query = "server review plan"
    search = f"/api/workspaces/{wid}/knowledge/search"
    assert [hit["source_id"] for hit in client.get(search, headers=viewer,
        params={"q": query}).json()["items"]] == [shared]
    private_query = "server private rotation"
    assert client.get(search, headers=viewer, params={"q": private_query}).json()["items"] == []
    assert [hit["source_id"] for hit in client.get(search, headers=admin,
        params={"q": private_query}).json()["items"]] == [secret]
    assert client.get(f"/api/workspaces/{other}/knowledge/search", headers=admin,
        params={"q": query}).json()["items"] == []
