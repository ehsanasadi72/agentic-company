"""Browser-only 80-node graph fixture. Intercepts scoped GETs and performs no writes."""

import argparse
import json
from playwright.sync_api import sync_playwright


def run(base_url: str, workspace_id: str, chrome: str):
    agents = [{"id": f"00000000-0000-4000-8000-{index:012d}",
               "workspace_id": workspace_id, "name": f"Fixture agent {index:02d}",
               "role": "Analyst", "capabilities": [], "skills": [],
               "model_profile": None, "enabled": index != 78, "version": 1}
              for index in range(79)]
    teams = [{"id": "00000000-0000-4000-8000-000000000999", "workspace_id": workspace_id,
              "name": "Fixture team", "member_ids": [agent["id"] for agent in agents[:-1]]}]
    relations = [{"id": "00000000-0000-4000-8000-000000000998",
                  "source_id": agents[0]["id"], "target_id": agents[1]["id"], "kind": "reports_to"}]
    requests = [{"id": "request-consult", "mission_id": None, "parent_id": None,
                 "from_agent_id": agents[0]["id"], "to_agent_id": agents[1]["id"], "kind": "consult",
                 "purpose": "Check product facts", "expected_result": "Advice only", "state": "returned",
                 "response": "Check source", "hops": 1},
                {"id": "request-delegate", "mission_id": None, "parent_id": None,
                 "from_agent_id": agents[0]["id"], "to_agent_id": agents[2]["id"], "kind": "delegate",
                 "purpose": "Prepare a draft", "expected_result": "Draft for review", "state": "waiting",
                 "response": None, "hops": 1},
                {"id": "request-child", "mission_id": None, "parent_id": "request-delegate",
                 "from_agent_id": agents[2]["id"], "to_agent_id": agents[3]["id"], "kind": "report",
                 "purpose": "Return a draft", "expected_result": "Draft artifact", "state": "returned",
                 "response": "Draft prepared", "hops": 2}]
    fixture = {"organization/templates": [], "organization/agents": agents,
               "organization/teams": teams, "organization/relations": relations,
               "organization/collaborations": requests, "missions": [], "skills": []}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            writes, errors = [], []
            page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            prefix = f"/api/workspaces/{workspace_id}/"

            def respond(route):
                if prefix not in route.request.url:
                    route.continue_()
                    return
                name = route.request.url.split(prefix, 1)[1].split("?", 1)[0]
                if name == "capabilities":
                    data = {"mode": "oidc", "role": "viewer", "edit": False,
                            "review": False, "manage": False, "operations": []}
                elif name in fixture:
                    data = fixture[name]
                else:
                    route.continue_()
                    return
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data))

            page.route("**/api/**", respond)
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/team", wait_until="networkidle")
            page.get_by_role("button", name="Map", exact=True).first.click()
            page.locator(".ux-team-explorer .react-flow__node").first.wait_for()
            count = page.locator(".ux-team-explorer .react-flow__node").count()
            assert count == 80, (count, page.locator(".ux-team-explorer").inner_text()[:600])
            search = page.get_by_role("searchbox", name="Search loaded map")
            search.fill("Fixture agent 78")
            assert "1 match" in page.locator(".ux-graph-search").inner_text()
            page.get_by_role("button", name="Fixture agent 78", exact=True).last.click()
            assert "Fixture agent 78" in page.locator(".ux-team-explorer-inspector").inner_text()
            assert "Disabled" in page.locator(".ux-team-explorer-inspector").inner_text()
            assert "No team assignment recorded" in page.locator(".ux-team-explorer-inspector").inner_text()
            search.fill("")
            page.locator(".ux-team-explorer .react-flow__edge").first.focus()
            page.keyboard.press("Enter")
            assert page.locator(".ux-graph-edge-detail").count() == 1
            page.keyboard.press("Escape")
            assert page.locator(".ux-graph-edge-detail").count() == 0
            search.fill("Fixture agent 78")
            page.get_by_role("button", name="Reset map").click()
            assert search.input_value() == ""
            assert page.locator(".ux-team-explorer-inspector").count() == 0
            page.get_by_role("button", name="Recorded", exact=True).click()
            assert "Advice request; the accountable Task owner does not change." in page.locator(".ux-team-collaboration").inner_text()
            assert "Delegated work needs an explicit child return and review." in page.locator(".ux-team-collaboration").inner_text()
            page.locator(".ux-team-collaboration li.recorded").nth(1).get_by_text("Request details").click()
            assert "1 loaded child request: report · returned" in page.locator(".ux-team-collaboration").inner_text()
            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_role("button", name="List", exact=True).first.click()
            page.locator(".ux-team-explorer-list button").first.click()
            page.get_by_role("dialog", name="Selected profile").wait_for()
            page.keyboard.press("Escape")
            page.get_by_role("dialog", name="Selected profile").wait_for(state="hidden")
            assert page.evaluate("document.activeElement === document.querySelector('.ux-team-explorer-list button')")
            assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            assert not writes and not errors, (writes, errors)
            print(json.dumps({"nodes": 80, "search": "pass", "edge_keyboard": "pass", "reset": "pass",
                              "writes": len(writes), "pageerrors": len(errors), "overflow": False}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
