"""Answer an exact Plan question, request one revision, and hide old approval."""

import argparse
import json

from playwright.sync_api import sync_playwright


MISSION = "00000000-0000-4000-8000-000000000799"
PLAN = "a" * 64


def reply(route, body, status=200):
    route.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def run(base_url: str, workspace_id: str, chrome: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            writes, errors = [], []
            answer, revision = [None], [False]
            page.on("request", lambda request: writes.append((request.method, request.url, request.post_data_json)) if request.method != "GET" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            root = f"**/api/workspaces/{workspace_id}"
            page.route(root + "/capabilities", lambda route: reply(route, {"mode": "local", "role": "operator", "edit": True, "review": True, "manage": True,
                "operations": [{"method": "PUT", "route": "/api/workspaces/{workspace_id}/missions/{mission_id}/questions"},
                               {"method": "POST", "route": "/api/workspaces/{workspace_id}/missions/{mission_id}/plan/revisions"}]}))
            proposal = {"summary": "Catalog plan", "steps": ["Inspect"], "acceptance_criteria": ["Review"],
                        "open_questions": ["Which catalog?"], "tasks": []}
            mission = lambda: {"id": MISSION, "workspace_id": workspace_id, "objective": "Plan catalog changes",
                "state": "queued" if revision[0] else "proposed", "attempts": 1,
                "error_code": None, "proposal": proposal}
            page.route(root + "/missions", lambda route: reply(route, [mission()]))

            def questions(route):
                if route.request.method == "PUT":
                    answer[0] = route.request.post_data_json["answer"]
                reply(route, {"plan_sha256": PLAN, "questions": [{"index": 0, "question": "Which catalog?",
                    "revisions": [{"answer": answer[0], "version": 1}] if answer[0] else []}]})

            page.route(root + f"/missions/{MISSION}/questions", questions)

            def revisions(route):
                if route.request.method == "GET":
                    reply(route, {"items": []})
                else:
                    revision[0] = True
                    reply(route, mission(), 202)

            page.route(root + f"/missions/{MISSION}/plan/revisions", revisions)
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/missions/{MISSION}", wait_until="networkidle")
            page.get_by_label("Clarification 1").fill("The main product catalog.")
            page.get_by_role("button", name="Save clarification 1").click()
            page.get_by_text("Saved answer (v1)", exact=False).wait_for()
            page.get_by_role("button", name="Create revised plan from answers").click()
            page.get_by_text("Previous plan (revision pending or failed)").wait_for()
            assert page.get_by_role("button", name="Approve this plan").count() == 0
            assert len(writes) == 2 and writes[0][0] == "PUT" and writes[1][0] == "POST"
            assert writes[0][2]["plan_sha256"] == PLAN and writes[1][2]["source_plan_sha256"] == PLAN
            assert not errors and not page.evaluate("document.documentElement.scrollWidth > innerWidth"), errors
            print(json.dumps({"clarification_version": "pass", "revision_posts": 1,
                              "old_approval_hidden": True, "pageerrors": 0}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
