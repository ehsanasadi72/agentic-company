"""Read-only UX1 Overview states against one existing Local Workspace.

All Workspace-specific GET responses below are synthetic and intercepted in Chromium.
The script sends no mutation and makes no claim about live Agent or Provider readiness.
"""

import argparse
import json
from playwright.sync_api import expect, sync_playwright


MISSION = "00000000-0000-4000-8000-000000000901"
TASK = "00000000-0000-4000-8000-000000000902"
AGENT = "00000000-0000-4000-8000-000000000903"
PROJECT = "00000000-0000-4000-8000-000000000904"


def fixtures(workspace_id: str, state: str):
    agent = {"id": AGENT, "workspace_id": workspace_id, "name": "Fixture analyst",
             "role": "Analyst", "capabilities": [], "skills": [],
             "model_profile": None if state == "unbound" else "fixture-model",
             "enabled": True, "version": 1}
    mission = {"id": MISSION, "workspace_id": workspace_id,
               "objective": "Review fixture plan", "state": "proposed",
               "attempts": 0, "error_code": None, "proposal": None}
    task = {"id": TASK, "kind": "mission", "mission_id": MISSION,
            "title": "Inspect fixture Task", "state": "pending",
            "owner_agent_id": None, "owner_type": "human", "owner_is_current_user": True,
            "priority": "normal", "due_on": None, "created_at": "2026-11-17T00:00:00Z"}
    return {
        "agents": [] if state in ("fresh", "work", "review", "partial", "readonly") else [agent],
        "missions": [mission] if state in ("work", "review", "partial") else [],
        "tasks": [task] if state in ("work", "review", "partial") else [],
        "reviews": [{"kind": "mission", "mission_id": MISSION, "task_id": None,
                     "title": "Review fixture proposal", "state": "proposed"}] if state == "review" else [],
    }


