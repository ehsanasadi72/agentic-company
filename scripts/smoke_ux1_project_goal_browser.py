"""Project and Goal journeys with an intercepted site link and no real writes."""

import argparse
import json

from playwright.sync_api import sync_playwright


PROJECT_A = "00000000-0000-4000-8000-000000000791"
PROJECT_B = "00000000-0000-4000-8000-000000000792"
GOAL = "00000000-0000-4000-8000-000000000793"
TASK = "00000000-0000-4000-8000-000000000794"


def reply(route, body):
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))


def run(base_url: str, workspace_id: str, chrome: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            for width in (390, 1440):
                page = browser.new_page(viewport={"width": width, "height": 900})
                writes, errors = [], []
                page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
                page.on("pageerror", lambda error: errors.append(str(error)))
                root = f"**/api/workspaces/{workspace_id}"
                project = lambda pid, status: {"id": pid, "workspace_id": workspace_id,
                    "name": "Shared catalog" if pid == PROJECT_A else "Archived catalog", "description": "Two independent groupings",
                    "status": status, "version": 1, "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"}
                page.route(root + "/projects?*", lambda route: reply(route, {"items": [project(PROJECT_A, "active"), project(PROJECT_B, "archived")], "next_cursor": None}))
                page.route(root + f"/projects/{PROJECT_A}", lambda route: reply(route, project(PROJECT_A, "active")))
                page.route(root + f"/projects/{PROJECT_B}", lambda route: reply(route, project(PROJECT_B, "archived")))
                work = {"missions": [], "tasks": [{"id": TASK, "mission_id": None, "title": "Same canonical Task", "state": "pending"}],
                        "next_mission_cursor": None, "next_task_cursor": None}
                page.route(root + f"/projects/{PROJECT_A}/work", lambda route: reply(route, work))
                page.route(root + f"/projects/{PROJECT_B}/work", lambda route: reply(route, work))
                sites_path = root + f"/projects/{PROJECT_A}/sites*"
                denied = lambda route: route.fulfill(status=503, json={})
                linked = []
                registered = [{"id": f"00000000-0000-4000-8000-00000000079{n}", "slug": slug,
                               "name": "Sample store", "status": "active", "environments": []}
                              for n, slug in [(5, "alpha"), (6, "beta")]]
                page.route(root + "/sites", lambda route: reply(route, {"items": registered, "next_cursor": None}))
                page.route(sites_path, lambda route: reply(route, {"items": linked, "next_cursor": None}))
                def link(route):
                    assert route.request.method == "PUT"
                    assert route.request.url.endswith(f"/projects/{PROJECT_A}/sites/{registered[1]['id']}")
                    linked.append(registered[1])
                    reply(route, {"linked": True})
                page.route(root + f"/projects/{PROJECT_A}/sites/*", link)
                page.route(sites_path, denied)
                page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/projects/{PROJECT_A}", wait_until="networkidle")
                page.get_by_text("Same canonical Task").wait_for()
                sites = page.get_by_role("region", name="Store environments")
                sites.get_by_role("alert").wait_for()
                assert "No site is linked" not in sites.inner_text()
                page.unroute(sites_path, denied)
                sites.get_by_role("button", name="Retry").click()
                sites.get_by_text("No site is linked", exact=False).wait_for()
                sites.get_by_role("button", name="Choose a registered site").click()
                selector = sites.get_by_role("combobox", name="Site to link to Shared catalog")
                selector.select_option(label="Sample store · beta")
                sites.get_by_role("button", name="Link site to project").click()
                sites.get_by_text("No environment is registered for this site.").wait_for()
                assert linked == [registered[1]]
                assert len(writes) == 1
                assert page.locator(f'a[href$="/tasks/{TASK}"]').count() >= 1
                page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/projects/{PROJECT_B}", wait_until="networkidle")
                page.get_by_text("Same canonical Task").wait_for()
                assert page.locator(f'a[href$="/tasks/{TASK}"]').count() >= 1
                assert page.get_by_role("button", name="Add existing work").is_disabled()

                goal = {"id": GOAL, "workspace_id": workspace_id, "title": "Reduce returns", "description": "Measured by human report",
                    "metric_name": "Return rate", "metric_unit": "%", "baseline_value": "12.50", "target_value": "9.25",
                    "direction": "decrease", "horizon_on": "2027-01-01", "status": "active", "version": 1,
                    "owner_is_current_user": False, "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"}
                page.route(root + f"/goals/{GOAL}", lambda route: reply(route, goal))
                page.route(root + f"/goals/{GOAL}/progress", lambda route: reply(route, {
                    "review_state": "awaiting_review", "progress_percent": None}))
                page.route(root + f"/goals/{GOAL}/observations", lambda route: reply(route, {"items": [{
                    "id": "observation-1", "goal_id": GOAL, "measured_value": "11.75", "evidence_note": "Manual fixture report",
                    "recorded_by_current_user": False, "verification": "unverified", "created_at": "2026-01-02T00:00:00Z"}],
                    "next_cursor": None}))
                page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/goals/{GOAL}", wait_until="networkidle")
                page.get_by_text("11.75 %").wait_for()
                page.get_by_text("The latest report is awaiting independent review.", exact=True).wait_for()
                assert "12.50" in page.locator(".goal-metric-grid").inner_text()
                assert "9.25" in page.locator(".goal-metric-grid").inner_text()
                assert len(writes) == 1 and not errors and not page.evaluate("document.documentElement.scrollWidth > innerWidth"), (width, writes, errors)
                page.close()
            print(json.dumps({"project_goal_widths": [390, 1440], "shared_task": "pass", "unverified_goal": "pass", "real_writes": 0, "intercepted_links": 2, "pageerrors": 0}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
