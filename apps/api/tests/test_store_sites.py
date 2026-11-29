import hashlib
import json
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from agentic_company import woo_catalog
from agentic_company.main import create_app
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.security_models import SecurityAuditRow


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTIC_COMPANY_WOO_SECRETS_DIR", raising=False)
    app = create_app("sqlite:///" + str(tmp_path / "stores.db"))
    with TestClient(app) as client:
        def workspace(name):
            response = client.post("/api/workspaces", json={"name": name, "blueprint_id": "autonomous-company"})
            assert response.status_code == 201
            return "/api/workspaces/" + response.json()["id"]

        yield client, app, workspace("Store company"), workspace("Second company")


def create_site(client, root, slug="store"):
    response = client.post(root + "/sites", json={"slug": slug, "name": "Store " + slug})
    assert response.status_code == 201, response.text
    return root + "/sites/" + response.json()["id"]


def create_environment(client, site, *, origin="https://staging.example.com", kind="staging", slug="test"):
    response = client.post(site + "/environments", json={"slug": slug, "kind": kind, "origin": origin})
    assert response.status_code == 201, response.text
    return site + "/environments/" + response.json()["id"]


def credentials(root, address, monkeypatch, tmp_path, origin="https://staging.example.com"):
    monkeypatch.setenv("AGENTIC_COMPANY_WOO_SECRETS_DIR", str(tmp_path))
    path = tmp_path / (root.split("/")[-1] + "." + address.split("/")[-1] + ".json")
    path.touch(mode=0o600)
    path.write_text(json.dumps({"origin": origin, "consumer_key": "ck_" + "a" * 40,
                                "consumer_secret": "cs_" + "b" * 40}))
    return path


def test_scoped_site_environment_and_project_links(setup):
    client, _, first, second = setup
    site = create_site(client, first)
    env = create_environment(client, site)
    assert create_site(client, first) == site
    assert create_environment(client, site) == env
    conflict = client.post(site + "/environments", json={"slug":"other", "kind":"production",
                                                          "origin":"https://staging.example.com/"})
    assert conflict.status_code == 409
    assert client.post(first + "/sites", json={"slug":"store","name":"Different"}).status_code == 409
    foreign_site = create_site(client, second)
    project = client.post(first + "/projects", json={"request_id":str(uuid4()),"name":"Shared themes"}).json()
    path = first + "/projects/" + project["id"] + "/sites"
    assert client.put(path + "/" + foreign_site.split("/")[-1]).status_code == 404
    assert client.put(path + "/" + site.split("/")[-1]).status_code == 200
    assert client.put(path + "/" + site.split("/")[-1]).status_code == 200
    inventory = client.get(path).json()["items"]
    assert [row["id"] for row in inventory] == [site.split("/")[-1]]
    assert inventory[0]["environments"][0]["origin"] == "https://staging.example.com"
    assert client.get(path.replace(first, second)).status_code == 404
    assert client.get(env.replace(first, second) + "/catalog").status_code == 404
    assert client.get(env.replace(site, foreign_site) + "/catalog").status_code == 404
    assert client.delete(path + "/" + site.split("/")[-1]).status_code == 204
    assert client.get(path).json()["items"] == []


@pytest.mark.parametrize("origin", ["https://user@site.example.com", "https://site.example.com?foo=bar",
    "https://site.example.com/wp", "https://localhost", "https://a._b.example.com", "https://127.0.0.1",
    "http://site.example.com", "https://site.example.com:443"])
def test_invalid_environment_origins(setup, origin):
    client, _, first, _ = setup
    site = create_site(client, first)
    resp = client.post(site + "/environments", json={"slug":"stage", "kind":"staging", "origin":origin})
    assert resp.status_code == 422


def test_no_egress_for_unconfigured_wrong_version_and_production(setup, monkeypatch, tmp_path):
    client, _, root, _ = setup
    site = create_site(client, root)
    stage = create_environment(client, site)
    prod = create_environment(client, site, origin="https://www.example.com", kind="production", slug="prod")
    monkeypatch.setattr(woo_catalog, "_request_https", lambda *_: pytest.fail("No egress expected"))
    path = stage + "/catalog"
    body = {"sku":"SAMPLE", "expected_environment_version":1}
    assert client.get(path).json() == {"status":"unconfigured"}
    assert client.post(path, json=body).status_code == 409
    file = credentials(root, stage, monkeypatch, tmp_path)
    file.chmod(0o644)
    assert client.get(path).json() == {"status":"unconfigured"}
    file.chmod(0o600)
    assert client.get(path).json() == {"status":"configured"}
    assert client.post(path, json={**body, "sku":"a,b"}).status_code == 422
    assert client.post(path, json={**body, "expected_environment_version":35}).status_code == 409
    credentials(root, prod, monkeypatch, tmp_path, "https://www.example.com")
    assert client.post(prod + "/catalog", json=body).status_code == 403
    assert client.patch(stage, json={"status":"archived", "expected_version":1}).status_code == 200
    assert client.patch(stage, json={"status":"active", "expected_version":1}).status_code == 409
    assert client.post(path, json={**body, "expected_environment_version":2}).status_code == 409


