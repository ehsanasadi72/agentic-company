"""Intercepted Mission approval conflict: one POST, then a fresh GET before further action."""

import argparse
import json
from playwright.sync_api import sync_playwright


MISSION = "00000000-0000-4000-8000-000000000903"


def run(base_url: str, workspace_id: str, chrome: str):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            posts, errors, refreshed = [], [], [False]
            page.on("request", lambda request: posts.append(request.url) if request.method == "POST" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            prefix = f"**/api/workspaces/{workspace_id}"

            def missions(route):
                summary = "Current plan after conflict" if refreshed[0] else "Old plan before conflict"
                mission = {"id": MISSION, "workspace_id": workspace_id, "objective": "Review fixture plan",
                           "state": "proposed", "attempts": 1, "error_code": None,
                           "proposal": {"summary": summary, "steps": [], "acceptance_criteria": [],
                                        "open_questions": [], "tasks": []}}
                route.fulfill(status=200, content_type="application/json", body=json.dumps([mission]))

            page.route(prefix + "/capabilities", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps({
                "mode": "local", "role": "operator", "edit": True, "review": True,
                "manage": True, "operations": [{"method": "POST", "route":
                    "/api/workspaces/{workspace_id}/missions/{mission_id}/approve"}]})))
            page.route(prefix + "/missions", missions)
            old_plan = {"summary": "Earlier draft", "steps": ["Inspect"], "acceptance_criteria": ["Evidence"], "open_questions": [], "tasks": []}
            revised_plan = {**old_plan, "summary": "Revised draft", "steps": ["Inspect", "Review"]}
            page.route(prefix + f"/missions/{MISSION}/plan/revisions", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps({"items": [
                {"number": 1, "state": "completed", "source_plan_sha256": "a" * 64, "result_plan_sha256": "b" * 64,
                 "source": old_plan, "answers": [], "result": revised_plan},
                {"number": 2, "state": "completed", "source_plan_sha256": "b" * 64, "result_plan_sha256": "c" * 64,
                 "source": revised_plan, "answers": [], "result": {**revised_plan, "summary": "Current draft"}},
            ]})))
            page.route(prefix + f"/missions/{MISSION}/approve", lambda route: (
                refreshed.__setitem__(0, True), route.fulfill(status=409, content_type="application/json",
                                                       body='{"detail":"Plan revision changed"}')))
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/missions/{MISSION}", wait_until="networkidle")
            page.get_by_text("Old plan before conflict").wait_for()
            page.get_by_text("Plan revision history (2)").click()
            page.get_by_label("Inspect revision").select_option("1")
            assert page.get_by_text("Earlier draft", exact=False).count() >= 1
            page.get_by_label("Inspect revision").select_option("2")
            assert page.get_by_text("Current draft", exact=False).count() >= 1
            page.get_by_role("button", name="Approve this plan").click()
            page.get_by_text("Current plan after conflict").wait_for()
            assert page.get_by_text("Old plan before conflict").count() == 0
            assert len(posts) == 1 and not errors, (posts, errors)
            print(json.dumps({"approve_posts": 1, "refreshed_after_409": True, "pageerrors": 0}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
