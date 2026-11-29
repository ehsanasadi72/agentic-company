import hashlib
import json
from pathlib import Path
import sys
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import accept_woo_catalog as pilot  # noqa: E402


class CatalogFixture:
    def __init__(self):
        self.workspace, self.project, self.site, self.environment = (str(uuid4()) for _ in range(4))
        self.mode = "staging"
        self.configured = True
        self.lookup_count = 0

    def request(self, method, path, body=None):
        if method == "GET" and path.endswith(f"/projects/{self.project}"):
            return {"status": "active", "version": 2}
        if method == "GET" and path.endswith("/sites?limit=100"):
            return {"items": [{"id": self.site, "status": "active", "environments": [{
                "id": self.environment, "site_id":self.site, "origin":"https://staging.example",
                "version":1, "kind":self.mode, "status":"active"}]}]}
        if method == "GET" and path.endswith("/catalog"):
            assert f"/projects/{self.project}/sites/{self.site}/" in path
            return {"status": "configured" if self.configured else "unconfigured"}
        assert method == "POST" and body["expected_environment_version"] == 1 and body["expected_project_version"] == 2
        self.lookup_count += 1
        sku = body["sku"]
        present = sku in {"simple", "variable"}
        variations = [{"id": 1, "sku": "fixture", "status": "publish"}] if sku == "variable" else []
        result = {"workspace_id":self.workspace, "site_id":self.site, "environment_id":self.environment,
            "project_id":self.project, "project_version":2, "environment_version":1,
            "origin":"https://staging.example", "sku":sku, "status":"found" if present else "not_found",
            "product":{"id":42,"sku":sku,"type":sku} if present else None,
            "variations":variations,"variation_count":len(variations)}
        raw = json.dumps(result, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")
        return {**result, "sha256":hashlib.sha256(raw).hexdigest()}


def test_staging_check_is_read_only_until_explicitly_executed(monkeypatch, tmp_path, capsys):
    fixture = CatalogFixture()
    monkeypatch.setattr(pilot, "LocalApi", lambda *_args, **_kwargs: fixture)
    args = ["--workspace-id",fixture.workspace,"--project-id",fixture.project,"--site-id",fixture.site,
            "--environment-id",fixture.environment,"--output-dir",str(tmp_path)]
    assert pilot.main(args) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "READY" and fixture.lookup_count == 0
    fixture.configured = False
    assert pilot.main(args + ["--execute", "--simple-sku", "simple", "--variable-sku", "variable"]) == 1
    assert fixture.lookup_count == 0
    fixture.configured = True
    assert pilot.main(args + ["--execute", "--simple-sku", "simple", "--variable-sku", "variable"]) == 0
    result = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert result["status"] == "PASS" and fixture.lookup_count == 3
    assert [row["case"] for row in result["cases"]] == ["simple", "variable", "missing"]
    assert not any("sku" in row for row in result["cases"])


def test_production_and_foreign_receipts_fail_closed():
    fixture = CatalogFixture()
    fixture.mode = "production"
    ids = (fixture.workspace, fixture.project, fixture.site, fixture.environment)
    with pytest.raises(pilot.AcceptanceError, match="ACTIVE_STAGING_REQUIRED"):
        pilot.staging_target(fixture, *ids)
    assert fixture.lookup_count == 0
    fixture.mode = "staging"
    route, env, _ = pilot.staging_target(fixture, *ids)
    with pytest.raises(pilot.AcceptanceError, match="CATALOG_EVIDENCE_SCOPE_OR_STATUS_INVALID"):
        pilot.read_case(fixture, route, {**env, "workspace_id": str(uuid4())}, "simple", "simple")
    with pytest.raises(pilot.AcceptanceError, match="CATALOG_EVIDENCE_SCOPE_OR_STATUS_INVALID"):
        pilot.read_case(fixture, route, {**env, "project_id": str(uuid4())}, "simple", "simple")