def run(base_url: str, workspace_id: str, chrome: str):
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            for state in ("fresh", "unbound", "ready", "work", "review", "readonly", "partial"):
                for width, height in ((1440, 900), (390, 844)):
                    page = browser.new_page(viewport={"width": width, "height": height})
                    writes, errors, reads = [], [], []
                    page.on("request", lambda request: (reads if request.method == "GET" else writes).append(request.url))
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    data = fixtures(workspace_id, state)
                    prefix = f"**/api/workspaces/{workspace_id}"

                    def respond(route, body, status=200):
                        route.fulfill(status=status, content_type="application/json", body=json.dumps(body))

                    page.route(prefix + "/capabilities", lambda route: respond(route, {
                        "mode": "oidc", "role": "viewer" if state == "readonly" else "editor",
                        "edit": state != "readonly", "review": state in ("review", "partial"), "manage": state != "readonly",
                        "operations": []}))
                    page.route(prefix + "/organization/agents", lambda route: respond(
                        route, data["agents"], 503 if state == "partial" else 200))
                    page.route(prefix + "/organization/teams", lambda route: respond(route, []))
                    page.route(prefix + "/organization/relations", lambda route: respond(route, []))
                    page.route(prefix + "/missions", lambda route: respond(route, data["missions"]))
                    page.route(prefix + "/work-inbox*", lambda route: respond(route, {
                        "items": data["tasks"], "next_cursor": None}))
                    page.route(prefix + "/reviews*", lambda route: respond(route, {
                        "items": data["reviews"], "total": len(data["reviews"]), "offset": 0,
                        "truncated": False, "release_ready": False}, 503 if state == "partial" else 200))
                    page.route(prefix + "/overview/resources", lambda route: respond(route, {
                        "my_conversations": 0, "standalone_tasks": 0, "visible_knowledge_sources": 0,
                        "work_projects": [{"id": PROJECT, "workspace_id": workspace_id, "name": "Catalog fixture", "status": "active",
                                           "mission_ids": [MISSION], "task_ids": [TASK]}] if state in ("work", "review", "partial") else [],
                        "project_preview_truncated": False}))
                    lens = "?lens=work" if state == "work" else ""
                    page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/overview{lens}", wait_until="networkidle")
                    if width == 390 and state == "ready":
                        expect(page.get_by_role("group", name="Agent profiles")
                               .get_by_role("button", name="Fixture analyst", exact=False)).to_be_visible()
                    if state in ("fresh", "unbound", "ready"):
                        primary = "Open Assistant"
                        primary_action = page.get_by_role("button", name="Open Assistant", exact=True)
                        expect(primary_action).to_be_visible()
                        expect(page.get_by_role("link", name="Create a task manually")).to_be_visible()
                        expect(page.get_by_role("region", name="Next action")).to_have_count(0)
                    else:
                        primary_action = page.locator(".ux-dashboard-primary")
                        primary = primary_action.inner_text()
                        expected = {"work": "Open mission", "review": "Review mission",
                                    "readonly": "Open Tasks", "partial": "Open mission"}[state]
                        assert expected in primary, (state, width, primary)
                    if state == "readonly":
                        assert page.locator(".ux-dashboard-create").count() == 0
                        assert page.get_by_label("Ask the Assistant").count() == 0
                    if state == "partial":
                        assert page.locator(".dashboard-warning").count() == 1
                        page.locator('.overview-activity > summary').click()
                        assert "Review status is unavailable" in page.locator(".ux-dashboard-attention").inner_text()
                    if state == "work":
                        assert page.get_by_role("button", name="Work", exact=True).get_attribute("aria-pressed") == "true"
                        if width == 1440:
                            page.get_by_role("link", name="Architecture", exact=True).click()
                            expect(page.locator(".ux-overview-map .ux-graph")).to_be_in_viewport()
                            assert page.locator(".ux-overview-map .react-flow__node").count() == 3
                            page.locator(".ux-overview-map").get_by_role("button", name="List", exact=True).click()
                            page.locator(".ux-work-list button").filter(has_text="Catalog fixture").click()
                            assert f"project%3A{PROJECT}" in page.url
                            assert "2 visible links" in page.locator(".ux-map-inspector").inner_text()
                            page.reload(wait_until="networkidle")
                            assert "Catalog fixture" in page.locator(".ux-map-inspector.has-selection").inner_text()
                            page.go_back(wait_until="networkidle")
                    if width == 390:
                        primary_box = primary_action.bounding_box()
                        assert primary_box and primary_box["y"] + primary_box["height"] < height, (state, primary_box)
                    if state == "fresh":
                        assert "Your team starts here" in page.locator(".ux-overview-map").inner_text()
                    if state == "review" and width == 1440:
                        assert page.locator(".ux-dashboard-primary").get_attribute("href").endswith(f"/missions/{MISSION}")
                        page.locator(".ux-dashboard-primary").click()
                        page.wait_for_url(f"**/missions/{MISSION}")
                    if state == "work" and width == 1440:
                        page.locator('.overview-activity > summary').click()
                        task_link = page.locator(".ux-dashboard-attention a").filter(has_text="Open task").first
                        assert task_link.get_attribute("href").endswith(f"/missions/{MISSION}/tasks/{TASK}")
                        task_link.click()
                        page.wait_for_url(f"**/missions/{MISSION}/tasks/{TASK}")
                    assert not writes and not errors, (state, width, writes, errors)
                    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth"), (state, width)
                    results.append({"state": state, "width": width, "primary": primary,
                                    "writes": 0, "pageerrors": 0, "overflow": False,
                                    "workspace_reads": sum(f"/api/workspaces/{workspace_id}/" in url for url in reads)})
                    page.close()
            page = browser.new_page(viewport={"width": 390, "height": 844})
            writes, errors = [], []
            page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            prefix = f"**/api/workspaces/{workspace_id}"
            page.route(prefix + "/capabilities", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps({
                "mode": "oidc", "role": "viewer", "edit": False, "review": False, "manage": False, "operations": []})))
            page.route(prefix + "/organization/agents", lambda route: route.fulfill(status=403, content_type="application/json", body='{"detail":"Forbidden"}'))
            for suffix in ("/organization/teams", "/organization/relations", "/missions"):
                page.route(prefix + suffix, lambda route: route.fulfill(status=200, content_type="application/json", body="[]"))
            page.route(prefix + "/work-inbox*", lambda route: route.fulfill(status=200, content_type="application/json", body='{"items":[],"next_cursor":null}'))
            page.route(prefix + "/reviews*", lambda route: route.fulfill(status=200, content_type="application/json", body='{"items":[],"total":0,"offset":0,"truncated":false,"release_ready":false}'))
            page.route(prefix + "/overview/resources", lambda route: route.fulfill(status=200, content_type="application/json", body='{"my_conversations":0,"standalone_tasks":0,"visible_knowledge_sources":0}'))
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/overview?lens=structure&entity=agent%3A{AGENT}", wait_until="networkidle")
            page.locator(".ux-overview-map .ux-section-state").get_by_text("This section is unavailable for your access.").wait_for()
            page.wait_for_function("!location.search.includes('entity=')")
            assert page.get_by_role("dialog", name="Selected Agent details").count() == 0
            assert not writes and not errors and not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            results.append({"state": "forbidden-agent-selection", "width": 390, "writes": 0, "pageerrors": 0, "overflow": False})
            page.close()
        finally:
            browser.close()
    print(json.dumps(results, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
