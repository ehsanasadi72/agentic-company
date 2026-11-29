"""Exercise Agent profile readiness and sections with scoped browser-only fixtures."""

import argparse
import json

from playwright.sync_api import sync_playwright


AGENT = "00000000-0000-4000-8000-000000000781"


def run(base_url: str, workspace_id: str, chrome: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            model = {"agent_id": AGENT, "model_profile_id": "model-1", "model_id": "example/catalog",
                     "version": 2, "consultation_readiness": {"ready": True,
                        "max_reservation_microusd": 1000, "reservation_currency": "USD", "output_tokens": 500}}
            for scenario, binding_status, binding_body, expected in (
                ("unassigned", 200, {"agent_id": AGENT, "model_profile_id": None, "version": 1, "execution_available": False}, "No model is assigned."),
                ("available", 200, model, "Workspace budget and model setup allow a specialist consultation."),
                ("unavailable", 403, {"detail": "Forbidden"}, "Model readiness is unavailable."),
                ("disabled", 200, model, "This profile is disabled."),
                ("viewer", 200, model, "An administrator can check model readiness."),
                ("foreign-binding", 200, {"agent_id": "another-agent", "model_profile_id": "foreign-model", "version": 2, "execution_available": True}, "Model readiness is unavailable."),
            ):
                page = browser.new_page(viewport={"width": 390, "height": 844})
                writes, errors = [], []
                grant_reads = []
                page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
                page.on("request", lambda request: grant_reads.append(request.url) if request.url.endswith('/tool-grants') else None)
                page.on("pageerror", lambda error: errors.append(str(error)))
                prefix = f"**/api/workspaces/{workspace_id}"
                page.route(prefix + '/capabilities', lambda route: route.fulfill(json={
                    'mode': 'local', 'role': 'viewer' if scenario == 'viewer' else 'operator',
                    'edit': scenario != 'viewer', 'review': scenario != 'viewer', 'manage': scenario != 'viewer', 'operations': []}))
                profile = {"id": AGENT, "workspace_id": workspace_id, "name": "Catalog Agent", "role": "Catalog manager",
                           "capabilities": ["catalog"], "skills": ["product-intake"], "model_profile": None,
                           "enabled": scenario != "disabled", "version": 1}
                page.route(prefix + "/organization/agents", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps([profile])))
                page.route(prefix + "/organization/teams", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps([{"id": "team-1", "workspace_id": workspace_id, "name": "Catalog", "member_ids": [AGENT]}])))
                page.route(prefix + "/organization/relations", lambda route: route.fulfill(status=200, content_type="application/json", body="[]"))
                binding_reads = []
                def binding(route):
                    binding_reads.append(route.request.url)
                    route.fulfill(status=binding_status, json=binding_body)
                page.route(prefix + f"/model-connections/agent-bindings/{AGENT}*", binding)
                grant = lambda grant_id, status: {"id": grant_id, "agent_id": AGENT, "tool_key": "knowledge.search", "tool_version": 1,
                    "scope": {"visibility": "workspace"}, "max_calls": 3, "used_calls": 0, "status": status, "version": 1,
                    "expires_at": "2027-01-01T00:00:00Z", "created_at": "2026-01-01T00:00:00Z"}
                page.route(prefix + f"/organization/agents/{AGENT}/tool-grants", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps({"items": [grant("grant-1", "active"), grant("grant-2", "revoked")]})))
                page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/team/agents/{AGENT}", wait_until="networkidle")
                page.get_by_text(expected, exact=False).first.wait_for()
                page.get_by_role("button", name="Configuration").click()
                assert page.get_by_text("Advisory skills").count() == 1
                assert page.get_by_text("product-intake", exact=True).count() == 1
                if scenario == 'viewer':
                    assert not grant_reads and not binding_reads
                    assert page.get_by_text("Only administrators can view tool grants.").count() == 1
                    assert page.get_by_text("example/catalog", exact=True).count() == 0
                else:
                    assert any('?include_consultation_readiness=true' in url for url in binding_reads)
                    assert page.get_by_text("active · 0/3 calls used", exact=True).count() == 1
                    assert page.get_by_text("revoked · 0/3 calls used", exact=True).count() == 1
                if scenario in ('available', 'disabled'):
                    assert page.get_by_text("example/catalog", exact=True).count() == 1
                if scenario == 'foreign-binding':
                    assert 'foreign-model' not in page.locator('body').inner_text()
                page.get_by_role("button", name="Relationships").click()
                assert page.get_by_role("heading", name="Configured relationships").count() == 1
                page.get_by_role("button", name="Overview").click()
                assert page.get_by_role("heading", name="Related work").count() == 1
                if scenario == "disabled":
                    assert page.get_by_role("link", name="Start a conversation").count() == 0
                assert not writes and not errors and not page.evaluate("document.documentElement.scrollWidth > innerWidth"), (scenario, writes, errors)
                page.close()
            print(json.dumps({"agent_profile": "pass", "readiness_states": 6, "configuration_references": "pass", "viewer_grant_reads": 0, "writes": 0, "pageerrors": 0}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