def test_staging_exact_sku_variations_hash_audit_and_no_secret(setup, monkeypatch, tmp_path):
    client, app, root, _ = setup
    stage = create_environment(client, create_site(client, root))
    credentials(root, stage, monkeypatch, tmp_path)
    calls = []
    sample = {"id":7, "name":"A fragrance", "type":"variable", "sku":"Edition-A",
              "status":"publish", "variations":list(range(31, 52)), "unexpected":"private-value"}

    def transport(host, path, method, body, headers, timeout, response_limit, media):
        assert host == "staging.example.com" and method == "GET" and body is None
        assert headers["Authorization"].startswith("Basic ")
        assert 5 <= timeout <= 7 and response_limit == 65536 and media == {"application/json"}
        parts = urlsplit(path)
        query = parse_qs(parts.query)
        calls.append((parts.path, query))
        if parts.path == "/wp-json/wc/v3/products":
            assert query["sku"] == ["Edition-A"]
            data = [sample]
        else:
            assert parts.path == "/wp-json/wc/v3/products/7/variations"
            ids = range(31, 51) if query["page"] == ["1"] else [51]
            data = [{"id":i, "sku":f"A-{i}", "status":"publish"} for i in ids]
        return json.dumps(data).encode(), "application/json"

    monkeypatch.setattr(woo_catalog, "_request_https", transport)
    response = client.post(stage + "/catalog", json={"sku":"Edition-A", "expected_environment_version":1})
    assert response.status_code == 200, response.text
    assert len(calls) == 3
    result = response.json()
    assert result["status"] == "found" and result["variation_count"] == len(result["variations"]) == 21
    assert "private-value" not in response.text
    material = json.dumps({key: value for key, value in result.items() if key != "sha256"},
                          ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")
    assert result["sha256"] == hashlib.sha256(material).hexdigest()
    with app.state.security.factory() as session:
        audit = session.scalars(select(SecurityAuditRow).order_by(SecurityAuditRow.id)).all()
        assert {row.action for row in audit} == {"woocommerce_catalog_requested", "woocommerce_catalog_completed"}
        assert all("Edition" not in row.bindings_json for row in audit)


@pytest.mark.parametrize("error,status", [
    (ProviderEgressError("PROVIDER_REJECTED", http_status=401), 502),
    (ProviderEgressError("REDIRECT_BLOCKED", http_status=302), 502),
    (ProviderEgressError("PROVIDER_REJECTED", http_status=429), 429),
    (ProviderEgressError("PROVIDER_TIMEOUT"), 504),
])
def test_safe_upstream_errors_without_retry(setup, monkeypatch, tmp_path, error, status):
    client, _, root, _ = setup
    stage = create_environment(client, create_site(client, root))
    credentials(root, stage, monkeypatch, tmp_path)
    calls = []

    def transport(*args):
        calls.append(args[1])
        raise error

    monkeypatch.setattr(woo_catalog, "_request_https", transport)
    response = client.post(stage + "/catalog", json={"sku":"A", "expected_environment_version":1})
    assert response.status_code == status and len(calls) == 1
    assert "Basic" not in response.text


@pytest.mark.parametrize("data,status", [
    ([], 200),
    ([{"id":1,"name":"Simple","type":"simple","status":"publish","sku":"A","variations":[]}], 200),
    ([{"id":1,"name":"Simple","type":"simple","status":"publish","sku":"A"}] * 2, 409),
    ([{"id":1,"name":"Wrong","type":"simple","status":"publish","sku":"B"}], 502),
    ({"code":"bad"}, 502),
])
def test_catalog_collection_bounds_and_identity(setup, monkeypatch, tmp_path, data, status):
    client, _, root, _ = setup
    stage = create_environment(client, create_site(client, root))
    credentials(root, stage, monkeypatch, tmp_path)
    monkeypatch.setattr(woo_catalog, "_request_https", lambda *_: (json.dumps(data).encode(), "application/json"))
    response = client.post(stage + "/catalog", json={"sku":"A", "expected_environment_version":1})
    assert response.status_code == status
    if status == 200:
        assert response.json()["status"] == ("found" if data else "not_found")


def test_same_sku_is_read_only_from_its_selected_environment(setup, monkeypatch, tmp_path):
    client, _, root, _ = setup
    site = create_site(client, root)
    first = create_environment(client, site)
    second = create_environment(client, site, origin="https://other-staging.example.com", slug="other-stage")
    credentials(root, first, monkeypatch, tmp_path)
    file = credentials(root, second, monkeypatch, tmp_path, "https://other-staging.example.com")
    record = json.loads(file.read_text())
    record["consumer_key"] = "ck_" + "f" * 40
    file.write_text(json.dumps(record))
    sent = []

    def transport(host, path, method, body, headers, *_):
        sent.append((host, headers["Authorization"]))
        product_id = len(sent)
        return json.dumps([{"id":product_id,"name":"Product","type":"simple","status":"publish","sku":"SHARED"}]).encode(), "application/json"

    monkeypatch.setattr(woo_catalog, "_request_https", transport)
    first_result, second_result = [client.post(env + "/catalog", json={
        "sku":"SHARED", "expected_environment_version":1}).json() for env in (first, second)]
    assert [first_result["product"]["id"], second_result["product"]["id"]] == [1, 2]
    assert [host for host, _ in sent] == ["staging.example.com", "other-staging.example.com"]
    assert sent[0][1] != sent[1][1]
    record["origin"] = "https://staging.example.com"
    file.write_text(json.dumps(record))
    assert client.post(second + "/catalog", json={"sku":"SHARED","expected_environment_version":1}).status_code == 409
    assert len(sent) == 2


def test_project_catalog_requires_current_link_and_binds_project_to_evidence(setup, monkeypatch, tmp_path):
    client, _, first, second = setup
    site = create_site(client, first)
    site_id = site.rsplit("/", 1)[-1]
    stage = create_environment(client, site)
    environment_id = stage.rsplit("/", 1)[-1]
    credentials(first, stage, monkeypatch, tmp_path)
    project = client.post(first + "/projects", json={"request_id": str(uuid4()), "name": "Store setup"}).json()
    link = first + f"/projects/{project['id']}/sites/{site_id}"
    route = link + f"/environments/{environment_id}/catalog"
    body = {"sku": "TEST", "expected_environment_version": 1, "expected_project_version": 1}
    calls = []
    unlink_during_request = False

    def transport(host, path, method, *_):
        assert host == "staging.example.com" and method == "GET"
        calls.append(path)
        if unlink_during_request:
            assert client.delete(link).status_code == 204
        return b"[]", "application/json"

    monkeypatch.setattr(woo_catalog, "_request_https", transport)
    assert client.get(route).status_code == 404
    assert client.post(route, json=body).status_code == 404
    assert client.put(link).status_code == 200
    assert client.get(route).json() == {"status": "configured"}
    assert client.post(route.replace(first, second), json=body).status_code == 404
    assert client.post(route, json={**body, "expected_project_version": 2}).status_code == 409
    assert not calls

    report = client.post(route, json=body)
    assert report.status_code == 200, report.text
    evidence = report.json()
    assert evidence["project_id"] == project["id"] and evidence["project_version"] == 1
    assert evidence["environment_version"] == 1 and evidence["status"] == "not_found"
    data = {key: value for key, value in evidence.items() if key != "sha256"}
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    assert evidence["sha256"] == hashlib.sha256(encoded).hexdigest()

    unlink_during_request = True
    expired = client.post(route, json=body)
    assert expired.status_code == 404 and "sha256" not in expired.json()
    assert len(calls) == 2


def test_project_catalog_rejects_response_after_credential_revocation(setup, monkeypatch, tmp_path):
    client, _, root, _ = setup
    site = create_site(client, root)
    stage = create_environment(client, site)
    key_file = credentials(root, stage, monkeypatch, tmp_path)
    project = client.post(root + "/projects", json={"request_id": str(uuid4()), "name": "Catalog test"}).json()
    link = root + f"/projects/{project['id']}/sites/{site.rsplit('/', 1)[-1]}"
    assert client.put(link).status_code == 200
    route = link + f"/environments/{stage.rsplit('/', 1)[-1]}/catalog"
    calls = []

    def transport(_, path, method, *_args):
        assert method == "GET"
        calls.append(path)
        key_file.unlink()
        return b"[]", "application/json"

    monkeypatch.setattr(woo_catalog, "_request_https", transport)
    body = {"sku": "TEST", "expected_environment_version": 1, "expected_project_version": 1}
    result = client.post(route, json=body)
    assert result.status_code == 409 and "credentials changed" in result.json()["detail"]
    assert "sha256" not in result.json()
    assert client.get(route).json() == {"status": "unconfigured"}
    assert client.post(route, json=body).status_code == 409
    assert len(calls) == 1
