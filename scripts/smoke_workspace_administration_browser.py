"""Verify the administration controls against synthetic membership and audit records."""

import argparse
import json
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


WORKSPACE = "12345678-1234-4123-8123-123456789abc"
SELF = "fixture-current-admin"
TARGET = "fixture-member"


def check(base_url, chrome):
    root = f"/api/workspaces/{WORKSPACE}"
    member = {"principal_id": TARGET, "subject": "sample-editor", "role": "editor"}
    admin = {"principal_id": SELF, "subject": "sample-admin", "role": "admin"}
    audit = []
    mutations = []
    older_attempts = []
    delayed_exports = []
    export_response = {"workspace_id": WORKSPACE, "action": "access_denied", "request_id": "sample-download",
                       "truncated": False, "limit": 500, "exported_at": 1795910400}
    defer_export = False
    older = {"id": "evt-older", "principal_id": SELF, "target_principal_id": None,
             "target_role": None, "request_id": "sample-denied", "action": "access_denied",
             "status_code": 403, "method": "GET", "route": root + "/members", "created_at": 1795824000}

    def route_api(route):
        request = route.request
        url = urlsplit(request.url)
        path = url.path
        if request.method == "PUT" and path == root + "/members":
            data = request.post_data_json
            assert data == {"subject": "sample-editor", "role": "viewer"}
            mutations.append(data)
            member["role"] = data["role"]
            audit.append({"id": "evt-1", "principal_id": SELF, "target_principal_id": TARGET,
                          "target_role": "viewer", "request_id": "sample-change", "action": "membership_grant",
                          "status_code": 200, "method": "PUT", "route": path, "created_at": 1795910400})
            return route.fulfill(json={"principal_id": TARGET, "role": "viewer"})
        if request.method == "POST" and path == root + "/security-audit/export":
            assert request.post_data_json == {"action": "access_denied"}
            if defer_export:
                delayed_exports.append(route)
                return
            return route.fulfill(json={**export_response, "items": [older]})
        if request.method != "GET":
            return route.fulfill(status=405)
        if path == root + "/security-audit/events":
            query = parse_qs(url.query)
            if query.get("action") == ["access_denied"]:
                assert "after" not in query
                return route.fulfill(json={"items": [older], "next_cursor": None})
            if query.get("after") == ["evt-1"]:
                older_attempts.append(1)
                if len(older_attempts) == 1:
                    return route.fulfill(status=503)
                return route.fulfill(json={"items": [older], "next_cursor": None})
            return route.fulfill(json={"items": audit, "next_cursor": "evt-1" if audit else None})
        values = {
            "/api/auth/session": {"authenticated": True, "mode": "oidc", "identity_id": SELF},
            "/api/blueprints": [],
            "/api/workspaces": [{"id": WORKSPACE, "name": "Workshop", "blueprint_id": "blank",
                                 "description": "", "created_at": "2026-11-22T00:00:00Z"}],
            root + "/capabilities": {"mode": "oidc", "role": "admin", "manage": True, "edit": True, "review": True,
                                      "operations": [{"method": "PUT", "route": root + "/members"},
                                                     {"method": "POST", "route": root + "/security-audit/export"}]},
            root + "/missions": [],
            root + "/setup": {"enabled_agents": 0, "workers": [], "ready_checkouts": 0, "ready_worktrees": 0},
            root + "/model-connections": [],
            root + "/model-runs/unknown": {"items": [], "next_cursor": None},
            root + "/members": [admin, member],
            root + "/operations": {"observed_at": "2026-11-22T00:00:00Z", "active": {"unknown": 1},
                                             "recent": {}, "oldest_queued_at": None, "failures": []},
        }
        if path not in values:
            return route.fulfill(status=404, json={"detail": "Outside this browser fixture"})
        return route.fulfill(json=values[path])

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        page = browser.new_page(viewport={"width": 390, "height": 844}, accept_downloads=True)
        page.set_default_timeout(10000)
        page.route("**/api/**", route_api)
        page.goto(f"{base_url.rstrip('/')}/workspaces/{WORKSPACE}/settings")
        page.get_by_text("Access, audit and operations", exact=True).click()
        members = page.get_by_role("region", name="Workspace members")
        expect(members.get_by_text("sample-admin (you)")).to_be_visible()
        other = members.get_by_role("listitem").filter(has_text="sample-editor")
        other.get_by_role("button", name="Edit access").click()
        expect(members.get_by_label("Identity provider subject")).to_be_focused()
        members.get_by_label("Role", exact=True).select_option("viewer")
        expect(members.get_by_text("Read workspace work and available evidence.", exact=False)).to_be_visible()
        members.get_by_role("button", name="Save access").click()
        expect(other.get_by_text("Viewer", exact=True)).to_be_visible()
        events = page.get_by_role("region", name="Security audit")
        expect(events.get_by_text("Actor sample-admin", exact=False)).to_be_visible()
        expect(events.get_by_text("Target sample-editor", exact=False)).to_be_visible()
        events.get_by_role("searchbox").fill("sample-editor")
        expect(events.get_by_text("1 of 1 loaded events")).to_be_visible()
        events.get_by_role("searchbox").fill("")
        events.get_by_role("button", name="Load older events").click()
        expect(events.get_by_role("alert")).to_contain_text("Older audit events could not be loaded")
        expect(events.get_by_text("sample-change", exact=True)).to_be_visible()
        events.get_by_role("button", name="Load older events").click()
        expect(events.get_by_text("sample-denied", exact=True)).to_be_visible()
        expect(events.get_by_text("2 of 2 loaded events")).to_be_visible()
        events.get_by_label("Filter by action").select_option("access_denied")
        expect(events.get_by_text("1 of 1 loaded events")).to_be_visible()
        expect(events.get_by_text("sample-change", exact=True)).to_have_count(0)
        expect(events.get_by_role("button", name="Load older events")).to_have_count(0)
        with page.expect_download() as downloaded:
            events.get_by_role("button", name="Export audit JSON").click()
        assert downloaded.value.suggested_filename == "workspace-security-audit.json"
        assert json.loads(downloaded.value.path().read_text())["items"] == [older]
        expect(events.get_by_text("Downloaded 1 event.")).to_be_visible()
        page.get_by_role("link", name="Review unresolved model requests").click()
        expect(page.get_by_role("heading", name="Unknown model requests")).to_be_visible()
        defer_export = True
        downloads = []
        page.on("download", lambda download: downloads.append(download))
        events.get_by_role("button", name="Export audit JSON").click()
        expect(events.get_by_role("button", name="Preparing export…")).to_be_disabled()
        page.get_by_text("Access, audit and operations", exact=True).click()
        expect(events).to_have_count(0)
        assert len(delayed_exports) == 1
        delayed_exports[0].fulfill(json={**export_response, "items": [older]})
        page.get_by_text("Access, audit and operations", exact=True).click()
        expect(events.get_by_text("1 of 1 loaded events")).to_be_visible()
        assert not downloads
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert len(mutations) == 1
        assert len(older_attempts) == 2
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    check(args.base_url, args.chrome)
    print("Workspace role, audit, and unresolved model link checks passed.")
