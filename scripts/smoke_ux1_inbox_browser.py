"""Browser-only Workspace Task inbox fixture with paging, filters and long RTL text."""

import argparse
import json
from urllib.parse import parse_qs, urlparse
from playwright.sync_api import sync_playwright


def run(base_url: str, workspace_id: str, chrome: str):
    first = {"id": "00000000-0000-4000-8000-000000000801", "kind": "standalone",
             "mission_id": None, "title": "Review the long sample product specification and record the result",
             "expected_result": "Record a reviewable result with product evidence and leave pricing unchanged",
             "state": "pending", "owner_agent_id": None, "owner_type": "human",
             "owner_is_current_user": True, "priority": "normal", "due_on": None,
             "created_at": "2026-11-17T00:00:00Z"}
    second = {"id": "00000000-0000-4000-8000-000000000802", "kind": "mission",
              "mission_id": "00000000-0000-4000-8000-000000000803", "title": "Review product draft",
              "expected_result": "Reviewed catalog proposal with source evidence",
              "state": "review_ready", "owner_agent_id": "00000000-0000-4000-8000-000000000804",
              "owner_type": "agent", "owner_is_current_user": False, "priority": "high",
              "due_on": None, "created_at": "2026-11-16T00:00:00Z"}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            writes, errors = [], []
            page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            prefix = f"**/api/workspaces/{workspace_id}"

            def inbox(route):
                query = parse_qs(urlparse(route.request.url).query)
                if query.get("owner") == ["mine"]:
                    items, cursor = [], None
                elif query.get("after") == [first["id"]]:
                    items, cursor = [second], None
                else:
                    items, cursor = [first], first["id"]
                route.fulfill(status=200, content_type="application/json",
                              body=json.dumps({"items": items, "next_cursor": cursor}))

            page.route(prefix + "/work-inbox*", inbox)
            page.route(prefix + "/organization/agents", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps([{
                "id": second["owner_agent_id"], "workspace_id": workspace_id, "name": "Catalog QA",
                "role": "Reviewer", "capabilities": [], "skills": [], "model_profile": None,
                "enabled": True, "version": 1}])))
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/tasks", wait_until="networkidle")
            assert first["expected_result"] in page.locator(".work-inbox-list").inner_text()
            assert page.locator(".work-inbox-loaded").inner_text() == "1 task loaded"
            assert page.locator('.work-inbox-table .work-inbox-owner').inner_text() == 'You'
            page.get_by_role("button", name="Load more work").click()
            page.get_by_text("Reviewed catalog proposal with source evidence").wait_for()
            assert "Catalog QA" in page.locator(".work-inbox-list").inner_text()
            assert page.locator(f'.work-inbox-list a[href$="/missions/{second["mission_id"]}/tasks/{second["id"]}"]').count() > 0
            page.get_by_role('button', name='Board', exact=True).click()
            board = page.get_by_role('region', name='Task board')
            assert board.get_by_text(second['title'], exact=True).is_visible()
            page.get_by_role('button', name='List', exact=True).click()
            assert page.locator('.work-inbox-table').is_visible()
            page.locator('.work-inbox-filters label').filter(has_text='Owner').locator('select').select_option('mine')
            page.get_by_role("button", name="Apply").click()
            page.get_by_text("No matching tasks").wait_for()
            page.get_by_role("button", name="Clear filters").click()
            page.get_by_text(first["expected_result"]).wait_for()
            assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            assert not writes and not errors, (writes, errors)
            print(json.dumps({"paged_rows": 2, "list_and_board": "pass", "owner_filter": "pass", "rtl": "pass",
                              "writes": 0, "pageerrors": 0, "overflow": False}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
