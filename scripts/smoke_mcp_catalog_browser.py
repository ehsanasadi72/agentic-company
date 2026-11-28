"""Verify MCP settings with a synthetic workspace and explicit API fixtures."""

import argparse
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


WORKSPACE = "12345678-1234-4123-8123-123456789abc"
SERVER = "12345678-1234-4123-8123-123456789def"
ENDPOINT = "https://tools.example.invalid/mcp"
HASH = "a" * 64


def check(base_url, chrome):
    root = f"/api/workspaces/{WORKSPACE}"
    path = root + "/mcp-servers"
    registration = None
    discovery_requests = []
    has_access = True

    def route_api(route):
        nonlocal registration
        request = route.request
        received = urlsplit(request.url).path
        if request.method == "GET":
            values = {
                "/api/auth/session": {"authenticated": True, "mode": "local", "identity_id": "fixture"},
                "/api/blueprints": [],
                "/api/workspaces": [{"id": WORKSPACE, "name": "Workshop", "blueprint_id": "blank",
                                     "description": "", "created_at": "2026-11-22T00:00:00Z"}],
                root + "/capabilities": {"mode": "local", "role": "operator", "manage": has_access,
                    "operations": [{"method": method, "route": pattern} for method, pattern in [
                        ("POST", path), ("PATCH", path + "/{server_id}"),
                        ("POST", path + "/{server_id}/discover"),
                    ]]},
                root + "/missions": [],
                root + "/setup": {"enabled_agents": 0, "workers": [], "ready_checkouts": 0, "ready_worktrees": 0},
                root + "/model-connections": [],
                root + "/model-runs/unknown": {"items": [], "next_cursor": None},
                path: [registration] if registration else [],
            }
            if received not in values:
                return route.fulfill(status=404, json={"detail": "Outside this browser fixture"})
            return route.fulfill(json=values[received])
        if received == path and request.method == "POST":
            assert request.post_data_json == {"name": "Sample catalog", "endpoint": ENDPOINT}
            registration = {"id": SERVER, "name": "Sample catalog", "endpoint": ENDPOINT, "enabled": True,
                            "approved": True, "version": 1, "catalog_sha256": None, "tools": []}
            return route.fulfill(status=201, json=registration)
        if received == f"{path}/{SERVER}/discover" and request.method == "POST":
            discovery_requests.append(request.post_data_json)
            if registration["catalog_sha256"]:
                return route.fulfill(status=502, json={"detail": "Unsupported catalog"})
            registration = {**registration, "version": 2, "catalog_sha256": HASH,
                            "tools": [{"name": "sample_digest", "description": "Read a sample digest",
                                       "input_schema": {"type": "object"}}]}
            return route.fulfill(json=registration)
        if received == f"{path}/{SERVER}" and request.method == "PATCH":
            assert request.post_data_json == {"enabled": False, "expected_version": 2}
            registration = {**registration, "enabled": False, "version": 3}
            return route.fulfill(json=registration)
        return route.fulfill(status=405)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.route("**/api/**", route_api)
        page.goto(f"{base_url.rstrip('/')}/workspaces/{WORKSPACE}/settings")
        settings = page.locator("details").filter(has=page.get_by_text("MCP servers", exact=True))
        settings.locator("summary").click()
        settings.get_by_label("MCP endpoint").fill(ENDPOINT)
        settings.get_by_label("Server name").fill("Sample catalog")
        settings.get_by_role("button", name="Register server").click()
        expect(settings.get_by_role("status")).to_contain_text("Registered Sample catalog")
        settings.get_by_role("button", name="Discover tools").click()
        expect(settings.get_by_role("status")).to_contain_text("Catalog saved")
        expect(settings.get_by_text("Discovery enabled · Revision 2")).to_be_visible()
        settings.get_by_text("Saved catalog (1 tool)", exact=True).click()
        expect(settings.get_by_text(HASH)).to_be_visible()
        settings.get_by_role("button", name="Refresh catalog").click()
        expect(settings.get_by_role("alert")).to_contain_text("Discovery failed")
        expect(settings.get_by_text("sample_digest", exact=True)).to_be_visible()
        settings.get_by_role("button", name="Disable server").click()
        expect(settings.get_by_text("Discovery disabled · Revision 3")).to_be_visible()
        expect(settings.get_by_role("button", name="Refresh catalog")).to_be_disabled()
        expect(settings.get_by_text(HASH)).to_be_visible()
        assert discovery_requests == [{"expected_version": 1}, {"expected_version": 2}]
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        has_access = False
        page.reload()
        expect(page.get_by_role("heading", name="Settings")).to_be_visible()
        expect(page.get_by_text("MCP servers", exact=True)).to_have_count(0)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    check(args.base_url, args.chrome)
    print("MCP catalog settings, failed refresh, disable, and access checks passed.")
